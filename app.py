# """
# app.py - FastAPI Backend Server
# AutoStream AI Agent - Web UI Version

# Run with: python app.py
# Then open: http://localhost:8000
# """

# import os
# import json
# import uuid
# from typing import Optional
# from fastapi import FastAPI, Request
# from fastapi.responses import HTMLResponse, JSONResponse
# from fastapi.staticfiles import StaticFiles
# from pydantic import BaseModel
# from dotenv import load_dotenv
# from langchain_core.messages import HumanMessage, AIMessage

# load_dotenv()

# # ── Import agent ──────────────────────────────────────────────────────────────
# from agent import build_agent, initial_state

# app = FastAPI()
# agent = build_agent()

# # ── In-memory session store ───────────────────────────────────────────────────
# sessions: dict = {}


# # ── Request/Response Models ───────────────────────────────────────────────────
# class ChatRequest(BaseModel):
#     session_id: str
#     message: str

# class ResetRequest(BaseModel):
#     session_id: str


# # ── Routes ────────────────────────────────────────────────────────────────────

# @app.get("/", response_class=HTMLResponse)
# async def serve_ui():
#     with open("index.html", "r", encoding="utf-8") as f:
#         return f.read()


# @app.post("/chat")
# async def chat(req: ChatRequest):
#     session_id = req.session_id
#     user_msg   = req.message.strip()

#     if not user_msg:
#         return JSONResponse({"error": "Empty message"}, status_code=400)

#     # Load or create session state
#     state = sessions.get(session_id, initial_state())
#     state["messages"] = state.get("messages", []) + [HumanMessage(content=user_msg)]

#     try:
#         result = agent.invoke(state)
#     except Exception as e:
#         return JSONResponse({"error": str(e)}, status_code=500)

#     # Save updated state
#     sessions[session_id] = result

#     # Extract AI reply
#     last_ai = next(
#         (m for m in reversed(result["messages"]) if isinstance(m, AIMessage)),
#         None
#     )
#     reply = last_ai.content if last_ai else "Sorry, I couldn't process that."

#     return JSONResponse({
#         "reply"         : reply,
#         "intent"        : result.get("intent", ""),
#         "lead_captured" : result.get("lead_captured", False),
#         "lead_name"     : result.get("lead_name", ""),
#         "lead_email"    : result.get("lead_email", ""),
#         "lead_platform" : result.get("lead_platform", ""),
#         "lead_id"       : result.get("lead_id", ""),
#     })


# @app.post("/reset")
# async def reset(req: ResetRequest):
#     sessions[req.session_id] = initial_state()
#     return JSONResponse({"status": "reset"})


# @app.get("/new-session")
# async def new_session():
#     sid = str(uuid.uuid4())
#     sessions[sid] = initial_state()
#     return JSONResponse({"session_id": sid})


# # ── Run ───────────────────────────────────────────────────────────────────────
# if __name__ == "__main__":
#     import uvicorn
#     print("\n🎬  AutoStream Agent UI starting...")
#     print("    Open in browser: http://localhost:8000\n")
#     uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True)




# """
# app.py - FastAPI Backend Server with Authentication
# AutoStream AI Agent - Web UI Version
# Run with: python app.py  →  open http://localhost:8000
# """

# import os
# import uuid
# from fastapi import FastAPI, Header
# from fastapi.responses import HTMLResponse, JSONResponse
# from pydantic import BaseModel
# from dotenv import load_dotenv
# from langchain_core.messages import HumanMessage, AIMessage
# from typing import Optional

# load_dotenv()

# from agent import build_agent, initial_state
# from auth  import register_user, login_user, verify_token

# app   = FastAPI()
# agent = build_agent()
# sessions: dict = {}

# class RegisterRequest(BaseModel):
#     username : str
#     email    : str
#     password : str

# class LoginRequest(BaseModel):
#     username_or_email : str
#     password          : str

# class ChatRequest(BaseModel):
#     message : str

# def get_current_user(authorization: Optional[str] = None):
#     if not authorization or not authorization.startswith("Bearer "):
#         return None
#     return verify_token(authorization.split(" ", 1)[1])

# @app.get("/", response_class=HTMLResponse)
# async def serve_ui():
#     with open("index.html", "r", encoding="utf-8") as f:
#         return f.read()

# @app.post("/auth/register")
# async def register(req: RegisterRequest):
#     result = register_user(req.username, req.email, req.password)
#     if not result["success"]:
#         return JSONResponse({"error": result["error"]}, status_code=400)
#     return JSONResponse(result)

# @app.post("/auth/login")
# async def login(req: LoginRequest):
#     result = login_user(req.username_or_email, req.password)
#     if not result["success"]:
#         return JSONResponse({"error": result["error"]}, status_code=401)
#     return JSONResponse(result)

# @app.get("/auth/me")
# async def me(authorization: Optional[str] = Header(default=None)):
#     user = get_current_user(authorization)
#     if not user:
#         return JSONResponse({"error": "Unauthorized"}, status_code=401)
#     return JSONResponse(user)

# @app.post("/chat")
# async def chat(req: ChatRequest, authorization: Optional[str] = Header(default=None)):
#     user = get_current_user(authorization)
#     if not user:
#         return JSONResponse({"error": "Please login to chat."}, status_code=401)
#     user_id  = user["user_id"]
#     user_msg = req.message.strip()
#     if not user_msg:
#         return JSONResponse({"error": "Empty message"}, status_code=400)
#     state = sessions.get(user_id, initial_state())
#     state["messages"] = state.get("messages", []) + [HumanMessage(content=user_msg)]
#     try:
#         result = agent.invoke(state)
#     except Exception as e:
#         return JSONResponse({"error": str(e)}, status_code=500)
#     sessions[user_id] = result
#     last_ai = next((m for m in reversed(result["messages"]) if isinstance(m, AIMessage)), None)
#     return JSONResponse({
#         "reply"         : last_ai.content if last_ai else "Sorry, try again.",
#         "intent"        : result.get("intent", ""),
#         "lead_captured" : result.get("lead_captured", False),
#         "lead_name"     : result.get("lead_name", ""),
#         "lead_email"    : result.get("lead_email", ""),
#         "lead_platform" : result.get("lead_platform", ""),
#         "lead_id"       : result.get("lead_id", ""),
#     })

# @app.post("/reset")
# async def reset(authorization: Optional[str] = Header(default=None)):
#     user = get_current_user(authorization)
#     if not user:
#         return JSONResponse({"error": "Unauthorized"}, status_code=401)
#     sessions[user["user_id"]] = initial_state()
#     return JSONResponse({"status": "reset"})

# if __name__ == "__main__":
#     import uvicorn
#     print("\n🎬  AutoStream Agent UI starting...")
#     print("    Open in browser: http://localhost:8000\n")
#     uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True)















"""
app.py  —  Flask Backend Server (Complete)
===========================================
Routes:
    POST /auth/register  → New user banao, JWT do
    POST /auth/login     → Login karo, JWT do
    GET  /auth/me        → Token se user info lo
    POST /chat           → Message bhejo, AI reply lo
    POST /reset          → New chat start karo (history clear)
    GET  /history        → Purani chat history load karo
    GET  /               → index.html serve karo

Install:
    pip install flask flask-cors PyJWT langchain-groq langgraph chromadb sentence-transformers

Run:
    python app.py
    → http://localhost:5000
"""

import os
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS

from langchain_core.messages import HumanMessage

# ── Our modules ───────────────────────────────────────────────────────────────
from database import (
    init_db, create_user, get_user_by_username, get_user_by_email,
    get_user_by_id, save_message, get_history, clear_history, save_lead, get_db
)
from auth import (
    hash_password, verify_password, create_token, verify_token,
    extract_token_from_header, generate_user_id,
)
from agent import build_agent, initial_state


from dotenv import load_dotenv
load_dotenv()
# ── Flask App ─────────────────────────────────────────────────────────────────
app = Flask(__name__, static_folder=".")
CORS(app)  # Frontend se cross-origin requests allow karo

# ── Initialize DB & Agent ─────────────────────────────────────────────────────
init_db()
agent_graph = build_agent()

# ── Per-user agent state store (in-memory cache) ─────────────────────────────
# LangGraph checkpointer main persistence handle karta hai.
# Yeh dict sirf agent non-message state cache ke liye hai.
_user_states: dict[str, dict] = {}


# ── Auth Helper ───────────────────────────────────────────────────────────────
def _get_current_user() -> dict:
    """
    Request header se JWT token nikalo, verify karo, user return karo.
    Raises ValueError agar token invalid/missing.
    """
    token   = extract_token_from_header(request.headers.get("Authorization"))
    payload = verify_token(token)
    user    = get_user_by_id(payload["user_id"])
    if not user:
        raise ValueError("User not found.")
    return user


# ═════════════════════════════════════════════════════════════════════════════
# Auth Routes
# ═════════════════════════════════════════════════════════════════════════════

@app.route("/auth/register", methods=["POST"])
def register():
    """
    New user register karo.
    Body: { username, email, password }
    Returns: { token, username, user_id }
    """
    data     = request.get_json() or {}
    username = (data.get("username") or "").strip()
    email    = (data.get("email")    or "").strip().lower()
    password = (data.get("password") or "").strip()

    # ── Validation ─────────────────────────────────────────────────────────
    if not username or not email or not password:
        return jsonify({"error": "Username, email aur password required hain."}), 400

    if len(username) < 3:
        return jsonify({"error": "Username kam se kam 3 characters ka hona chahiye."}), 400

    if "@" not in email or "." not in email.split("@")[-1]:
        return jsonify({"error": "Valid email address enter karo."}), 400

    if len(password) < 6:
        return jsonify({"error": "Password kam se kam 6 characters ka hona chahiye."}), 400

    # ── Duplicate check ────────────────────────────────────────────────────
    if get_user_by_username(username):
        return jsonify({"error": f"Username '{username}' already use ho raha hai."}), 409

    if get_user_by_email(email):
        return jsonify({"error": "Yeh email already registered hai."}), 409

    # ── Create user ────────────────────────────────────────────────────────
    user_id = generate_user_id()
    create_user(user_id, username, email, hash_password(password))

    token = create_token(user_id, username)
    return jsonify({"token": token, "username": username, "user_id": user_id}), 201


@app.route("/auth/login", methods=["POST"])
def login():
    """
    Login karo.
    Body: { username_or_email, password }
    Returns: { token, username, user_id }
    """
    data            = request.get_json() or {}
    username_or_email = (data.get("username_or_email") or "").strip()
    password        = (data.get("password") or "").strip()

    if not username_or_email or not password:
        return jsonify({"error": "Username/email aur password required hain."}), 400

    # ── User dhundho ───────────────────────────────────────────────────────
    user = get_user_by_username(username_or_email)
    if not user:
        user = get_user_by_email(username_or_email)

    if not user:
        return jsonify({"error": "User nahi mila. Register karo ya username check karo."}), 401

    if not verify_password(password, user["password"]):
        return jsonify({"error": "Galat password."}), 401

    token = create_token(user["user_id"], user["username"])
    return jsonify({
        "token"   : token,
        "username": user["username"],
        "user_id" : user["user_id"],
    }), 200


@app.route("/auth/me", methods=["GET"])
def me():
    """
    Token se current user info lo.
    Returns: { username, user_id, email }
    """
    try:
        user = _get_current_user()
        return jsonify({
            "user_id" : user["user_id"],
            "username": user["username"],
            "email"   : user["email"],
        }), 200
    except ValueError as e:
        return jsonify({"error": str(e)}), 401


# ═════════════════════════════════════════════════════════════════════════════
# Chat Routes
# ═════════════════════════════════════════════════════════════════════════════

# @app.route("/chat", methods=["POST"])
# def chat():
#     """
#     User ka message process karo, AI reply return karo.
#     Body: { message }
#     Returns: { reply, intent, lead_captured, lead_name, lead_email, lead_platform, lead_id }
#     """
#     try:
#         user = _get_current_user()
#     except ValueError as e:
#         return jsonify({"error": str(e)}), 401

#     data    = request.get_json() or {}
#     message = (data.get("message") or "").strip()
#     if not message:
#         return jsonify({"error": "Message khali hai."}), 400

#     user_id = user["user_id"]

#     # ── User ki saved state load karo ─────────────────────────────────────
#     # LangGraph checkpointer se state milti hai via thread_id
#     state = _user_states.get(user_id, initial_state())

#     # User message add karo
#     state["messages"] = state.get("messages", []) + [HumanMessage(content=message)]

#     # ── Agent invoke karo (SQLite checkpointer se state auto-save) ────────
#     config = {"configurable": {"thread_id": user_id}}
#     result = agent_graph.invoke(state, config=config)

#     # ── Updated state save karo ───────────────────────────────────────────
#     _user_states[user_id] = result

#     # ── Latest AI reply nikalo ─────────────────────────────────────────────
#     from langchain_core.messages import AIMessage
#     ai_reply = next(
#         (m.content for m in reversed(result["messages"]) if isinstance(m, AIMessage)),
#         "Sorry, kuch problem aayi. Please try again."
#     )

#     intent = result.get("intent", "greeting")

#     # ── Conversation history mein save karo ───────────────────────────────
#     save_message(user_id, "user",      message,  intent)
#     save_message(user_id, "assistant", ai_reply, intent)

#     # ── Lead SQLite mein bhi save karo ───────────────────────────────────
#     if result.get("lead_captured") and result.get("lead_id"):
#         from datetime import datetime
#         try:
#             save_lead(
#                 lead_id     = result["lead_id"],
#                 user_id     = user_id,
#                 name        = result.get("lead_name", ""),
#                 email       = result.get("lead_email", ""),
#                 platform    = result.get("lead_platform", ""),
#                 captured_at = datetime.now().isoformat(),
#             )
#         except Exception:
#             pass  # Duplicate lead_id pe silently fail karo

#     response = {
#         "reply"        : ai_reply,
#         "intent"       : intent,
#         "lead_captured": result.get("lead_captured", False),
#         "lead_name"    : result.get("lead_name"),
#         "lead_email"   : result.get("lead_email"),
#         "lead_platform": result.get("lead_platform"),
#         "lead_id"      : result.get("lead_id"),
#     }
#     return jsonify(response), 200

# app.py mein update karein
# @app.route("/chat", methods=["POST"])
# def chat():
#     try:
#         user = _get_current_user()
#     except ValueError as e:
#         return jsonify({"error": str(e)}), 401

#     user_id = user["user_id"]
#     data = request.json
#     user_msg = data.get("message")

#     if not user_msg:
#         return jsonify({"error": "Message khali hai."}), 400

#     # Thread ID user ki ID hogi taaki har user ki apni history ho
#     config = {"configurable": {"thread_id": user_id}}
    
#     # Checkpointer (SqliteSaver) khud hi history load kar lega
#     input_state = {"messages": [HumanMessage(content=user_msg)]}
    
#     # FIXED: Use 'agent_graph' instead of 'agent'
#     result = agent_graph.invoke(input_state, config=config)
    
#     # Database mein manually bhi save karein (Sidebar mein dikhane ke liye)
#     from langchain_core.messages import AIMessage
    
#     save_message(user_id, "user", user_msg, result.get("intent"))
    
#     last_ai = next((m for m in reversed(result["messages"]) if isinstance(m, AIMessage)), None)
#     ai_content = last_ai.content if last_ai else "Error"
    
#     save_message(user_id, "assistant", ai_content, result.get("intent"))
    
#     return jsonify({
#         "reply": ai_content, 
#         "intent": result.get("intent"),
#         "lead_captured": result.get("lead_captured", False),
#         "lead_name": result.get("lead_name"),
#         "lead_email": result.get("lead_email"),
#         "lead_platform": result.get("lead_platform"),
#         "lead_id": result.get("lead_id")
#     })
@app.route("/chat", methods=["POST"])
def chat():
    try:
        user = _get_current_user()
    except ValueError as e:
        return jsonify({"error": str(e)}), 401

    user_id = user["user_id"]
    data = request.json
    user_msg = data.get("message")

    if not user_msg:
        return jsonify({"error": "Message khali hai."}), 400

    # Thread ID user ki ID hogi taaki har user ki apni history ho
    config = {"configurable": {"thread_id": user_id}}
    
    # Checkpointer (SqliteSaver) khud hi history load kar lega
    input_state = {"messages": [HumanMessage(content=user_msg)]}
    
    # FIXED: Use 'agent_graph' instead of 'agent'
    result = agent_graph.invoke(input_state, config=config)
    
    # Database mein manually bhi save karein (Sidebar mein dikhane ke liye)
    from langchain_core.messages import AIMessage
    
    # Save user message
    save_message(user_id, "user", user_msg, result.get("intent", "unknown"))
    
    # Get AI reply
    last_ai = next((m for m in reversed(result["messages"]) if isinstance(m, AIMessage)), None)
    ai_content = last_ai.content if last_ai else "Error"
    
    # Save AI response
    save_message(user_id, "assistant", ai_content, result.get("intent", "unknown"))
    
    # If lead was captured, also save to leads table
    if result.get("lead_captured") and result.get("lead_id"):
        from datetime import datetime
        try:
            save_lead(
                lead_id=result["lead_id"],
                user_id=user_id,
                name=result.get("lead_name", ""),
                email=result.get("lead_email", ""),
                platform=result.get("lead_platform", ""),
                captured_at=datetime.now().isoformat(),
            )
        except Exception as e:
            print(f"Lead save error: {e}")
    
    return jsonify({
        "reply": ai_content,
        "intent": result.get("intent", "unknown"),
        "lead_captured": result.get("lead_captured", False),
        "lead_name": result.get("lead_name"),
        "lead_email": result.get("lead_email"),
        "lead_platform": result.get("lead_platform"),
        "lead_id": result.get("lead_id"),
        "awaiting_field": result.get("awaiting_field")  # For frontend to show input hints
    })
@app.route("/history", methods=["GET"])
def history():
    """
    User ki purani chat history load karo.
    Frontend page load pe call hota hai — ChatGPT jaisi history show karne ke liye.

    Returns: [ { role, content, intent, created_at }, ... ]
    """
    try:
        user = _get_current_user()
    except ValueError as e:
        return jsonify({"error": str(e)}), 401

    messages = get_history(user["user_id"], limit=100)
    return jsonify({"messages": messages}), 200


@app.route("/reset", methods=["POST"])
def reset():
    """
    New chat shuru karo — current user ki history clear karo.
    LangGraph checkpointer state bhi reset hogi.
    """
    try:
        user = _get_current_user()
    except ValueError as e:
        return jsonify({"error": str(e)}), 401

    user_id = user["user_id"]

    # In-memory state clear karo
    _user_states.pop(user_id, None)

    # SQLite conversation history clear karo
    clear_history(user_id)

    return jsonify({"status": "ok", "message": "Chat reset ho gaya!"}), 200


@app.route("/api/history", methods=["GET"])
def get_history_api():
    user = _get_current_user()
    if not user:
        return jsonify({"history": []}), 401
    
    # Check karein database.py mein function ka naam kya hai.
    # Agar 'get_history' hai, toh wahi likhein:
    try:
        from database import get_history  # Ensure import is correct
        history = get_history(user["user_id"]) 
        return jsonify({"history": history})
    except Exception as e:
        print(f"History Error: {e}")
        return jsonify({"history": []})
    
# @app.route("/api/history/sessions", methods=["GET"])
# def get_sessions_api():
#     try:
#         user = _get_current_user()
#         from database import get_user_sessions
#         sessions = get_user_sessions(user["user_id"])
#         return jsonify({"sessions": sessions})
#     except Exception as e:
#         return jsonify({"error": str(e)}), 401
@app.route("/api/history/sessions", methods=["GET"])
def get_sessions_api():
    try:
        user = _get_current_user()
        user_id = user["user_id"]
        
        # Direct database query
        conn = get_db()
        rows = conn.execute("""
            SELECT content, created_at 
            FROM conversations 
            WHERE user_id = ? AND role = 'user'
            ORDER BY created_at DESC
            LIMIT 10
        """, (user_id,)).fetchall()
        conn.close()
        
        print(f"DEBUG - user_id: {user_id}, rows found: {len(rows)}")  # terminal mein dikhega
        
        sessions = []
        for row in rows:
            sessions.append({
                "thread_id": user_id,
                "title": row["content"][:35] if row["content"] else "Chat"
            })
        
        return jsonify({"sessions": sessions})
    except Exception as e:
        print(f"Sessions error: {e}")
        return jsonify({"error": str(e)}), 401
# ═════════════════════════════════════════════════════════════════════════════
# Static File Serving
# ═════════════════════════════════════════════════════════════════════════════

@app.route("/")
def index():
    """index.html serve karo."""
    return send_from_directory(".", "index.html")


@app.route("/<path:filename>")
def static_files(filename):
    """CSS, JS, images serve karo."""
    return send_from_directory(".", filename)















# @app.route("/api/history", methods=["GET"])
# def get_history_api():
#     user = _get_current_user()
#     # database.py se history fetch karo
#     history = get_chat_history(user["user_id"]) 
#     return jsonify({"history": history})




# ═════════════════════════════════════════════════════════════════════════════
# Run Server
# ═════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    print("\n" + "=" * 55)
    print("  🎬  AutoStream AI Agent Server")
    print("=" * 55)
    print(f"  Database : autostream.db")
    print(f"  URL      : http://localhost:5000")
    print("=" * 55 + "\n")
    app.run(debug=True, host="0.0.0.0", port=5000)













