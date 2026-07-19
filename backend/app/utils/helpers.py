"""
General helper functions.
"""
import uuid

def generate_unique_id() -> str:
    """
    Generates a unique string identity UUID.
    """
    return str(uuid.uuid4())
