"""
Rate Limiting Middleware
Simple in-memory sliding-window rate limiter per client IP.
"""

from __future__ import annotations

import time
from collections import defaultdict
from typing import Callable, Dict, List

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from app.core.logger import get_logger
from app.core.settings import get_settings

logger = get_logger(__name__)


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    Per-IP rate limiter using an in-memory sliding window.

    For production with multiple workers/instances, replace with
    Redis-backed rate limiting (e.g. ``slowapi``).
    """

    def __init__(self, app, max_requests: int | None = None, window_seconds: int = 60):
        super().__init__(app)
        settings = get_settings()
        self.max_requests = max_requests or settings.RATE_LIMIT_PER_MINUTE
        self.window = window_seconds
        self._hits: Dict[str, List[float]] = defaultdict(list)

    async def dispatch(
        self, request: Request, call_next: Callable
    ) -> Response:
        client_ip = request.client.host if request.client else "unknown"
        now = time.time()

        # Prune old entries
        self._hits[client_ip] = [
            t for t in self._hits[client_ip] if t > now - self.window
        ]

        if len(self._hits[client_ip]) >= self.max_requests:
            logger.warning("Rate limit exceeded for %s", client_ip)
            return JSONResponse(
                status_code=429,
                content={
                    "success": False,
                    "error": {
                        "type": "RateLimitError",
                        "message": "Rate limit exceeded – please try again later",
                        "detail": {
                            "limit": self.max_requests,
                            "window_seconds": self.window,
                        },
                    },
                },
                headers={"Retry-After": str(self.window)},
            )

        self._hits[client_ip].append(now)
        response = await call_next(request)

        # Add rate-limit headers
        remaining = self.max_requests - len(self._hits[client_ip])
        response.headers["X-RateLimit-Limit"] = str(self.max_requests)
        response.headers["X-RateLimit-Remaining"] = str(max(0, remaining))
        response.headers["X-RateLimit-Reset"] = str(int(now + self.window))

        return response
