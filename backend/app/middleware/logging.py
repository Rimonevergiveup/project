"""
Request logging middleware.
"""
import time
from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response
from app.core.logger import logger

class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """
    Middleware recording details, execution speeds, and responses of API transactions.
    """
    async def dispatch(self, request: Request, call_next) -> Response:
        start_time = time.time()
        logger.info(f"Incoming: {request.method} {request.url.path}")

        response = await call_next(request)

        duration = time.time() - start_time
        logger.info(f"Completed: {request.method} {request.url.path} - Status: {response.status_code} - Took: {duration:.4f}s")
        return response
