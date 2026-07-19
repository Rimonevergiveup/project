"""
Authentication Middleware
Validates JWT tokens on protected routes and injects the authenticated
user into the request state.
"""

from __future__ import annotations

import time
from typing import Callable, Sequence

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from app.core.logger import get_logger
from app.core.security import decode_supabase_jwt
from app.schemas.auth import AuthenticatedUser

logger = get_logger(__name__)

# Paths that are accessible without authentication
PUBLIC_PATHS: Sequence[str] = (
    "/",
    "/health",
    "/docs",
    "/redoc",
    "/openapi.json",
    "/favicon.ico",
)

# Path prefixes that are always public
PUBLIC_PREFIXES: Sequence[str] = (
    "/docs",
    "/redoc",
    "/openapi",
)


class AuthMiddleware(BaseHTTPMiddleware):
    """
    Middleware that intercepts every request, checks for a valid
    ``Authorization: Bearer <token>`` header, and sets
    ``request.state.user_id`` on success.

    Requests to public paths are allowed through without a token.
    """

    async def dispatch(
        self, request: Request, call_next: Callable
    ) -> Response:
        path = request.url.path

        # Allow public endpoints through
        if self._is_public(path):
            return await call_next(request)

        # Allow OPTIONS (CORS preflight) through
        if request.method == "OPTIONS":
            return await call_next(request)

        # Extract token
        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return self._unauthorized("Missing or malformed Authorization header")

        token = auth_header.removeprefix("Bearer ").strip()
        if not token:
            return self._unauthorized("Empty bearer token")

        # Verify token
        try:
            payload = decode_supabase_jwt(token)
            
            # Retrieve sub and optionally email from payload
            user_id = payload.get("sub")
            if not user_id:
                return self._unauthorized("JWT missing 'sub' claim")

            email = payload.get("email")
            role = payload.get("role", "authenticated")
            
            # Attach to request state
            request.state.user = AuthenticatedUser(
                user_id=user_id,
                email=email,
                role=role,
                is_authenticated=True,
                access_token=token
            )
            
        except Exception as exc:
            logger.warning("JWT verification failed: %s", exc)
            return self._unauthorized("Invalid or expired token")

        return await call_next(request)

    # ------------------------------------------------------------------

    @staticmethod
    def _is_public(path: str) -> bool:
        if path in PUBLIC_PATHS:
            return True
        for prefix in PUBLIC_PREFIXES:
            if path.startswith(prefix):
                return True
        return False

    @staticmethod
    def _unauthorized(detail: str) -> JSONResponse:
        return JSONResponse(
            status_code=401,
            content={
                "success": False,
                "error": {
                    "type": "AuthenticationError",
                    "message": detail,
                    "detail": {},
                },
            },
        )
