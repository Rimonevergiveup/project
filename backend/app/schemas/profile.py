"""
Profile validation schemas.
"""
from pydantic import BaseModel, EmailStr
from typing import Optional

class ProfileUpdate(BaseModel):
    """
    Schema for updating user profile.
    """
    username: Optional[str] = None
    avatar_url: Optional[str] = None


class ProfileResponse(BaseModel):
    """
    Schema representing user profile details.
    """
    id: str
    username: str
    email: EmailStr
    avatar_url: Optional[str] = None
