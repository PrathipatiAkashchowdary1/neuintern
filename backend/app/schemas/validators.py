import re

# Standard Indian mobile number: 10 digits, first digit 6-9 (TRAI numbering
# plan). Accepts an optional +91 / 91 / 0 prefix and common separators
# (spaces, dashes, parentheses) which are stripped before validation.
_INDIAN_MOBILE_RE = re.compile(r"^[6-9]\d{9}$")


def normalize_and_validate_indian_phone(value: str) -> str:
    """Strips separators/country-code prefixes and validates the remaining
    10 digits look like a real Indian mobile number. Returns the cleaned
    10-digit string (no prefix), or raises ValueError with a clear message."""
    if not value:
        raise ValueError("Phone number is required")

    cleaned = re.sub(r"[\s\-()]", "", value)

    if cleaned.startswith("+91"):
        cleaned = cleaned[3:]
    elif cleaned.startswith("91") and len(cleaned) == 12:
        cleaned = cleaned[2:]
    elif cleaned.startswith("0") and len(cleaned) == 11:
        cleaned = cleaned[1:]

    if not _INDIAN_MOBILE_RE.match(cleaned):
        raise ValueError("Enter a valid 10-digit Indian mobile number")

    return cleaned


# The 28 states and 8 union territories of India. The frontend's list in
# frontend/src/data/indianStates.js must match (a test compares them).
INDIAN_STATES = [
    "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh", "Goa", "Gujarat",
    "Haryana", "Himachal Pradesh", "Jharkhand", "Karnataka", "Kerala", "Madhya Pradesh",
    "Maharashtra", "Manipur", "Meghalaya", "Mizoram", "Nagaland", "Odisha", "Punjab", "Rajasthan",
    "Sikkim", "Tamil Nadu", "Telangana", "Tripura", "Uttar Pradesh", "Uttarakhand", "West Bengal",
    "Andaman and Nicobar Islands", "Chandigarh", "Dadra and Nagar Haveli and Daman and Diu",
    "Delhi", "Jammu and Kashmir", "Ladakh", "Lakshadweep", "Puducherry",
]
_STATES_BY_LOWER = {name.lower(): name for name in INDIAN_STATES}


def validate_state(value: str) -> str:
    """Returns the state's canonical spelling, or raises if it is not a real state / UT."""
    canonical = _STATES_BY_LOWER.get(re.sub(r"\s+", " ", (value or "").strip()).lower())
    if canonical is None:
        raise ValueError("Select your state or union territory")
    return canonical


def validate_college_name(value: str) -> str:
    """Tidies whitespace and checks the length; the name itself is free text."""
    cleaned = re.sub(r"\s+", " ", (value or "").strip())
    if any(ord(ch) < 32 for ch in cleaned):
        raise ValueError("College name contains invalid characters")
    if len(cleaned) < 2:
        raise ValueError("Enter your college name")
    if len(cleaned) > 150:
        raise ValueError("College name must be 150 characters or fewer")
    return cleaned
