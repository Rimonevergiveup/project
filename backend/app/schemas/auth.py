"""
Authentication Pydantic schemas.
"""
from typing import Optional
from pydantic import BaseModel, EmailStr, Field

class AuthenticatedUser(BaseModel):
    """
    Schema for the currently authenticated user extracted from the JWT.
    """
    user_id: str
    email: Optional[str] = None
    role: str = "authenticated"
    is_authenticated: bool = True
    access_token: str

class UserRegister(BaseModel):
    """
    Schema for register request validation.
    """
    email: EmailStr
    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=8)


class UserLogin(BaseModel):
    """
    Schema for login request validation.
    """
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    """
    Schema for token payload response.
    """
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
