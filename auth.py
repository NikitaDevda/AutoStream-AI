# """
# auth.py - Authentication Module
# Handles user registration, login, JWT tokens, and password hashing.
# Uses a local JSON file as a simple user database.
# """

# import os
# import json
# import uuid
# import hashlib
# import hmac
# import base64
# import time
# from typing import Optional

# USERS_FILE = os.path.join(os.path.dirname(__file__), "users.json")
# SECRET_KEY = os.environ.get("SECRET_KEY", "autostream-secret-key-change-in-production")
# TOKEN_EXPIRY = 60 * 60 * 24  # 24 hours


# # ── User DB helpers ───────────────────────────────────────────────────────────

# def _load_users() -> dict:
#     if not os.path.exists(USERS_FILE):
#         return {}
#     with open(USERS_FILE, "r") as f:
#         try:
#             return json.load(f)
#         except Exception:
#             return {}


# def _save_users(users: dict):
#     with open(USERS_FILE, "w") as f:
#         json.dump(users, f, indent=2)


# # ── Password helpers ──────────────────────────────────────────────────────────

# def _hash_password(password: str) -> str:
#     salt = os.urandom(16).hex()
#     hashed = hashlib.pbkdf2_hmac(
#         "sha256", password.encode(), salt.encode(), 100_000
#     ).hex()
#     return f"{salt}:{hashed}"


# def _verify_password(password: str, stored: str) -> bool:
#     try:
#         salt, hashed = stored.split(":")
#         check = hashlib.pbkdf2_hmac(
#             "sha256", password.encode(), salt.encode(), 100_000
#         ).hex()
#         return hmac.compare_digest(check, hashed)
#     except Exception:
#         return False


# # ── Simple JWT-like token ─────────────────────────────────────────────────────

# def _create_token(user_id: str, username: str) -> str:
#     payload = f"{user_id}|{username}|{int(time.time()) + TOKEN_EXPIRY}"
#     sig = hmac.new(
#         SECRET_KEY.encode(), payload.encode(), hashlib.sha256
#     ).hexdigest()
#     token_data = base64.urlsafe_b64encode(f"{payload}|{sig}".encode()).decode()
#     return token_data


# def _verify_token(token: str) -> Optional[dict]:
#     try:
#         decoded  = base64.urlsafe_b64decode(token.encode()).decode()
#         parts    = decoded.rsplit("|", 1)
#         if len(parts) != 2:
#             return None
#         payload, sig = parts
#         expected_sig = hmac.new(
#             SECRET_KEY.encode(), payload.encode(), hashlib.sha256
#         ).hexdigest()
#         if not hmac.compare_digest(sig, expected_sig):
#             return None
#         uid, username, expiry = payload.split("|")
#         if int(time.time()) > int(expiry):
#             return None
#         return {"user_id": uid, "username": username}
#     except Exception:
#         return None


# # ── Public API ────────────────────────────────────────────────────────────────

# def register_user(username: str, email: str, password: str) -> dict:
#     """Register a new user. Returns success/error dict."""
#     if len(username.strip()) < 3:
#         return {"success": False, "error": "Username must be at least 3 characters."}
#     if "@" not in email or "." not in email.split("@")[-1]:
#         return {"success": False, "error": "Invalid email address."}
#     if len(password) < 6:
#         return {"success": False, "error": "Password must be at least 6 characters."}

#     users = _load_users()

#     # Check duplicates
#     for u in users.values():
#         if u["username"].lower() == username.strip().lower():
#             return {"success": False, "error": "Username already taken."}
#         if u["email"].lower() == email.strip().lower():
#             return {"success": False, "error": "Email already registered."}

#     user_id = str(uuid.uuid4())
#     users[user_id] = {
#         "user_id"    : user_id,
#         "username"   : username.strip(),
#         "email"      : email.strip().lower(),
#         "password"   : _hash_password(password),
#         "created_at" : int(time.time()),
#     }
#     _save_users(users)

#     token = _create_token(user_id, username.strip())
#     return {
#         "success"  : True,
#         "token"    : token,
#         "username" : username.strip(),
#         "user_id"  : user_id,
#     }


# def login_user(username_or_email: str, password: str) -> dict:
#     """Login with username or email. Returns success/error dict."""
#     users = _load_users()
#     found = None

#     for u in users.values():
#         if (u["username"].lower() == username_or_email.strip().lower() or
#                 u["email"].lower() == username_or_email.strip().lower()):
#             found = u
#             break

#     if not found:
#         return {"success": False, "error": "User not found."}
#     if not _verify_password(password, found["password"]):
#         return {"success": False, "error": "Incorrect password."}

#     token = _create_token(found["user_id"], found["username"])
#     return {
#         "success"  : True,
#         "token"    : token,
#         "username" : found["username"],
#         "user_id"  : found["user_id"],
#     }


# def verify_token(token: str) -> Optional[dict]:
#     """Verify a token and return user info or None."""
#     return _verify_token(token)







"""
auth.py  —  Authentication Layer (JWT)
========================================
ChatGPT jaisa flow:
  1. User register/login karta hai
  2. Server ek JWT token deta hai
  3. Browser token localStorage mein save karta hai
  4. Har request mein "Authorization: Bearer <token>" header bheja jata hai
  5. Server token verify karta hai → user pehchanta hai

Install:
    pip install PyJWT
"""

import hashlib
import os
import uuid

import jwt  # PyJWT library
from datetime import datetime, timedelta, timezone

# ── Secret Key ────────────────────────────────────────────────────────────────
# Production mein: strong random secret, environment variable se lo
SECRET_KEY = os.environ.get("JWT_SECRET", "autostream-dev-secret-change-in-prod-!!!")
ALGORITHM  = "HS256"
TOKEN_EXPIRY_DAYS = 7


# ── Password Hashing ──────────────────────────────────────────────────────────
def hash_password(password: str) -> str:
    """
    Password ko securely hash karo (salt + SHA-256).
    Format: "hex_salt:hex_hash"

    Note: Production mein bcrypt ya argon2 use karo.
    Yahan SHA-256 internship project ke liye thik hai.
    """
    salt   = os.urandom(16).hex()                              # Random 16-byte salt
    hashed = hashlib.sha256((salt + password).encode()).hexdigest()
    return f"{salt}:{hashed}"


def verify_password(password: str, stored_hash: str) -> bool:
    """
    User ka password stored hash se match karo.

    Args:
        password    : User ne jo type kiya
        stored_hash : DB mein stored "salt:hash" string

    Returns:
        True agar password sahi hai
    """
    try:
        salt, expected_hash = stored_hash.split(":", 1)
        actual_hash = hashlib.sha256((salt + password).encode()).hexdigest()
        # Timing-safe comparison (timing attack se bachne ke liye)
        return _safe_compare(actual_hash, expected_hash)
    except Exception:
        return False


def _safe_compare(a: str, b: str) -> bool:
    """
    Constant-time string comparison.
    Regular == se timing attack ho sakta hai.
    """
    if len(a) != len(b):
        return False
    result = 0
    for x, y in zip(a, b):
        result |= ord(x) ^ ord(y)
    return result == 0


# ── JWT Token ─────────────────────────────────────────────────────────────────
def create_token(user_id: str, username: str) -> str:
    """
    JWT token banao.
    Token mein: user_id, username, aur expiry date hoti hai.

    Args:
        user_id  : User ka unique UUID
        username : Display name

    Returns:
        JWT string (browser localStorage mein store hoga)
    """
    payload = {
        "user_id" : user_id,
        "username": username,
        "exp"     : datetime.now(timezone.utc) + timedelta(days=TOKEN_EXPIRY_DAYS),
        "iat"     : datetime.now(timezone.utc),   # Issued at
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def verify_token(token: str) -> dict:
    """
    Token verify karo aur payload return karo.

    Args:
        token : Bearer token (Authorization header se)

    Returns:
        dict: { user_id, username }

    Raises:
        ValueError: Token invalid ya expired hai
    """
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return {
            "user_id" : payload["user_id"],
            "username": payload["username"],
        }
    except jwt.ExpiredSignatureError:
        raise ValueError("Session expired. Please login again.")
    except jwt.InvalidTokenError as e:
        raise ValueError(f"Invalid token: {e}")


def extract_token_from_header(auth_header: str | None) -> str:
    """
    Flask request.headers.get('Authorization') se token nikalo.

    Expected format: "Bearer <token>"
    """
    if not auth_header:
        raise ValueError("Authorization header missing.")
    parts = auth_header.split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise ValueError("Authorization format: 'Bearer <token>'")
    return parts[1]


def generate_user_id() -> str:
    """Naya unique user ID banao (UUID4)."""
    return str(uuid.uuid4())