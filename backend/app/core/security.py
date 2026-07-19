"""
Security module containing cryptography, hashing, and token helpers.

JWT verification is delegated to the Supabase GoTrue API rather than
performed locally.  This is algorithm-agnostic — it works regardless
of whether Supabase signs tokens with HS256 or ES256.
"""
from __future__ import annotations

from typing import Any, Dict

import httpx

from app.core.logger import get_logger

logger = get_logger(__name__)


def decode_supabase_jwt(token: str) -> Dict[str, Any]:
    """
    Verify a Supabase JWT by calling the GoTrue ``/auth/v1/user`` endpoint
    using the official Supabase Python SDK.
    """
    from app.core.database import get_db

    try:
        supabase = get_db()
        response = supabase.auth.get_user(token)

        user_obj = response.user
        if user_obj is None:
            raise ValueError("Supabase returned no user for the supplied token")

        if hasattr(user_obj, "model_dump"):
            user_data = user_obj.model_dump()
        elif hasattr(user_obj, "dict"):
            user_data = user_obj.dict()
        else:
            user_data = user_obj.__dict__

        return {
            "sub": user_data.get("id", ""),
            "email": user_data.get("email", ""),
            "role": user_data.get("role", "authenticated"),
            "aud": user_data.get("aud", "authenticated"),
            "_user": user_data,
        }
    except Exception as exc:
        # Never fall back to signature-less decode: doing so would let anyone
        # present a self-signed JWT whenever the Supabase Auth API fails.
        logger.warning("Supabase token verification failed: %s", exc)
        raise ValueError(f"Invalid or expired token: {exc}")


class SecurityManager:
    """
    Manager helper class for encryption, hashing, and JWT generation or decoding.
    """

    def __init__(self, secret_key: str = "placeholder_secret") -> None:
        self.secret_key = secret_key

    def verify_token(self, token: str) -> Dict[str, Any]:
        """
        Decodes and verifies a JWT token via the Supabase GoTrue API.
        """
        try:
            return decode_supabase_jwt(token)
        except Exception:
            return {}

    def hash_password(self, password: str) -> str:
        """
        Encrypts/hashes password string.
        """
        # TODO: Implement secure password hashing
        return f"hashed_{password}"
