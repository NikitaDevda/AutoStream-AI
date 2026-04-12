# """
# tools.py - Tool Execution Layer
# Contains the mock_lead_capture function and any future tool integrations.
# """

# import json
# import os
# from datetime import datetime
# from typing import Optional


# # ── Lead Capture Tool ─────────────────────────────────────────────────────────

# def mock_lead_capture(name: str, email: str, platform: str) -> dict:
#     """
#     Mock API function to capture a qualified lead.

#     In production, this would call a real CRM API (HubSpot, Salesforce, etc.)
#     For now, it prints confirmation and saves to a local leads.json file.

#     Args:
#         name     : Full name of the lead
#         email    : Email address of the lead
#         platform : Creator platform (YouTube, Instagram, TikTok, etc.)

#     Returns:
#         dict with status and lead_id
#     """
#     # ── Validate inputs ────────────────────────────────────────────────────
#     if not name or not email or not platform:
#         return {
#             "status": "error",
#             "message": "Missing required fields: name, email, or platform."
#         }

#     if "@" not in email or "." not in email.split("@")[-1]:
#         return {
#             "status": "error",
#             "message": f"Invalid email format: {email}"
#         }

#     # ── Create lead record ─────────────────────────────────────────────────
#     lead_id = f"LEAD-{datetime.now().strftime('%Y%m%d%H%M%S')}"
#     lead = {
#         "lead_id"  : lead_id,
#         "name"     : name.strip(),
#         "email"    : email.strip().lower(),
#         "platform" : platform.strip(),
#         "captured_at": datetime.now().isoformat(),
#         "product"  : "AutoStream",
#         "status"   : "new"
#     }

#     # ── Print confirmation (as required) ───────────────────────────────────
#     print("\n" + "="*55)
#     print("  ✅  LEAD CAPTURED SUCCESSFULLY")
#     print("="*55)
#     print(f"  Lead ID  : {lead_id}")
#     print(f"  Name     : {lead['name']}")
#     print(f"  Email    : {lead['email']}")
#     print(f"  Platform : {lead['platform']}")
#     print(f"  Time     : {lead['captured_at']}")
#     print("="*55 + "\n")

#     # ── Persist to leads.json ──────────────────────────────────────────────
#     leads_file = os.path.join(os.path.dirname(__file__), "leads.json")
#     existing_leads = []

#     if os.path.exists(leads_file):
#         with open(leads_file, "r") as f:
#             try:
#                 existing_leads = json.load(f)
#             except json.JSONDecodeError:
#                 existing_leads = []

#     existing_leads.append(lead)

#     with open(leads_file, "w") as f:
#         json.dump(existing_leads, f, indent=2)

#     return {
#         "status"  : "success",
#         "lead_id" : lead_id,
#         "message" : f"Lead captured successfully for {lead['name']}!"
#     }


# def validate_email(email: str) -> bool:
#     """Simple email format validator."""
#     return "@" in email and "." in email.split("@")[-1]


# def validate_platform(platform: str) -> bool:
#     """Check if platform is one of the known creator platforms."""
#     known_platforms = [
#         "youtube", "instagram", "tiktok", "twitter", "facebook",
#         "linkedin", "twitch", "snapchat", "x", "pinterest"
#     ]
#     return platform.lower().strip() in known_platforms or len(platform.strip()) > 2














"""
tools.py  —  Tool Execution Layer (Improved)
==============================================
Improvements:
  - validate_email() → Specific error message return karta hai (string, not bool)
  - validate_platform() → Unknown platform ke liye suggestion deta hai
  - mock_lead_capture() → user_id support added (SQLite mein save ke liye)
"""

import json
import os
from datetime import datetime
from typing import Optional
import re


# ── Email Validation (Improved) ───────────────────────────────────────────────
# def validate_email(email: str) -> Optional[str]:
#     """
#     Email validate karo.

#     Returns:
#         None        → Email valid hai  ✅
#         str (error) → Email invalid hai, error message return karo  ❌

#     Usage in agent:
#         err = validate_email(user_input)
#         if err:
#             reply = f"❌ {err}"  # Dobara same field puchho
#         else:
#             lead_email = user_input  # Aage badho
#     """
#     email = email.strip()

#     if not email:
#         return "Email address khali hai. Please enter your email."

#     if "@" not in email:
#         return f"'{email}' mein '@' nahi hai. Format hona chahiye: you@example.com"

#     parts = email.split("@")
#     if len(parts) != 2 or not parts[0]:
#         return f"'{email}' valid nahi hai. Please re-enter your email."

#     domain = parts[1]
#     if "." not in domain:
#         return f"Domain '{domain}' valid nahi lagta. Example: gmail.com, yahoo.com"

#     if domain.split(".")[-1] in ("", " "):
#         return "Email ka extension (like .com, .in) missing hai."

#     return None  # ← None = valid  ✅
def validate_email(email: str) -> Optional[str]:
    """
    Email validate karo using Standard Regex.
    Returns None if valid, else returns a helpful error message.
    """
    # 1. Sabse pehle extra spaces hatao (strip)
    email = email.strip()

    if not email:
        return "Email address khali hai. Please enter your email."

    # 2. Industry Standard Regex Pattern
    # Ye pattern check karta hai: [username] @ [domain] . [extension]
    email_regex = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'

    if not re.match(email_regex, email):
        # Agar regex fail hota hai, toh specific error dhoondo user ko batane ke liye
        if "@" not in email:
            return f"'{email}' mein '@' missing hai. Format: you@example.com"
        
        parts = email.split("@")
        if len(parts) > 2:
            return "Email mein ek se zyada '@' symbols hain. Please sahi email likhein."
        
        domain = parts[1] if len(parts) > 1 else ""
        if not domain or "." not in domain:
            return "Email domain (jaise gmail.com) sahi nahi hai."
            
        return "Email format invalid hai. Please correct email enter karein (e.g., name@email.com)."

    return None  # ← Valid hai toh None return hoga ✅


def is_valid_email(email: str) -> bool:
    """Simple bool wrapper — backward compatibility ke liye."""
    return validate_email(email) is None


# ── Platform Validation ────────────────────────────────────────────────────────
KNOWN_PLATFORMS = {
    "youtube", "instagram", "tiktok", "twitter", "facebook",
    "linkedin", "twitch", "snapchat", "x", "pinterest",
    "youtube shorts", "reels", "shorts",
}

def validate_platform(platform: str) -> bool:
    """Platform valid hai ya nahi check karo."""
    p = platform.lower().strip()
    # Known platform match
    if p in KNOWN_PLATFORMS:
        return True
    # Minimum length check (custom platforms bhi allow karo)
    if len(p) >= 3:
        return True
    return False


# ── Lead Capture Tool ─────────────────────────────────────────────────────────
def mock_lead_capture(
    name    : str,
    email   : str,
    platform: str,
    user_id : Optional[str] = None,  # ← NEW: SQLite mein link karne ke liye
) -> dict:
    """
    Lead capture karo aur leads.json mein save karo.
    Production mein yahan HubSpot/Salesforce API call hogi.

    Args:
        name     : User ka full name
        email    : Email address
        platform : Creator platform
        user_id  : (Optional) Logged-in user ka ID — SQLite FK ke liye

    Returns:
        dict: { status, lead_id, message }
    """
    # ── Validate inputs ────────────────────────────────────────────────────
    name     = (name or "").strip()
    email    = (email or "").strip().lower()
    platform = (platform or "").strip()

    if not name:
        return {"status": "error", "message": "Name missing hai."}

    email_error = validate_email(email)
    if email_error:
        return {"status": "error", "message": email_error, "field": "email"}

    if not validate_platform(platform):
        return {
            "status" : "error",
            "message": f"Platform '{platform}' valid nahi hai.",
            "field"  : "platform",
        }

    # ── Lead record banana ─────────────────────────────────────────────────
    lead_id = f"LEAD-{datetime.now().strftime('%Y%m%d%H%M%S')}"
    lead = {
        "lead_id"    : lead_id,
        "name"       : name.title(),
        "email"      : email,
        "platform"   : platform.title(),
        "captured_at": datetime.now().isoformat(),
        "product"    : "AutoStream",
        "status"     : "new",
        "user_id"    : user_id,  # ← NEW field
    }

    # ── Console print ──────────────────────────────────────────────────────
    print("\n" + "=" * 55)
    print("  ✅  LEAD CAPTURED")
    print("=" * 55)
    print(f"  Lead ID  : {lead_id}")
    print(f"  Name     : {lead['name']}")
    print(f"  Email    : {lead['email']}")
    print(f"  Platform : {lead['platform']}")
    print(f"  User ID  : {user_id or 'guest'}")
    print(f"  Time     : {lead['captured_at']}")
    print("=" * 55 + "\n")

    # ── leads.json mein save karo (backup) ────────────────────────────────
    leads_file = os.path.join(os.path.dirname(__file__), "leads.json")
    existing   = []
    if os.path.exists(leads_file):
        with open(leads_file, "r") as f:
            try:
                existing = json.load(f)
            except json.JSONDecodeError:
                existing = []

    existing.append(lead)
    with open(leads_file, "w") as f:
        json.dump(existing, f, indent=2)

    return {
        "status"  : "success",
        "lead_id" : lead_id,
        "message" : f"Lead captured for {lead['name']}!",
    }