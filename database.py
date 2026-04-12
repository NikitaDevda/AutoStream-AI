"""
database.py  —  SQLite Database Layer
========================================
users.json ki jagah ab SQLite use hoga.

Tables:
    users         → Login info (hashed password)
    conversations → Chat history (user ki purani messages)
    leads         → Captured leads (CRM replacement)

SQLite kyun?
  ✅ Zero server setup — sirf ek .db file
  ✅ Production-ready for small/medium apps
  ✅ LangGraph ka SQLite checkpointer bhi isi file pe kaam karta hai
  ✅ Internship projects ke liye best choice

Install:
    sqlite3 Python ke saath built-in hai — koi install nahi chahiye!
"""

import sqlite3
import os
import time

DB_PATH = os.path.join(os.path.dirname(__file__), "autostream.db")


# ── Connection helper ─────────────────────────────────────────────────────────
def get_db() -> sqlite3.Connection:
    """
    SQLite connection kholo.
    row_factory = sqlite3.Row → rows ko dict ki tarah access kar sako.

    Usage:
        conn = get_db()
        row  = conn.execute("SELECT * FROM users WHERE user_id=?", (uid,)).fetchone()
        conn.close()
        print(row["username"])  # Dict-style access
    """
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")  # Better concurrent write performance
    conn.execute("PRAGMA foreign_keys=ON")   # FK constraints enforce karo
    return conn


# ── Schema Initialization ─────────────────────────────────────────────────────
def init_db() -> None:
    """
    Saari tables create karo (agar pehle se nahi hain).
    app.py startup pe ek baar call karo.
    """
    conn = get_db()
    c    = conn.cursor()

    # ── Users Table ────────────────────────────────────────────────────────
    # users.json ka replacement
    c.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id    TEXT PRIMARY KEY,
            username   TEXT UNIQUE NOT NULL,
            email      TEXT UNIQUE NOT NULL,
            password   TEXT NOT NULL,        -- "salt:hashed_password" format
            created_at INTEGER NOT NULL      -- Unix timestamp
        )
    """)

    # ── Conversations Table ────────────────────────────────────────────────
    # ChatGPT jaisi history ke liye
    c.execute("""
        CREATE TABLE IF NOT EXISTS conversations (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id    TEXT    NOT NULL,
            thread_id  TEXT    DEFAULT 'default',
            role       TEXT    NOT NULL,     -- 'user' ya 'assistant'
            content    TEXT    NOT NULL,
            intent     TEXT    DEFAULT NULL, -- classify_intent ka result
            created_at INTEGER NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
        )
    """)

    # ── Leads Table ───────────────────────────────────────────────────────
    # mock_lead_capture ka data yahan bhi save hoga
    c.execute("""
        CREATE TABLE IF NOT EXISTS leads (
            lead_id      TEXT PRIMARY KEY,
            user_id      TEXT,               -- NULL agar guest user
            name         TEXT NOT NULL,
            email        TEXT NOT NULL,
            platform     TEXT NOT NULL,
            captured_at  TEXT NOT NULL,      -- ISO format datetime
            status       TEXT DEFAULT 'new', -- new | contacted | converted
            FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE SET NULL
        )
    """)

    conn.commit()
    conn.close()
    print(f"✅ Database initialized: {DB_PATH}")


# ── User CRUD ─────────────────────────────────────────────────────────────────
def create_user(user_id: str, username: str, email: str, hashed_password: str) -> None:
    """Naya user register karo."""
    conn = get_db()
    conn.execute(
        "INSERT INTO users (user_id, username, email, password, created_at) VALUES (?,?,?,?,?)",
        (user_id, username, email, hashed_password, int(time.time()))
    )
    conn.commit()
    conn.close()


def get_user_by_username(username: str) -> dict | None:
    """Username se user dhundho."""
    conn = get_db()
    row  = conn.execute(
        "SELECT * FROM users WHERE username=?", (username,)
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def get_user_by_email(email: str) -> dict | None:
    """Email se user dhundho."""
    conn = get_db()
    row  = conn.execute(
        "SELECT * FROM users WHERE email=?", (email.lower(),)
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def get_user_by_id(user_id: str) -> dict | None:
    """user_id se user dhundho."""
    conn = get_db()
    row  = conn.execute(
        "SELECT * FROM users WHERE user_id=?", (user_id,)
    ).fetchone()
    conn.close()
    return dict(row) if row else None


# ── Conversation CRUD ─────────────────────────────────────────────────────────
def save_message(user_id: str, role: str, content: str, intent: str = None) -> None:
    """
    Ek message conversation history mein save karo.

    Args:
        user_id : Logged-in user ka ID
        role    : 'user' ya 'assistant'
        content : Message text
        intent  : (Optional) Detected intent
    """
    conn = get_db()
    conn.execute(
        "INSERT INTO conversations (user_id, role, content, intent, created_at) VALUES (?,?,?,?,?)",
        (user_id, role, content, intent, int(time.time()))
    )
    conn.commit()
    conn.close()


def get_history(user_id: str, limit: int = 50) -> list[dict]:
    """
    User ki purani conversations load karo.
    Frontend pe /history endpoint se call hota hai.

    Returns:
        List of { role, content, intent, created_at } dicts
    """
    conn = get_db()
    rows = conn.execute(
        """SELECT role, content, intent, created_at
           FROM conversations
           WHERE user_id=?
           ORDER BY created_at ASC
           LIMIT ?""",
        (user_id, limit)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def clear_history(user_id: str) -> None:
    """New Chat button pe user ki history clear karo."""
    conn = get_db()
    conn.execute("DELETE FROM conversations WHERE user_id=?", (user_id,))
    conn.commit()
    conn.close()


# ── Lead CRUD ─────────────────────────────────────────────────────────────────
def save_lead(lead_id: str, user_id: str, name: str,
              email: str, platform: str, captured_at: str) -> None:
    """Lead ko SQLite mein save karo (leads.json ke saath parallel)."""
    conn = get_db()
    conn.execute(
        """INSERT OR IGNORE INTO leads
           (lead_id, user_id, name, email, platform, captured_at)
           VALUES (?,?,?,?,?,?)""",
        (lead_id, user_id, name, email, platform, captured_at)
    )
    conn.commit()
    conn.close()


def get_all_leads() -> list[dict]:
    """Admin ke liye saare leads."""
    conn  = get_db()
    rows  = conn.execute("SELECT * FROM leads ORDER BY captured_at DESC").fetchall()
    conn.close()
    return [dict(r) for r in rows]


# def get_user_sessions(user_id):
#     """Har user ke unique threads aur unka pehla message fetch karein."""
#     conn = get_db()
#     # Ye query har thread ka pehla user message nikaalti hai title ke liye
#     rows = conn.execute("""
#         SELECT thread_id, content as title 
#         FROM conversations 
#         WHERE user_id = ? AND role = 'user'
#         GROUP BY thread_id 
#         ORDER BY created_at DESC
#     """, (user_id,)).fetchall()
#     conn.close()
#     return [dict(r) for r in rows]
def get_user_sessions(user_id):
    conn = get_db()
    rows = conn.execute("""
        SELECT 
            MIN(content) as title,
            MAX(created_at) as last_time
        FROM conversations 
        WHERE user_id = ? AND role = 'user'
        ORDER BY last_time DESC
        LIMIT 10
    """, (user_id,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]