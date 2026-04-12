**AutoStream AI Assistant**
An Agentic AI Workflow for Social-to-Lead Automation

**Project Overview**
I built AutoStream to help content creators and small businesses manage their leads without manual effort. This isn't just a simple chatbot; it’s an AI Agent that understands user intent. Whether a user is just saying "Hi," asking about product pricing, or showing interest in buying, the agent routes the conversation perfectly. It uses RAG (Retrieval-Augmented Generation) to fetch real data from a knowledge base and automatically captures lead details (Name, Email, Platform) into a database.

**Key Features**
1. Intent-Based Routing: Uses LangGraph to decide the flow. It detects if the user intent is a greeting, product_inquiry, or lead_collection.
2. Smart RAG Pipeline: Integrated a knowledge_base.json with ChromaDB/FAISS. The bot provides accurate pricing and policy info instead of hallucinating.
3. Automated Lead Capture: When the AI senses "High Intent," it triggers a tool to collect and validate user info, saving it to a CRM-style SQLite database.
4. Secure User System: Includes a full Auth module with JWT tokens and password hashing.
5. Conversation Persistence: Uses a SQLite Checkpointer, so the bot remembers the chat history even if the user logs out and logs back in.
6. Modern UI: A clean, glassmorphic dashboard built with HTML/CSS and Vanilla JS for a premium feel.

**Tech Stack**
Backend: Python (FastAPI)
AI Framework: LangGraph, LangChain
Database: SQLite (for Users, Chats, and Leads)
Vector Store: ChromaDB / FAISS (for RAG)
Frontend: HTML5, CSS3 (Sora Font), JavaScript

**How the Code is Organized**
agent.py: The "brain" of the project. Contains the LangGraph state machine.
rag.py: Handles document retrieval logic.
app.py: The FastAPI server that connects the AI to the web interface.
database.py: Manages all SQLite operations (much better than simple JSON files).
auth.py: Handles secure login and signup logic.
tools.py: Helper functions for validating emails and saving lead data.

**Setup & Installation**
Clone the repo:

Bash
git clone https://github.com/yourusername/autostream-ai.git
cd autostream-ai
Install dependencies:

Bash
pip install fastapi uvicorn langchain langchain-google-genai langgraph chromadb python-dotenv
Set your API Key:
Create a .env file and add: GOOGLE_API_KEY=your_key_here

Run the app:

Bash
python app.py
Access the UI at http://localhost:8000.

**Challenges I Solved**
State Management: I had to ensure the bot didn't "forget" the user's name halfway through lead collection. I solved this using LangGraph's Annotated states.
Database Migration: When I needed to add support for multiple chat sessions, I wrote a fix_db.py script to update the SQLite schema without losing existing user data.
UI/UX: I focused on making the "Intent Badge" update in real-time on the frontend so users can see the AI "thinking."
