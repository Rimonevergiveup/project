"""
Authentication and JWT authorization validation middleware.
"""
from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response

class AuthMiddleware(BaseHTTPMiddleware):
    """
    Middleware that intercepts incoming requests to validate Bearer tokens.
    """
    async def dispatch(self, request: Request, call_next) -> Response:
        # TODO: Parse header and validate with supabase_service or security_manager
        response = await call_next(request)
        return response
