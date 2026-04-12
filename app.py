import os
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS

from langchain_core.messages import HumanMessage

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
app = Flask(__name__, static_folder=".")
CORS(app)

init_db()
agent_graph = build_agent()

_user_states: dict[str, dict] = {}


# Auth Helper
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

    if not username or not email or not password:
        return jsonify({"error": "Username, email aur password required hain."}), 400

    if len(username) < 3:
        return jsonify({"error": "Username kam se kam 3 characters ka hona chahiye."}), 400

    if "@" not in email or "." not in email.split("@")[-1]:
        return jsonify({"error": "Valid email address enter karo."}), 400

    if len(password) < 6:
        return jsonify({"error": "Password kam se kam 6 characters ka hona chahiye."}), 400

    if get_user_by_username(username):
        return jsonify({"error": f"Username '{username}' already use ho raha hai."}), 409

    if get_user_by_email(email):
        return jsonify({"error": "Yeh email already registered hai."}), 409

    # Create user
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

    config = {"configurable": {"thread_id": user_id}}
    input_state = {"messages": [HumanMessage(content=user_msg)]}
    result = agent_graph.invoke(input_state, config=config)
    
    from langchain_core.messages import AIMessage
    
    save_message(user_id, "user", user_msg, result.get("intent", "unknown"))
    
    last_ai = next((m for m in reversed(result["messages"]) if isinstance(m, AIMessage)), None)
    ai_content = last_ai.content if last_ai else "Error"

    save_message(user_id, "assistant", ai_content, result.get("intent", "unknown"))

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
    _user_states.pop(user_id, None)
    clear_history(user_id)

    return jsonify({"status": "ok", "message": "Chat reset ho gaya!"}), 200


@app.route("/api/history", methods=["GET"])
def get_history_api():
    user = _get_current_user()
    if not user:
        return jsonify({"history": []}), 401
    
    try:
        from database import get_history  
        history = get_history(user["user_id"]) 
        return jsonify({"history": history})
    except Exception as e:
        print(f"History Error: {e}")
        return jsonify({"history": []})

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
        
        print(f"DEBUG - user_id: {user_id}, rows found: {len(rows)}")  
        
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


@app.route("/")
def index():
    """index.html serve karo."""
    return send_from_directory(".", "index.html")


@app.route("/<path:filename>")
def static_files(filename):
    """CSS, JS, images serve karo."""
    return send_from_directory(".", filename)

if __name__ == "__main__":
    print("\n" + "=" * 55)
    print("  🎬  AutoStream AI Agent Server")
    print("=" * 55)
    print(f"  Database : autostream.db")
    print(f"  URL      : http://localhost:5000")
    print("=" * 55 + "\n")
    app.run(debug=True, host="0.0.0.0", port=5000)













