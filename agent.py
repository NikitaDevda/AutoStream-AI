import os
from typing import Annotated, Optional
from datetime import datetime
from typing_extensions import TypedDict
import sqlite3
from langchain_core.messages import (
    AIMessage, HumanMessage, SystemMessage, BaseMessage,
)
from langchain_groq import ChatGroq
from langgraph.graph import StateGraph, END
from langgraph.graph.message import add_messages
from langgraph.checkpoint.sqlite import SqliteSaver  

from rag import retrieve_context
from tools import mock_lead_capture, validate_email, validate_platform


import re
from langchain_core.messages import HumanMessage, AIMessage

# LLM 
llm = ChatGroq(
    model="llama-3.1-8b-instant",
    temperature=0.4,
    api_key=os.environ.get("GROQ_API_KEY"),
)

# SQLite Checkpointer
DB_PATH  = os.path.join(os.path.dirname(__file__), "autostream.db")
# _memory  = SqliteSaver.from_conn_string(DB_PATH)
conn = sqlite3.connect(DB_PATH, check_same_thread=False)
_memory = SqliteSaver(conn)

# Agent State 
class AgentState(TypedDict):
    messages        : Annotated[list[BaseMessage], add_messages]
    intent          : str          # greeting | inquiry | high_intent | negative_intent
    collecting_lead : bool
    lead_name       : Optional[str]
    lead_email      : Optional[str]
    lead_platform   : Optional[str]
    lead_captured   : bool
    lead_id         : Optional[str]
    awaiting_field  : Optional[str]   # "name" | "email" | "platform" | None


# Intent Classifier (Few-Shot Prompting) 
def classify_intent(user_message: str, history: list[BaseMessage]) -> str:
    """
    Few-Shot Prompting se intent classify karo.
    Improvement: Ab "negative_intent" bhi detect hoga.

    Examples dene se LLM samajhta hai ki:
    - "I don't want Pro" → negative_intent (NOT high_intent)
    - "Cancel that"      → negative_intent
    - "Never mind"       → negative_intent
    """
    history_text = "\n".join(
        f"{'User' if isinstance(m, HumanMessage) else 'Agent'}: {m.content}"
        for m in history[-6:]  
    )

    # Few-Shot example
    FEW_SHOT_EXAMPLES = """
EXAMPLES (in→out format):
User: "hi there!"                                      → greeting
User: "hello"                                          → greeting
User: "how are you"                                    → greeting

User: "how much does it cost?"                         → inquiry
User: "what features does pro plan have?"              → inquiry
User: "what's the refund policy?"                      → inquiry
User: "tell me about AutoStream"                       → inquiry
User: "difference between basic and pro?"              → inquiry
User: "do you have a free trial?"                      → inquiry

User: "I want to sign up"                              → high_intent
User: "let's get started"                              → high_intent
User: "I'd like to try the pro plan"                   → high_intent
User: "sign me up"                                     → high_intent
User: "I want to buy AutoStream"                       → high_intent
User: "sounds great, I'm in!"                          → high_intent

User: "I don't want the pro plan"                      → negative_intent
User: "I'm not interested in buying right now"         → negative_intent
User: "never mind, cancel that"                        → negative_intent
User: "I changed my mind"                              → negative_intent
User: "no thanks"                                      → negative_intent
User: "I don't need this"                              → negative_intent
User: "skip it"                                        → negative_intent
User: "actually forget it"                             → negative_intent
"""

    prompt = f"""You are an intent classifier for AutoStream, an AI video editing SaaS.

Classify the user's LATEST message into EXACTLY one of these 4 intents:
1. greeting         → Casual chat, hello, how are you
2. inquiry          → Questions about pricing, features, plans, policies, how it works
3. high_intent      → Ready to sign up, buy, try, subscribe, get started
4. negative_intent  → Declining, saying no, changing mind, expressing disinterest in buying

{FEW_SHOT_EXAMPLES}

Conversation so far:
{history_text}

Latest user message: "{user_message}"

IMPORTANT RULES:"""
- "I don't want X" or "not interested" or "no thanks" → ALWAYS negative_intent
- "I want X" or "sign me up" → ALWAYS high_intent  
- Questions about product → ALWAYS inquiry
- Casual chat → ALWAYS greeting

Reply with EXACTLY one word (lowercase only): greeting, inquiry, high_intent, or negative_intent"""

    response = llm.invoke([HumanMessage(content=prompt)])
    intent   = response.content.strip().lower().replace(".", "").replace("!", "")

    VALID_INTENTS = {"greeting", "inquiry", "high_intent", "negative_intent"}
    if intent not in VALID_INTENTS:
        # Keyword fallback 
        msg = user_message.lower()
        neg_kws  = ["don't want", "not interested", "no thanks", "never mind",
                    "cancel", "changed my mind", "forget it", "skip", "decline"]
        high_kws = ["sign up", "subscribe", "buy", "try", "start", "get started",
                    "want to", "pro plan", "register", "join", "i'm in"]
        inq_kws  = ["price", "cost", "feature", "plan", "refund", "support",
                    "how", "what", "tell me", "explain", "difference"]

        if any(k in msg for k in neg_kws):
            return "negative_intent"
        elif any(k in msg for k in high_kws):
            return "high_intent"
        elif any(k in msg for k in inq_kws):
            return "inquiry"
        return "greeting"

    return intent


# Nodes 

def detect_intent_node(state: AgentState) -> AgentState:
    """Latest user message ka intent classify karo."""
    last_human = next(
        (m for m in reversed(state["messages"]) if isinstance(m, HumanMessage)), None
    )
    if not last_human:
        return {**state, "intent": "greeting"}
    intent = classify_intent(last_human.content, state["messages"])
    return {**state, "intent": intent}


def greeting_node(state: AgentState) -> AgentState:
    """Casual greetings handle karo."""
    system = SystemMessage(content=(
        "You are Alex, a friendly sales assistant for AutoStream — an AI-powered "
        "video editing SaaS for content creators. "
        "Keep responses short, warm, and welcoming. "
        "Briefly mention AutoStream and invite the user to ask about pricing or features."
    ))
    response = llm.invoke([system] + state["messages"])
    return {**state, "messages": [AIMessage(content=response.content)]}


def inquiry_node(state: AgentState) -> AgentState:
    """Product/pricing questions handle karo using RAG context."""
    last_human = next(
        (m for m in reversed(state["messages"]) if isinstance(m, HumanMessage)), None
    )
    query   = last_human.content if last_human else ""
    context = retrieve_context(query)

    system = SystemMessage(content=(
        "You are Alex, a knowledgeable sales assistant for AutoStream.\n\n"
        "Use ONLY the following knowledge base to answer accurately. "
        "Be concise and helpful. End by asking if they'd like to get started.\n\n"
        f"KNOWLEDGE BASE:\n{context}"
    ))
    response = llm.invoke([system] + state["messages"])
    return {**state, "messages": [AIMessage(content=response.content)]}


def negative_intent_node(state: AgentState) -> AgentState:
    """
    ── NEW NODE ──
    User ne interest decline kiya. Gracefully handle karo.
    Lead collection band karo, inquiry mode mein wapas jao.
    """
    system = SystemMessage(content=(
        "You are Alex, sales assistant for AutoStream. "
        "The user has indicated they don't want to proceed with signing up right now. "
        "Respond warmly and without pressure. Acknowledge their decision, "
        "let them know you're happy to answer any questions they might have, "
        "and gently mention they can always come back when ready. "
        "Keep it short — 2-3 sentences max. Do NOT push them to sign up."
    ))
    response = llm.invoke([system] + state["messages"])

    # Lead collection state reset karo
    return {
        **state,
        "messages"       : [AIMessage(content=response.content)],
        "collecting_lead": False,
        "awaiting_field" : None,
        "lead_name"      : None,
        "lead_email"     : None,
        "lead_platform"  : None,
        "lead_captured"  : False,
        "lead_id"        : None,
    }



def lead_collection_node(state: AgentState) -> AgentState:
    """
    Sequentially collect Name → Email → Platform.
    Includes interrupt handling to prevent validation loops.
    """

    last_human = next(
        (m for m in reversed(state["messages"]) if isinstance(m, HumanMessage)), None
    )
    user_input = last_human.content.strip() if last_human else ""
    user_input_lower = user_input.lower()
    
    interrupt_keywords = ["hi", "hii", "hello", "kya kar sakte ho", "cancel", "stop"]
    if user_input_lower in interrupt_keywords and state.get("awaiting_field"):
        return {
            **state,
            "awaiting_field": None,
            "collecting_lead": False,
            "intent": "greeting",
            "messages": [AIMessage(content="Theek hai, pehle aapki queries solve karte hain! Aap AutoStream ke baare mein kya jaanna chahte hain?")]
        }

    # Current state variables
    awaiting      = state.get("awaiting_field")
    lead_name     = state.get("lead_name")
    lead_email    = state.get("lead_email")
    lead_platform = state.get("lead_platform")
    reply         = ""
    
    # STEP 1: Name Collection
    if awaiting == "name":
        if len(user_input) >= 2 and any(c.isalpha() for c in user_input):
            lead_name = user_input.title()
            awaiting  = "email"
            reply = f"Thanks, {lead_name}! 😊 Ab apna email address batao taaki hum setup complete kar sakein?"
        else:
            reply = "Please tell me your real name (at least 2 characters) taaki main register kar sakun."

    # STEP 2: Email Collection
    elif awaiting == "email":
        # Regex check taaki "nikita@gmail.com" jaisa sahi email accept ho jaye
        email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        
        if re.match(email_pattern, user_input):
            lead_email = user_input.lower()
            awaiting   = "platform"
            reply = "Great! Last sawal—aap mainly kaunse platform ke liye videos banate ho? (YouTube, Instagram, ya TikTok?)"
        else:
            reply = f"Hmm, '{user_input}' sahi email nahi lag raha. 🧐 Please correct email enter karein (e.g., name@email.com)."

    # STEP 3: Platform Collection & Final Save
    elif awaiting == "platform":
        if validate_platform(user_input):
            lead_platform = user_input.title()
            
            result = mock_lead_capture(lead_name, lead_email, lead_platform)
            lead_id = result.get("lead_id", "ACT-" + datetime.now().strftime("%S%M"))

            if result["status"] == "success":
                reply = (
                    f"🎉 Excellent! You're all set, {lead_name}!\n\n"
                    f"📧 Confirmation sent to: {lead_email}\n"
                    f"🎬 Platform: {lead_platform}\n\n"
                    f"Reference ID: `{lead_id}`"
                )
                
                return {
                    **state,
                    "messages"       : [AIMessage(content=reply)],
                    "lead_name"      : lead_name,
                    "lead_email"     : lead_email,
                    "lead_platform"  : lead_platform,
                    "lead_captured"  : True,      # Frontend trigger ke liye
                    "lead_id"        : lead_id,
                    "awaiting_field" : None,
                    "collecting_lead": False,
                }
            else:
                reply = f"⚠️ Error: {result['message']}"
        else:
            reply = "Please enter a valid platform (YouTube, Instagram, or TikTok)."

    # STEP 0: Initial Start (High Intent Detected) 
    else:
        reply = "I'm excited to help you get started with AutoStream Pro! 🎯 Pehle aapka naam bataiye?"
        awaiting = "name"

    return {
        **state,
        "messages"       : [AIMessage(content=reply)],
        "lead_name"      : lead_name,
        "lead_email"     : lead_email,
        "lead_platform"  : lead_platform,
        "awaiting_field" : awaiting,
        "collecting_lead": True,
        "lead_captured"  : False,
    }
# Router
def route_intent(state: AgentState) -> str:
    """
    Detect intent ke baad correct node pe route karo.
    Priority order:
      1. Lead captured → greeting
      2. Negative intent → negative_intent node
      3. Mid-collection → continue lead_collection
      4. high_intent → start lead_collection
      5. inquiry → inquiry node
      6. default → greeting
    """
    if state.get("lead_captured"):
        return "greeting"

    intent = state.get("intent", "greeting")

    if intent == "negative_intent":
        return "negative_intent"

    if state.get("collecting_lead") or state.get("awaiting_field"):
        return "lead_collection"

    if intent == "high_intent":
        return "lead_collection"
    elif intent == "inquiry":
        return "inquiry"
    return "greeting"


#  Build Graph 
def build_agent():
    """
    LangGraph StateGraph build karo with SQLite checkpointer.
    Checkpointer = automatic conversation persistence per user.
    """
    graph = StateGraph(AgentState)

    graph.add_node("detect_intent",   detect_intent_node)
    graph.add_node("greeting",        greeting_node)
    graph.add_node("inquiry",         inquiry_node)
    graph.add_node("lead_collection", lead_collection_node)
    graph.add_node("negative_intent", negative_intent_node)  

    graph.set_entry_point("detect_intent")

    graph.add_conditional_edges("detect_intent", route_intent, {
        "greeting"        : "greeting",
        "inquiry"         : "inquiry",
        "lead_collection" : "lead_collection",
        "negative_intent" : "negative_intent", 
    })

    graph.add_edge("greeting",        END)
    graph.add_edge("inquiry",         END)
    graph.add_edge("lead_collection", END)
    graph.add_edge("negative_intent", END)

    return graph.compile(checkpointer=_memory)


def initial_state() -> AgentState:
    return {
        "messages"       : [],
        "intent"         : "greeting",
        "collecting_lead": False,
        "lead_name"      : None,
        "lead_email"     : None,
        "lead_platform"  : None,
        "lead_captured"  : False,
        "lead_id"        : None,
        "awaiting_field" : None,
    }
