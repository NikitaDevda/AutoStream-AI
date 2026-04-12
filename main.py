"""
main.py - AutoStream Conversational AI Agent
Entry point for the CLI chat interface.

Usage:
    python main.py

Environment Variables:
    ANTHROPIC_API_KEY  → Required for Claude 3 Haiku
"""

import os
import sys
from dotenv import load_dotenv
from langchain_core.messages import HumanMessage

# Load .env file if present
load_dotenv()

# ── Check API key before importing agent ─────────────────────────────────────
if not os.environ.get("GROQ_API_KEY"):
    print("\n❌  GROQ_API_KEY not found!")
    print("    Please set it in a .env file:\n")
    print("    GROQ_API_KEY=your_gemini_key_here\n")
    sys.exit(1)

from agent import build_agent, initial_state   # noqa: E402  (import after env check)


# ── CLI Banner ────────────────────────────────────────────────────────────────

BANNER = """
╔══════════════════════════════════════════════════════════╗
║                                                          ║
║   🎬  AutoStream AI Assistant  |  Powered by ServiceHive ║
║                                                          ║
║   I can help you with:                                   ║
║   • Pricing & Plan information                           ║
║   • Features & Capabilities                              ║
║   • Getting started with AutoStream                      ║
║                                                          ║
║   Type  'quit' or 'exit' to end the conversation.        ║
║   Type  'reset' to start a new conversation.             ║
╚══════════════════════════════════════════════════════════╝
"""


def print_agent(text: str):
    """Print agent response with styling."""
    print(f"\n🤖  Alex: {text}\n")


def print_user(text: str):
    """Echo user input with styling."""
    print(f"👤  You : {text}")


def print_separator():
    print("─" * 60)


# ── Main Chat Loop ────────────────────────────────────────────────────────────

def run():
    print(BANNER)

    agent = build_agent()
    state = initial_state()

    print_separator()
    print("  Session started. Say hi to get started!")
    print_separator()

    while True:
        try:
            user_input = input("\n👤  You : ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\n\n👋  Thanks for chatting! Goodbye.\n")
            break

        if not user_input:
            continue

        # ── Special commands ───────────────────────────────────────────────
        if user_input.lower() in ("quit", "exit", "bye", "goodbye"):
            print("\n🤖  Alex: Thanks for chatting! Hope to see you on AutoStream soon. 👋\n")
            break

        if user_input.lower() == "reset":
            state = initial_state()
            print("\n🔄  Conversation reset. Starting fresh!\n")
            print_separator()
            continue

        if user_input.lower() in ("help", "?"):
            print("\n📖  Commands: 'quit' to exit | 'reset' to restart | just chat normally!\n")
            continue

        # ── Add user message to state ──────────────────────────────────────
        state["messages"] = state.get("messages", []) + [HumanMessage(content=user_input)]

        # ── Invoke the agent ───────────────────────────────────────────────
        try:
            result = agent.invoke(state)
        except Exception as e:
            print(f"\n⚠️   Error: {e}")
            print("    Please check your API key and try again.\n")
            continue

        # ── Extract and display the agent's reply ──────────────────────────
        from langchain_core.messages import AIMessage
        last_ai = next(
            (m for m in reversed(result["messages"]) if isinstance(m, AIMessage)),
            None
        )

        if last_ai:
            print_agent(last_ai.content)

        # ── Update state with full result ──────────────────────────────────
        state = result

        # ── Show intent badge (helpful for demo) ──────────────────────────
        intent = result.get("intent", "")
        if intent:
            badge = {
                "greeting"   : "💬 [Greeting]",
                "inquiry"    : "🔍 [Product Inquiry]",
                "high_intent": "🔥 [High Intent Detected!]",
            }.get(intent, "")
            if badge:
                print(f"     {badge}")

        # ── Lead captured confirmation ─────────────────────────────────────
        if result.get("lead_captured") and not state.get("_lead_notified"):
            print("\n" + "✅ " * 20)
            print("  LEAD SUCCESSFULLY CAPTURED IN SYSTEM")
            print("✅ " * 20 + "\n")
            state["_lead_notified"] = True

        print_separator()


# ── Entry ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    run()