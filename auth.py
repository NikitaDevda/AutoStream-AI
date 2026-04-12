import hashlib
import os
import uuid

import jwt  
from datetime import datetime, timedelta, timezone

SECRET_KEY = os.environ.get("JWT_SECRET", "autostream-dev-secret-change-in-prod-!!!")
ALGORITHM  = "HS256"
TOKEN_EXPIRY_DAYS = 7


# Password Hashing 
def hash_password(password: str) -> str:
    """
    Password ko securely hash karo (salt + SHA-256).
    Format: "hex_salt:hex_hash"

    Note: Production mein bcrypt ya argon2 use karo.
    Yahan SHA-256 internship project ke liye thik hai.
    """
    salt   = os.urandom(16).hex()                              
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


# JWT Token 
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
