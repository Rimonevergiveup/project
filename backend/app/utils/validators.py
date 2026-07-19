"""
Input validation helper functions.
"""
import re

def validate_phone_number(phone: str) -> bool:
    """
    Validates general phone format regex limits.
    """
    pattern = r"^\+?[1-9]\d{1,14}$"
    return bool(re.match(pattern, phone))


def validate_file_extension(filename: str, allowed_extensions: set) -> bool:
    """
    Checks if a file extension is in the allowed whitelist set.
    """
    ext = filename.split(".")[-1].lower() if "." in filename else ""
    return ext in allowed_extensions

