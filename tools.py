import json
import os
from datetime import datetime
from typing import Optional
import re

def validate_email(email: str) -> Optional[str]:
    """
    Email validate karo using Standard Regex.
    Returns None if valid, else returns a helpful error message.
    """
    email = email.strip()

    if not email:
        return "Email address khali hai. Please enter your email."

    email_regex = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'

    if not re.match(email_regex, email):
        if "@" not in email:
            return f"'{email}' mein '@' missing hai. Format: you@example.com"
        
        parts = email.split("@")
        if len(parts) > 2:
            return "Email mein ek se zyada '@' symbols hain. Please sahi email likhein."
        
        domain = parts[1] if len(parts) > 1 else ""
        if not domain or "." not in domain:
            return "Email domain (jaise gmail.com) sahi nahi hai."
            
        return "Email format invalid hai. Please correct email enter karein (e.g., name@email.com)."

    return None  

def is_valid_email(email: str) -> bool:
    """Simple bool wrapper — backward compatibility ke liye."""
    return validate_email(email) is None


# Platform Validation
KNOWN_PLATFORMS = {
    "youtube", "instagram", "tiktok", "twitter", "facebook",
    "linkedin", "twitch", "snapchat", "x", "pinterest",
    "youtube shorts", "reels", "shorts",
}

def validate_platform(platform: str) -> bool:
    """Platform valid hai ya nahi check karo."""
    p = platform.lower().strip()
    if p in KNOWN_PLATFORMS:
        return True
    if len(p) >= 3:
        return True
    return False


# Lead Capture Tool 
def mock_lead_capture(
    name    : str,
    email   : str,
    platform: str,
    user_id : Optional[str] = None,  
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
    # Validate inputs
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
