"""
Global error handler middleware.
Catches all unhandled exceptions and outputs standard envelopes.

NOTE: Starlette's ``call_next()`` does **not** propagate exceptions raised
inside route handlers — they are converted to bare 500 responses inside the
ASGI internals.  To properly catch domain exceptions, use FastAPI exception
handlers (registered in ``core.exception_handlers``).

This middleware remains useful as a *last-resort* safety net for errors that
occur **before** a route is matched (e.g. middleware chain failures).
"""
import traceback
from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response
from app.core.responses import error_response
from app.core.logger import logger


class ErrorHandlerMiddleware(BaseHTTPMiddleware):
    """
    Catches errors in the middleware stack and returns standardized envelopes.
    Also logs when a downstream response returns a 500 status (useful for
    diagnosing errors that Starlette silently converted).
    """
    async def dispatch(self, request: Request, call_next) -> Response:
        try:
            response = await call_next(request)

            # Log when a 500 is detected so the real traceback is visible
            if response.status_code == 500:
                logger.error(
                    "HTTP 500 detected for %s %s – check logs above for the real traceback",
                    request.method,
                    request.url.path,
                )
            return response

        except Exception as exc:
            logger.error(
                "Unhandled system error in middleware chain: %s\n%s",
                exc,
                traceback.format_exc(),
            )
            return error_response(
                message="An unexpected system error occurred.",
                error_details=str(exc),
                status_code=500,
            )
