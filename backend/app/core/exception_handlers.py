"""
Global Exception Handlers
Registers FastAPI exception handlers that translate domain exceptions
and unhandled errors into a uniform JSON error envelope.
"""

from __future__ import annotations

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.core.exceptions import (
    DatabaseConnectionException,
    DuplicateMatchException,
    FinderException,
    InvalidParameterException,
    InvalidUUIDException,
    RecordNotFoundException,
)
from app.core.logger import get_logger

logger = get_logger(__name__)


def _status_for(exc: FinderException) -> int:
    """
    Map domain exceptions to appropriate HTTP status codes.
    Previously every FinderException surfaced as 500, so user errors
    (not found / bad input / duplicates) looked like server failures.
    """
    explicit = getattr(exc, "status_code", None)
    if isinstance(explicit, int):
        return explicit
    if isinstance(exc, RecordNotFoundException):
        return status.HTTP_404_NOT_FOUND
    if isinstance(exc, (InvalidUUIDException, InvalidParameterException)):
        return status.HTTP_400_BAD_REQUEST
    if isinstance(exc, DuplicateMatchException):
        return status.HTTP_409_CONFLICT
    if isinstance(exc, DatabaseConnectionException):
        return status.HTTP_503_SERVICE_UNAVAILABLE
    # Service-layer exception classes (defined in app.services.*) are matched
    # by name to avoid importing service modules into the core layer.
    name = type(exc).__name__
    if name in {"ValidationError", "NotificationValidationError"}:
        return status.HTTP_400_BAD_REQUEST
    if name in {"NotificationNotFoundException"}:
        return status.HTTP_404_NOT_FOUND
    return status.HTTP_500_INTERNAL_SERVER_ERROR


def register_exception_handlers(app: FastAPI) -> None:
    """Attach all exception handlers to the ``app`` instance."""

    # ── Domain exceptions ─────────────────────────────────────────────────
    @app.exception_handler(FinderException)
    async def _finder_exception_handler(
        request: Request, exc: FinderException
    ) -> JSONResponse:
        # FinderException is a plain Exception subclass; extract what we can.
        status_code = _status_for(exc)
        message = getattr(exc, "message", str(exc))
        detail = getattr(exc, "detail", {})

        logger.warning(
            "Domain error [%s] %s – %s",
            status_code,
            type(exc).__name__,
            message,
        )
        return JSONResponse(
            status_code=status_code,
            content={
                "success": False,
                "error": {
                    "type": type(exc).__name__,
                    "message": message,
                    "detail": detail,
                },
            },
        )

    # ── Pydantic / FastAPI request validation ─────────────────────────────
    @app.exception_handler(RequestValidationError)
    async def _validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        errors = []
        for err in exc.errors():
            field = " → ".join(str(loc) for loc in err.get("loc", []))
            errors.append({
                "field": field,
                "message": err.get("msg", ""),
                "type": err.get("type", ""),
            })

        logger.warning("Request validation failed: %s", errors)
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={
                "success": False,
                "error": {
                    "type": "ValidationError",
                    "message": "Request validation failed",
                    "detail": {"errors": errors},
                },
            },
        )

    # ── Catch-all for truly unexpected errors ─────────────────────────────
    @app.exception_handler(Exception)
    async def _unhandled_exception_handler(
        request: Request, exc: Exception
    ) -> JSONResponse:
        logger.exception("Unhandled exception: %s", exc)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "success": False,
                "error": {
                    "type": "InternalServerError",
                    "message": "An unexpected internal error occurred",
                    "detail": {},
                },
            },
        )
