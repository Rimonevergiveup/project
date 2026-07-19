"""
Authentication endpoints router module.
Handles login, signup, JWT validation, and token refresh using Supabase Auth.
"""
from fastapi import APIRouter, Depends, status
from app.schemas.auth import UserLogin, UserRegister, TokenResponse
from app.config import Settings, get_settings

router = APIRouter()

@router.post("/signup", status_code=status.HTTP_201_CREATED)
async def signup(user_data: UserRegister, settings: Settings = Depends(get_settings)):
    """
    Registers a new user profile and credentials with Supabase Auth.
    """
    # TODO: Implement Supabase signup integration
    return {"message": "User registered successfully", "id": "placeholder-id"}


@router.post("/login", response_model=TokenResponse)
async def login(credentials: UserLogin, settings: Settings = Depends(get_settings)):
    """
    Authenticates a user and returns JWT token credentials.
    """
    # TODO: Implement Supabase auth token signin
    return {
        "access_token": "placeholder-access-token",
        "refresh_token": "placeholder-refresh-token",
        "token_type": "bearer"
    }


@router.post("/logout")
async def logout():
    """
    Invalidates user session and logs out user.
    """
    # TODO: Implement session logout/revocation
    return {"message": "Logged out successfully"}
