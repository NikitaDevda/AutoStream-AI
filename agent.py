# """
# agent.py - Core LangGraph Conversational Agent
# AutoStream Social-to-Lead Agentic Workflow

# Architecture:
#   - LangGraph StateGraph manages conversation state across turns
#   - Intent is classified at every user turn
#   - RAG context is injected only when needed (inquiry / high_intent)
#   - Lead collection follows a strict sequential flow (name -> email -> platform)
#   - mock_lead_capture() is called ONLY after all 3 fields are validated
  
# LLM: Google Gemini 1.5 Flash (FREE)
# """

# import os
# import re
# from typing import Annotated, Optional
# from typing_extensions import TypedDict

# from langchain_core.messages import (
#     AIMessage,
#     HumanMessage,
#     SystemMessage,
#     BaseMessage,
# )

# # ── GEMINI IMPORT (replaces Anthropic) ───────────────────────────────────────
# from langchain_google_genai import ChatGoogleGenerativeAI

# from langgraph.graph import StateGraph, END
# from langgraph.graph.message import add_messages
# from langchain_groq import ChatGroq

# from rag import retrieve_context, get_full_kb_summary
# from tools import mock_lead_capture, validate_email, validate_platform

# # ── LLM Setup — Gemini 1.5 Flash (FREE) ──────────────────────────────────────
# llm = ChatGroq(
#     model="llama-3.1-8b-instant",
#     temperature=0.4,
#     api_key=os.environ.get("GROQ_API_KEY"),
# )


# # ── Agent State ───────────────────────────────────────────────────────────────

# class AgentState(TypedDict):
#     # Full conversation history (LangGraph merges automatically)
#     messages: Annotated[list[BaseMessage], add_messages]

#     # Detected intent for the latest user message
#     intent: str          # "greeting" | "inquiry" | "high_intent"

#     # Lead collection fields
#     collecting_lead: bool
#     lead_name: Optional[str]
#     lead_email: Optional[str]
#     lead_platform: Optional[str]
#     lead_captured: bool

#     # Which field are we currently waiting for?
#     awaiting_field: Optional[str]   # "name" | "email" | "platform" | None


# # ── Intent Classifier ─────────────────────────────────────────────────────────

# def classify_intent(user_message: str, history: list[BaseMessage]) -> str:
#     """
#     Use Gemini to classify user intent into one of three categories.
#     Returns: "greeting" | "inquiry" | "high_intent"
#     """
#     history_text = "\n".join(
#         f"{'User' if isinstance(m, HumanMessage) else 'Agent'}: {m.content}"
#         for m in history[-6:]
#     )

#     prompt = f"""You are an intent classifier for AutoStream, a SaaS video editing product.

# Classify the user's latest message into EXACTLY one of these intents:
# 1. greeting     -> Simple hello, hi, hey, how are you, casual chat
# 2. inquiry      -> Asking about pricing, features, plans, policies, how it works
# 3. high_intent  -> Ready to sign up, buy, try, start, subscribe, wants to use the product

# Conversation so far:
# {history_text}

# Latest user message: "{user_message}"

# Rules:
# - If the user says things like "I want to try", "sign me up", "let's do it", "I'm interested in buying", "I want the Pro plan", "how do I get started" -> high_intent
# - If they ask "how much", "what features", "do you have", "tell me about" -> inquiry
# - Greetings and casual conversation -> greeting

# Reply with ONLY one word: greeting, inquiry, or high_intent"""

#     response = llm.invoke([HumanMessage(content=prompt)])
#     intent = response.content.strip().lower()

#     # Remove any punctuation just in case
#     intent = intent.replace(".", "").replace("!", "").strip()

#     # Sanitize output
#     if intent not in ("greeting", "inquiry", "high_intent"):
#         # Fallback: keyword check
#         msg = user_message.lower()
#         if any(kw in msg for kw in ["sign up", "subscribe", "buy", "purchase",
#                                      "try", "start", "get started", "want to",
#                                      "i'm in", "sounds good", "let's go", "pro plan",
#                                      "basic plan", "register", "join", "enroll"]):
#             return "high_intent"
#         elif any(kw in msg for kw in ["price", "cost", "feature", "plan", "refund",
#                                        "support", "how", "what", "tell me", "explain",
#                                        "difference", "compare", "which"]):
#             return "inquiry"
#         else:
#             return "greeting"

#     return intent


# # ── Nodes ─────────────────────────────────────────────────────────────────────

# def detect_intent_node(state: AgentState) -> AgentState:
#     """Classify the intent of the latest user message."""
#     last_human = next(
#         (m for m in reversed(state["messages"]) if isinstance(m, HumanMessage)),
#         None
#     )
#     if not last_human:
#         return {**state, "intent": "greeting"}

#     intent = classify_intent(last_human.content, state["messages"])
#     return {**state, "intent": intent}


# def greeting_node(state: AgentState) -> AgentState:
#     """Handle casual greetings."""
#     system = SystemMessage(content=(
#         "You are Alex, a friendly sales assistant for AutoStream — an AI-powered "
#         "video editing SaaS for content creators. "
#         "Keep responses short, warm, and welcoming. "
#         "Briefly mention AutoStream and invite the user to ask about pricing or features."
#     ))

#     response = llm.invoke([system] + state["messages"])
#     return {**state, "messages": [AIMessage(content=response.content)]}


# def inquiry_node(state: AgentState) -> AgentState:
#     """Handle product/pricing inquiries using RAG context."""
#     last_human = next(
#         (m for m in reversed(state["messages"]) if isinstance(m, HumanMessage)),
#         None
#     )
#     query = last_human.content if last_human else ""
#     context = retrieve_context(query)

#     system = SystemMessage(content=(
#         "You are Alex, a knowledgeable sales assistant for AutoStream — an AI-powered "
#         "video editing SaaS for content creators.\n\n"
#         "Use ONLY the following knowledge base to answer the user's question accurately.\n"
#         "Be concise, helpful, and end your reply by asking if they'd like to get started.\n\n"
#         f"KNOWLEDGE BASE:\n{context}"
#     ))

#     response = llm.invoke([system] + state["messages"])
#     return {**state, "messages": [AIMessage(content=response.content)]}


# def lead_collection_node(state: AgentState) -> AgentState:
#     """
#     Handle high-intent users — collect name, email, platform sequentially.
#     Only calls mock_lead_capture() once ALL THREE fields are validated.
#     """
#     last_human = next(
#         (m for m in reversed(state["messages"]) if isinstance(m, HumanMessage)),
#         None
#     )
#     user_input = last_human.content.strip() if last_human else ""

#     # ── Step 1: Fill in whatever field we're awaiting ──────────────────────
#     awaiting      = state.get("awaiting_field")
#     lead_name     = state.get("lead_name")
#     lead_email    = state.get("lead_email")
#     lead_platform = state.get("lead_platform")
#     reply         = ""

#     if awaiting == "name":
#         if len(user_input) > 1:
#             lead_name = user_input.title()
#             awaiting  = "email"
#         reply = f"Thanks, {lead_name}! 😊 Could you share your email address?"

#     elif awaiting == "email":
#         if validate_email(user_input):
#             lead_email = user_input.lower()
#             awaiting   = "platform"
#             reply = "Perfect! And which platform do you mainly create for? (e.g., YouTube, Instagram, TikTok)"
#         else:
#             reply = "Hmm, that doesn't look like a valid email. Could you double-check and re-enter it?"

#     elif awaiting == "platform":
#         if validate_platform(user_input):
#             lead_platform = user_input.title()
#             awaiting      = None
#         else:
#             reply = "Could you specify your platform? (e.g., YouTube, Instagram, TikTok, Twitch)"

#         if lead_platform:
#             # ── All 3 fields collected → fire the tool ─────────────────
#             result = mock_lead_capture(lead_name, lead_email, lead_platform)
#             if result["status"] == "success":
#                 reply = (
#                     f"🎉 You're all set, {lead_name}!\n\n"
#                     f"Our team will reach out to you at {lead_email} shortly "
#                     f"to get your AutoStream Pro account set up for your {lead_platform} channel.\n\n"
#                     f"In the meantime, feel free to start your 7-day free trial — no credit card needed!\n"
#                     f"Reference ID: {result['lead_id']}"
#                 )
#             else:
#                 reply = f"Oops! Something went wrong: {result['message']}. Please try again."

#             return {
#                 **state,
#                 "messages"       : [AIMessage(content=reply)],
#                 "lead_name"      : lead_name,
#                 "lead_email"     : lead_email,
#                 "lead_platform"  : lead_platform,
#                 "lead_captured"  : result["status"] == "success",
#                 "awaiting_field" : None,
#                 "collecting_lead": False,
#             }

#     else:
#         # ── First time high intent detected — start collection ─────────
#         system = SystemMessage(content=(
#             "You are Alex, sales assistant for AutoStream. "
#             "The user just showed interest in signing up. "
#             "Warmly acknowledge their interest, say you would love to get them set up, "
#             "and ask for their full name to get started. Keep it natural and short."
#         ))
#         response = llm.invoke([system] + state["messages"])
#         reply    = response.content
#         awaiting = "name"

#     return {
#         **state,
#         "messages"       : [AIMessage(content=reply)],
#         "lead_name"      : lead_name,
#         "lead_email"     : lead_email,
#         "lead_platform"  : lead_platform,
#         "awaiting_field" : awaiting,
#         "collecting_lead": True,
#         "lead_captured"  : False,
#     }


# # ── Router ────────────────────────────────────────────────────────────────────

# def route_intent(state: AgentState) -> str:
#     """
#     Route to the correct node based on intent and current collection state.
#     If we're mid-lead-collection, always continue that flow.
#     """
#     if state.get("lead_captured"):
#         return "greeting"

#     if state.get("collecting_lead") or state.get("awaiting_field"):
#         return "lead_collection"

#     intent = state.get("intent", "greeting")
#     if intent == "high_intent":
#         return "lead_collection"
#     elif intent == "inquiry":
#         return "inquiry"
#     else:
#         return "greeting"


# # ── Build the Graph ───────────────────────────────────────────────────────────

# def build_agent() -> StateGraph:
#     graph = StateGraph(AgentState)

#     # Add nodes
#     graph.add_node("detect_intent",    detect_intent_node)
#     graph.add_node("greeting",         greeting_node)
#     graph.add_node("inquiry",          inquiry_node)
#     graph.add_node("lead_collection",  lead_collection_node)

#     # Entry point
#     graph.set_entry_point("detect_intent")

#     # Conditional routing after intent detection
#     graph.add_conditional_edges(
#         "detect_intent",
#         route_intent,
#         {
#             "greeting"       : "greeting",
#             "inquiry"        : "inquiry",
#             "lead_collection": "lead_collection",
#         }
#     )

#     # All response nodes -> END
#     graph.add_edge("greeting",        END)
#     graph.add_edge("inquiry",         END)
#     graph.add_edge("lead_collection", END)

#     return graph.compile()


# # ── Initial State Factory ─────────────────────────────────────────────────────

# def initial_state() -> AgentState:
#     return {
#         "messages"       : [],
#         "intent"         : "greeting",
#         "collecting_lead": False,
#         "lead_name"      : None,
#         "lead_email"     : None,
#         "lead_platform"  : None,
#         "lead_captured"  : False,
#         "awaiting_field" : None,
#     }









# """
# agent.py - Core LangGraph Conversational Agent
# AutoStream Social-to-Lead Agentic Workflow
# LLM: Groq (llama-3.1-8b-instant) - FREE & Fast
# """

# import os
# from typing import Annotated, Optional
# from typing_extensions import TypedDict

# from langchain_core.messages import (
#     AIMessage, HumanMessage, SystemMessage, BaseMessage,
# )
# from langchain_groq import ChatGroq
# from langgraph.graph import StateGraph, END
# from langgraph.graph.message import add_messages

# from rag import retrieve_context
# from tools import mock_lead_capture, validate_email, validate_platform

# # ── LLM — Groq (FREE, no quota issues) ───────────────────────────────────────
# llm = ChatGroq(
#     model="llama-3.1-8b-instant",
#     temperature=0.4,
#     api_key=os.environ.get("GROQ_API_KEY"),
# )


# # ── Agent State ───────────────────────────────────────────────────────────────
# class AgentState(TypedDict):
#     messages        : Annotated[list[BaseMessage], add_messages]
#     intent          : str
#     collecting_lead : bool
#     lead_name       : Optional[str]
#     lead_email      : Optional[str]
#     lead_platform   : Optional[str]
#     lead_captured   : bool
#     lead_id         : Optional[str]
#     awaiting_field  : Optional[str]


# # ── Intent Classifier ─────────────────────────────────────────────────────────
# def classify_intent(user_message: str, history: list[BaseMessage]) -> str:
#     history_text = "\n".join(
#         f"{'User' if isinstance(m, HumanMessage) else 'Agent'}: {m.content}"
#         for m in history[-6:]
#     )
#     prompt = f"""You are an intent classifier for AutoStream, a SaaS video editing product.

# Classify the user's latest message into EXACTLY one of these three intents:
# 1. greeting     -> Hello, hi, casual chat, how are you
# 2. inquiry      -> Questions about pricing, features, plans, policies
# 3. high_intent  -> Ready to sign up, buy, try, start, wants the product

# Conversation so far:
# {history_text}

# Latest user message: "{user_message}"

# Reply with ONLY one word: greeting, inquiry, or high_intent"""

#     response = llm.invoke([HumanMessage(content=prompt)])
#     intent = response.content.strip().lower().replace(".", "").replace("!", "")

#     if intent not in ("greeting", "inquiry", "high_intent"):
#         msg = user_message.lower()
#         if any(k in msg for k in ["sign up","subscribe","buy","try","start",
#                                     "get started","want to","pro plan","register","join"]):
#             return "high_intent"
#         elif any(k in msg for k in ["price","cost","feature","plan","refund",
#                                      "support","how","what","tell me","explain"]):
#             return "inquiry"
#         return "greeting"
#     return intent


# # ── Nodes ─────────────────────────────────────────────────────────────────────
# def detect_intent_node(state: AgentState) -> AgentState:
#     last_human = next((m for m in reversed(state["messages"]) if isinstance(m, HumanMessage)), None)
#     if not last_human:
#         return {**state, "intent": "greeting"}
#     intent = classify_intent(last_human.content, state["messages"])
#     return {**state, "intent": intent}


# def greeting_node(state: AgentState) -> AgentState:
#     system = SystemMessage(content=(
#         "You are Alex, a friendly sales assistant for AutoStream — an AI-powered "
#         "video editing SaaS for content creators. "
#         "Keep responses short, warm, and welcoming. "
#         "Briefly mention AutoStream and invite the user to ask about pricing or features."
#     ))
#     response = llm.invoke([system] + state["messages"])
#     return {**state, "messages": [AIMessage(content=response.content)]}


# def inquiry_node(state: AgentState) -> AgentState:
#     last_human = next((m for m in reversed(state["messages"]) if isinstance(m, HumanMessage)), None)
#     query   = last_human.content if last_human else ""
#     context = retrieve_context(query)
#     system  = SystemMessage(content=(
#         "You are Alex, a knowledgeable sales assistant for AutoStream.\n\n"
#         "Use ONLY the following knowledge base to answer accurately.\n"
#         "Be concise and helpful. End by asking if they'd like to get started.\n\n"
#         f"KNOWLEDGE BASE:\n{context}"
#     ))
#     response = llm.invoke([system] + state["messages"])
#     return {**state, "messages": [AIMessage(content=response.content)]}


# def lead_collection_node(state: AgentState) -> AgentState:
#     last_human = next((m for m in reversed(state["messages"]) if isinstance(m, HumanMessage)), None)
#     user_input  = last_human.content.strip() if last_human else ""
#     awaiting    = state.get("awaiting_field")
#     lead_name   = state.get("lead_name")
#     lead_email  = state.get("lead_email")
#     lead_platform = state.get("lead_platform")
#     reply = ""

#     if awaiting == "name":
#         if len(user_input) > 1:
#             lead_name = user_input.title()
#             awaiting  = "email"
#         reply = f"Thanks, {lead_name}! 😊 Could you share your email address?"

#     elif awaiting == "email":
#         if validate_email(user_input):
#             lead_email = user_input.lower()
#             awaiting   = "platform"
#             reply = "Perfect! And which platform do you mainly create for? (e.g., YouTube, Instagram, TikTok)"
#         else:
#             reply = "Hmm, that doesn't look like a valid email. Could you double-check?"

#     elif awaiting == "platform":
#         if validate_platform(user_input):
#             lead_platform = user_input.title()
#             awaiting      = None
#         else:
#             reply = "Could you specify your platform? (e.g., YouTube, Instagram, TikTok)"

#         if lead_platform:
#             result = mock_lead_capture(lead_name, lead_email, lead_platform)
#             lead_id = result.get("lead_id", "")
#             if result["status"] == "success":
#                 reply = (
#                     f"🎉 You're all set, {lead_name}!\n\n"
#                     f"Our team will reach out to you at {lead_email} shortly "
#                     f"to get your AutoStream Pro account set up for your {lead_platform} channel.\n\n"
#                     f"Feel free to start your 7-day free trial — no credit card needed!\n"
#                     f"Reference ID: {lead_id}"
#                 )
#             else:
#                 reply = f"Oops! Something went wrong: {result['message']}. Please try again."

#             return {
#                 **state,
#                 "messages"      : [AIMessage(content=reply)],
#                 "lead_name"     : lead_name,
#                 "lead_email"    : lead_email,
#                 "lead_platform" : lead_platform,
#                 "lead_captured" : result["status"] == "success",
#                 "lead_id"       : lead_id,
#                 "awaiting_field": None,
#                 "collecting_lead": False,
#             }
#     else:
#         system = SystemMessage(content=(
#             "You are Alex, sales assistant for AutoStream. "
#             "The user just showed interest in signing up. "
#             "Warmly acknowledge their interest and ask for their full name to get started. "
#             "Keep it natural and short."
#         ))
#         response = llm.invoke([system] + state["messages"])
#         reply    = response.content
#         awaiting = "name"

#     return {
#         **state,
#         "messages"      : [AIMessage(content=reply)],
#         "lead_name"     : lead_name,
#         "lead_email"    : lead_email,
#         "lead_platform" : lead_platform,
#         "awaiting_field": awaiting,
#         "collecting_lead": True,
#         "lead_captured" : False,
#         "lead_id"       : None,
#     }


# # ── Router ────────────────────────────────────────────────────────────────────
# def route_intent(state: AgentState) -> str:
#     if state.get("lead_captured"):
#         return "greeting"
#     if state.get("collecting_lead") or state.get("awaiting_field"):
#         return "lead_collection"
#     intent = state.get("intent", "greeting")
#     if intent == "high_intent":
#         return "lead_collection"
#     elif intent == "inquiry":
#         return "inquiry"
#     return "greeting"


# # ── Build Graph ───────────────────────────────────────────────────────────────
# def build_agent():
#     graph = StateGraph(AgentState)
#     graph.add_node("detect_intent",   detect_intent_node)
#     graph.add_node("greeting",        greeting_node)
#     graph.add_node("inquiry",         inquiry_node)
#     graph.add_node("lead_collection", lead_collection_node)
#     graph.set_entry_point("detect_intent")
#     graph.add_conditional_edges("detect_intent", route_intent, {
#         "greeting"       : "greeting",
#         "inquiry"        : "inquiry",
#         "lead_collection": "lead_collection",
#     })
#     graph.add_edge("greeting",        END)
#     graph.add_edge("inquiry",         END)
#     graph.add_edge("lead_collection", END)
#     return graph.compile()


# def initial_state() -> AgentState:
#     return {
#         "messages"      : [],
#         "intent"        : "greeting",
#         "collecting_lead": False,
#         "lead_name"     : None,
#         "lead_email"    : None,
#         "lead_platform" : None,
#         "lead_captured" : False,
#         "lead_id"       : None,
#         "awaiting_field": None,
#     }











"""
agent.py  —  LangGraph Conversational Agent (Improved)
========================================================
Improvements:
  1. Few-Shot Prompting in classify_intent  →  Accurate "negative intent" detection
  2. negative_intent router  →  "I don't want Pro" se back to inquiry
  3. SQLite Checkpointer  →  Conversation history persist hoti hai automatically
  4. Email re-ask loop  →  Galat email → dobara same field puchha jata hai
"""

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
from langgraph.checkpoint.sqlite import SqliteSaver  # ← SQLite Checkpointer

from rag import retrieve_context
from tools import mock_lead_capture, validate_email, validate_platform

# ── LLM ──────────────────────────────────────────────────────────────────────
llm = ChatGroq(
    model="llama-3.1-8b-instant",
    temperature=0.4,
    api_key=os.environ.get("GROQ_API_KEY"),
)

# ── SQLite Checkpointer ───────────────────────────────────────────────────────
# Har user ki conversation automatically DB mein save hogi
# thread_id = user_id  (Flask app mein pass karein)
DB_PATH  = os.path.join(os.path.dirname(__file__), "autostream.db")
# _memory  = SqliteSaver.from_conn_string(DB_PATH)
conn = sqlite3.connect(DB_PATH, check_same_thread=False)
_memory = SqliteSaver(conn)

# ── Agent State ───────────────────────────────────────────────────────────────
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


# ── Intent Classifier (Few-Shot Prompting) ────────────────────────────────────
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
        for m in history[-6:]  # Last 6 messages ka context
    )

    # ── Few-Shot Examples (yahi key improvement hai) ──────────────────────────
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

IMPORTANT RULES:
- "I don't want X" or "not interested" or "no thanks" → ALWAYS negative_intent
- "I want X" or "sign me up" → ALWAYS high_intent  
- Questions about product → ALWAYS inquiry
- Casual chat → ALWAYS greeting

Reply with EXACTLY one word (lowercase only): greeting, inquiry, high_intent, or negative_intent"""

    response = llm.invoke([HumanMessage(content=prompt)])
    intent   = response.content.strip().lower().replace(".", "").replace("!", "")

    VALID_INTENTS = {"greeting", "inquiry", "high_intent", "negative_intent"}
    if intent not in VALID_INTENTS:
        # Keyword fallback (safety net)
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


# ── Nodes ─────────────────────────────────────────────────────────────────────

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


# def lead_collection_node(state: AgentState) -> AgentState:
#     """
#     High-intent users se name → email → platform collect karo sequentially.
#     Improvement: Galat email pe loop back hota hai (sirf wahi field dobara puchho).
#     """
#     last_human = next(
#         (m for m in reversed(state["messages"]) if isinstance(m, HumanMessage)), None
#     )
#     user_input    = last_human.content.strip() if last_human else ""
#     awaiting      = state.get("awaiting_field")
#     lead_name     = state.get("lead_name")
#     lead_email    = state.get("lead_email")
#     lead_platform = state.get("lead_platform")
#     reply         = ""

#     # ── Step 1: Name collect karo ─────────────────────────────────────────
#     if awaiting == "name":
#         if len(user_input) > 1:
#             lead_name = user_input.title()
#             awaiting  = "email"
#             reply = f"Thanks, {lead_name}! 😊 Could you share your email address?"
#         else:
#             reply = "Could you share your full name to get started?"

#     # ── Step 2: Email collect karo (loop on invalid) ──────────────────────
#     elif awaiting == "email":
#         if validate_email(user_input):
#             lead_email = user_input.lower()
#             awaiting   = "platform"
#             reply = "Perfect! And which platform do you mainly create for? (e.g., YouTube, Instagram, TikTok)"
#         else:
#             # ← KEY IMPROVEMENT: Galat email → same field dobara puchho
#             reply = (
#                 f"Hmm, '{user_input}' doesn't look like a valid email address. 🤔\n"
#                 "Could you double-check and re-enter it? "
#                 "(Format should be like: you@example.com)"
#             )
#             # awaiting stays "email" — loop back!

#     # ── Step 3: Platform collect karo ────────────────────────────────────
#     elif awaiting == "platform":
#         if validate_platform(user_input):
#             lead_platform = user_input.title()
#             awaiting      = None

#             # All 3 fields ready → fire mock_lead_capture
#             result  = mock_lead_capture(lead_name, lead_email, lead_platform)
#             lead_id = result.get("lead_id", "")

#             if result["status"] == "success":
#                 reply = (
#                     f"🎉 You're all set, {lead_name}!\n\n"
#                     f"Our team will reach out at {lead_email} shortly to get your "
#                     f"AutoStream account set up for your {lead_platform} channel.\n\n"
#                     f"Start your 7-day free trial now — no credit card needed!\n"
#                     f"Reference ID: `{lead_id}`"
#                 )
#             else:
#                 reply = f"Oops! Something went wrong: {result['message']}. Please try again."

#             return {
#                 **state,
#                 "messages"       : [AIMessage(content=reply)],
#                 "lead_name"      : lead_name,
#                 "lead_email"     : lead_email,
#                 "lead_platform"  : lead_platform,
#                 "lead_captured"  : result["status"] == "success",
#                 "lead_id"        : lead_id,
#                 "awaiting_field" : None,
#                 "collecting_lead": False,
#             }
#         else:
#             reply = (
#                 "Which platform do you create content for? "
#                 "(e.g., YouTube, Instagram, TikTok, Twitter, LinkedIn, Twitch)"
#             )

#     # ── Step 0: High intent detected for first time → ask name ────────────
#     else:
#         system = SystemMessage(content=(
#             "You are Alex, sales assistant for AutoStream. "
#             "The user just expressed interest in signing up. "
#             "Warmly acknowledge their interest, and ask for their full name to get started. "
#             "Keep it natural and friendly — 2 sentences max."
#         ))
#         response = llm.invoke([system] + state["messages"])
#         reply    = response.content
#         awaiting = "name"

#     return {
#         **state,
#         "messages"       : [AIMessage(content=reply)],
#         "lead_name"      : lead_name,
#         "lead_email"     : lead_email,
#         "lead_platform"  : lead_platform,
#         "awaiting_field" : awaiting,
#         "collecting_lead": True,
#         "lead_captured"  : False,
#         "lead_id"        : None,
#     }
# def lead_collection_node(state: AgentState) -> AgentState:
#     """
#     High-intent users se name → email → platform collect karo sequentially.
#     Improved: Better validation and user experience.
#     """
#     last_human = next(
#         (m for m in reversed(state["messages"]) if isinstance(m, HumanMessage)), None
#     )
#     user_input    = last_human.content.strip() if last_human else ""
#     awaiting      = state.get("awaiting_field")
#     lead_name     = state.get("lead_name")
#     lead_email    = state.get("lead_email")
#     lead_platform = state.get("lead_platform")
#     reply         = ""

#     # ── Step 1: Name collect karo ─────────────────────────────────────────
#     if awaiting == "name":
#         if len(user_input) >= 2:  # Minimum 2 characters
#             lead_name = user_input.title()
#             awaiting  = "email"
#             reply = f"Thanks, {lead_name}! 😊 Could you share your email address?"
#         else:
#             reply = "Could you share your full name to get started? (At least 2 characters)"

#     # ── Step 2: Email collect karo (loop on invalid) ──────────────────────
#     elif awaiting == "email":
#         if validate_email(user_input):
#             lead_email = user_input.lower()
#             awaiting   = "platform"
#             reply = "Perfect! And which platform do you mainly create for? (e.g., YouTube, Instagram, TikTok, Facebook)"
#         else:
#             # Galat email → same field dobara puchho
#             reply = (
#                 f"Hmm, '{user_input}' doesn't look like a valid email address. 🤔\n"
#                 "Please enter a valid email address (e.g., name@example.com)"
#             )
#             # awaiting stays "email" — loop back!

#     # ── Step 3: Platform collect karo ────────────────────────────────────
#     elif awaiting == "platform":
#         if validate_platform(user_input):
#             lead_platform = user_input.title()
#             awaiting      = None

#             # All 3 fields ready → fire mock_lead_capture
#             result  = mock_lead_capture(lead_name, lead_email, lead_platform)
#             lead_id = result.get("lead_id", "")

#             if result["status"] == "success":
#                 reply = (
#                     f"🎉 Excellent! You're all set, {lead_name}!\n\n"
#                     f"📧 Confirmation sent to: {lead_email}\n"
#                     f"🎬 Platform: {lead_platform}\n\n"
#                     f"Our team will reach out within 24 hours to activate your "
#                     f"AutoStream Pro plan. You'll get:\n"
#                     f"✅ Unlimited 4K videos\n"
#                     f"✅ AI-powered captions\n"
#                     f"✅ 24/7 priority support\n\n"
#                     f"Reference ID: `{lead_id}`\n\n"
#                     f"Need anything else? I'm here to help! 🚀"
#                 )
#             else:
#                 reply = f"⚠️ Sorry, there was an issue: {result['message']}. Could you try sharing your details again?"

#             return {
#                 **state,
#                 "messages"       : [AIMessage(content=reply)],
#                 "lead_name"      : lead_name,
#                 "lead_email"     : lead_email,
#                 "lead_platform"  : lead_platform,
#                 "lead_captured"  : result["status"] == "success",
#                 "lead_id"        : lead_id,
#                 "awaiting_field" : None,
#                 "collecting_lead": False,
#             }
#         else:
#             reply = (
#                 "Which platform do you create content for?\n"
#                 "Options: YouTube, Instagram, TikTok, Facebook, Twitter, LinkedIn, Twitch, Snapchat"
#             )

#     # ── Step 0: High intent detected for first time → ask name ────────────
#     else:
#         # Check if we already have a warm conversation
#         last_few = state["messages"][-3:] if len(state["messages"]) > 0 else []
#         has_history = len(last_few) > 1
        
#         if has_history:
#             reply = "I love your enthusiasm! 🎯 Let me get you started. What's your full name?"
#         else:
#             reply = "Awesome! I'm excited to help you get started with AutoStream. Could you tell me your name?"
        
#         awaiting = "name"

#     return {
#         **state,
#         "messages"       : [AIMessage(content=reply)],
#         "lead_name"      : lead_name,
#         "lead_email"     : lead_email,
#         "lead_platform"  : lead_platform,
#         "awaiting_field" : awaiting,
#         "collecting_lead": True,
#         "lead_captured"  : False,
#         "lead_id"        : None,
#     }
# def lead_collection_node(state: AgentState) -> AgentState:
#     """
#     Sequentially collect Name → Email → Platform.
#     Robust validation aur multi-turn memory ke sath.
#     """
#     # 1. User ka last message nikalna
#     last_human = next(
#         (m for m in reversed(state["messages"]) if isinstance(m, HumanMessage)), None
#     )
#     user_input = last_human.content.strip() if last_human else ""
    
#     # Current state variables
#     awaiting      = state.get("awaiting_field")
#     lead_name     = state.get("lead_name")
#     lead_email    = state.get("lead_email")
#     lead_platform = state.get("lead_platform")
#     reply         = ""
    
#     # ── STEP 1: Name Collection ─────────────────────────────────────────
#     if awaiting == "name":
#         # Check if name is not just numbers or random symbols
#         if len(user_input) >= 2 and any(c.isalpha() for c in user_input):
#             lead_name = user_input.title()
#             awaiting  = "email"
#             reply = f"Thanks, {lead_name}! 😊 Ab apna email address batao taaki hum setup complete kar sakein?"
#         else:
#             reply = "Please tell me your real name (kam se kam 2 characters) taaki main aapko register kar sakun."

#     # ── STEP 2: Email Collection (with Validation) ──────────────────────
#     elif awaiting == "email":
#         if validate_email(user_input):
#             lead_email = user_input.lower()
#             awaiting   = "platform"
#             reply = "Great! Last sawal—aap mainly kaunse platform ke liye videos banate ho? (YouTube, Instagram, ya TikTok?)"
#         else:
#             reply = (
#                 f"Hmm, '{user_input}' sahi email nahi lag raha. 🤔\n"
#                 "Please ek valid email share karein (example: name@email.com)"
#             )
#             # awaiting stays "email"

#     # ── STEP 3: Platform Collection & Final Save ────────────────────────
#     # elif awaiting == "platform":
#     #     if validate_platform(user_input):
#     #         lead_platform = user_input.title()
#     #         awaiting      = None  # Collection khatam!

#     #         # Tools.py wala function call karna
#     #         # user_id pass karna zaruri hai persistence ke liye
#     #         result = mock_lead_capture(lead_name, lead_email, lead_platform)
#     #         lead_id = result.get("lead_id", "")

#     #         if result["status"] == "success":
#     #             reply = (
#     #                 f"🎉 Mubarak ho, {lead_name}! Aapka registration ho gaya hai.\n\n"
#     #                 f"📧 Email: {lead_email}\n"
#     #                 f"🎬 Platform: {lead_platform}\n"
#     #                 f"🆔 Reference ID: `{lead_id}`\n\n"
#     #                 f"Hamari team 24 ghante mein aapse contact karegi. Kya main kuch aur madad kar sakta hoon? 🚀"
#     #             )
#     #         else:
#     #             reply = f"⚠️ Oops! Kuch technical issue hua: {result['message']}. Kya hum firse try karein?"

#     #         return {
#     #             **state,
#     #             "messages"       : [AIMessage(content=reply)],
#     #             "lead_name"      : lead_name,
#     #             "lead_email"     : lead_email,
#     #             "lead_platform"  : lead_platform,
#     #             "lead_captured"  : result["status"] == "success",
#     #             "lead_id"        : lead_id,
#     #             "awaiting_field" : None,
#     #             "collecting_lead": False,
#     #         }
#         # else:
#         #     reply = "Main in platforms ko support karta hoon: YouTube, Instagram, TikTok. Aap inme se kaunsa use karte ho?"
#     # ── Step 3: Platform collect karo ────────────────────────────────────
#     elif awaiting == "platform":
#         if validate_platform(user_input):
#             lead_platform = user_input.title()
            
#             # YAHAN SE CHANGE HAI: Jaise hi platform mila, turant save karo
#             # Wait mat karo, seedha function call karo
#             result = mock_lead_capture(lead_name, lead_email, lead_platform)
#             lead_id = result.get("lead_id", "")

#             if result["status"] == "success":
#                 # Final Success Message jo aap chahte hain
#                 reply = (
#                     f"🎉 Excellent! You're all set, {lead_name}!\n\n"
#                     f"📧 Confirmation sent to: {lead_email}\n"
#                     f"🎬 Platform: {lead_platform}\n\n"
#                     f"Reference ID: `{lead_id}`"
#                 )
                
#                 # Database mein bhi save karein (database.py use karke)
#                 # save_lead(lead_id, state.get("user_id"), lead_name, lead_email, lead_platform, datetime.now().isoformat())

#                 return {
#                     **state,
#                     "messages"       : [AIMessage(content=reply)],
#                     "lead_name"      : lead_name,
#                     "lead_email"     : lead_email,
#                     "lead_platform"  : lead_platform,
#                     "lead_captured"  : True,      # ← YE SABSE ZARURI HAI
#                     "lead_id"        : lead_id,
#                     "awaiting_field" : None,      # Clear field
#                     "collecting_lead": False,     # Stop collection
#                 }
#             else:
#                 reply = f"⚠️ Error: {result['message']}"
#         else:
#             reply = "Please enter a valid platform (YouTube, Instagram, or TikTok)."

#     # ── STEP 0: Pehli baar High Intent detect hona ──────────────────────
#     else:
#         # Check if user already provided name in the first message
#         # Example: "Hi, I'm Rahul and I want to buy Pro"
#         reply = "I'm excited to help you get started with AutoStream Pro! 🎯 Pehle aapka naam bataiye?"
#         awaiting = "name"
#         state["collecting_lead"] = True

#     return {
#         **state,
#         "messages"       : [AIMessage(content=reply)],
#         "lead_name"      : lead_name,
#         "lead_email"     : lead_email,
#         "lead_platform"  : lead_platform,
#         "awaiting_field" : awaiting,
#         "collecting_lead": True,
#         "lead_captured"  : False,
#     }
import re
from langchain_core.messages import HumanMessage, AIMessage

def lead_collection_node(state: AgentState) -> AgentState:
    """
    Sequentially collect Name → Email → Platform.
    Includes interrupt handling to prevent validation loops.
    """
    # 1. User ka last message nikalna
    last_human = next(
        (m for m in reversed(state["messages"]) if isinstance(m, HumanMessage)), None
    )
    user_input = last_human.content.strip() if last_human else ""
    user_input_lower = user_input.lower()
    
    # ── GUARDRAIL: Agar user topic change kare (e.g., "hii", "kya kar sakte ho") ──
    # Isse wo "email missing" wala loop toot jayega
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
    
    # ── STEP 1: Name Collection ─────────────────────────────────────────
    if awaiting == "name":
        if len(user_input) >= 2 and any(c.isalpha() for c in user_input):
            lead_name = user_input.title()
            awaiting  = "email"
            reply = f"Thanks, {lead_name}! 😊 Ab apna email address batao taaki hum setup complete kar sakein?"
        else:
            reply = "Please tell me your real name (at least 2 characters) taaki main register kar sakun."

    # ── STEP 2: Email Collection (Improved Validation) ──────────────────
    elif awaiting == "email":
        # Regex check taaki "nikita@gmail.com" jaisa sahi email accept ho jaye
        email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        
        if re.match(email_pattern, user_input):
            lead_email = user_input.lower()
            awaiting   = "platform"
            reply = "Great! Last sawal—aap mainly kaunse platform ke liye videos banate ho? (YouTube, Instagram, ya TikTok?)"
        else:
            # Agar '@' missing hai ya format galat hai
            reply = f"Hmm, '{user_input}' sahi email nahi lag raha. 🧐 Please correct email enter karein (e.g., name@email.com)."

    # ── STEP 3: Platform Collection & Final Save ────────────────────────
    elif awaiting == "platform":
        # validate_platform function tools.py se aayega
        if validate_platform(user_input):
            lead_platform = user_input.title()
            
            # Tools.py wala function call (Leads.json mein save karne ke liye)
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

    # ── STEP 0: Initial Start (High Intent Detected) ───────────────────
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
# ── Router ────────────────────────────────────────────────────────────────────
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

    # ← KEY: Negative intent ko mid-collection se bhi handle karo
    if intent == "negative_intent":
        return "negative_intent"

    if state.get("collecting_lead") or state.get("awaiting_field"):
        return "lead_collection"

    if intent == "high_intent":
        return "lead_collection"
    elif intent == "inquiry":
        return "inquiry"
    return "greeting"


# ── Build Graph ───────────────────────────────────────────────────────────────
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
    graph.add_node("negative_intent", negative_intent_node)  # ← New node

    graph.set_entry_point("detect_intent")

    graph.add_conditional_edges("detect_intent", route_intent, {
        "greeting"        : "greeting",
        "inquiry"         : "inquiry",
        "lead_collection" : "lead_collection",
        "negative_intent" : "negative_intent",  # ← New edge
    })

    graph.add_edge("greeting",        END)
    graph.add_edge("inquiry",         END)
    graph.add_edge("lead_collection", END)
    graph.add_edge("negative_intent", END)

    # ← SQLite checkpointer attach karo — har turn ke baad state save hogi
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