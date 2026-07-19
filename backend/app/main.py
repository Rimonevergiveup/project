"""
FastAPI application main entrypoint.
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import get_settings

settings = get_settings()

from contextlib import asynccontextmanager
from app.core.database import init_db, close_db
import asyncio

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize the database
    await init_db()
    
    # Pre-load AI model weights in the background so the first request isn't delayed
    from app.ai.model_loader import model_loader
    # Using to_thread so we don't block the async event loop during startup
    await asyncio.to_thread(model_loader.load_all_models)

    # Warm the sentence-transformer model used by the matching engine. Without
    # this, the ~471MB model downloads *inside* the first match's background
    # task and gets cancelled by MATCHING_TASK_TIMEOUT, so the very first match
    # is silently dropped. Downloading once here (cached afterwards) decouples
    # it from the per-match timeout. Non-fatal: if it fails, matching falls back
    # to face + location + age + gender scoring.
    try:
        from app.ai.matching_engine import _get_sentence_model
        await asyncio.to_thread(_get_sentence_model)
    except Exception as exc:  # noqa: BLE001 - startup must not fail on model warm
        print(f"[WARNING] Sentence-transformer preload failed (matching still works without it): {exc}")
    
    # Register event listeners
    from app.core.events import event_bus
    from app.api.notification import get_notification_service
    # Provide a dummy client or just initialize the service here since get_supabase depends on a request context.
    # Better yet, since we use get_supabase as a dependency, we can just instantiate it manually here.
    from app.services.supabase_service import SupabaseService
    from app.repositories.notification_repository import NotificationRepository
    from app.services.notification_service import NotificationService
    
    supabase_service = SupabaseService()
    notification_repo = NotificationRepository(supabase_service)
    notification_service = NotificationService(notification_repo)
    
    event_bus.on("match_created", notification_service.handle_match_created)
    event_bus.on("match_status_updated", notification_service.handle_match_status_updated)
    
    yield
    await close_db()

app = FastAPI(
    title=settings.APP_NAME,
    description="Backend API for Final Year Project (Finder)",
    version="0.1.0",
    lifespan=lifespan
)

# Custom Middlewares
from app.middleware.logging import RequestLoggingMiddleware
from app.middleware.error_handler import ErrorHandlerMiddleware
from app.middlewares.auth import AuthMiddleware

app.add_middleware(AuthMiddleware)
app.add_middleware(RequestLoggingMiddleware)
app.add_middleware(ErrorHandlerMiddleware)

# CORS Middleware configurations
# Never combine `allow_origin_regex=".*"` with `allow_credentials=True`.
# We accept an explicit allow-list via CORS_ALLOW_ORIGINS and additionally
# permit any localhost origin via CORS_ALLOW_ORIGIN_REGEX so the Flutter Web
# dev server (random port) keeps working.
# Added LAST so it's the OUTERMOST middleware (executes first).
_cors_origins = [
    origin.strip()
    for origin in (settings.CORS_ALLOW_ORIGINS or "").split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_origin_regex=settings.CORS_ALLOW_ORIGIN_REGEX or None,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register API Router
from app.api.api import api_router
app.include_router(api_router, prefix="/api/v1")

# Register global exception handlers for domain errors
from app.core.exception_handlers import register_exception_handlers
register_exception_handlers(app)

# Register the OCR route at /api/ocr/extract to match what Flutter calls.
# The document API also exposes it at /api/v1/document/extract, but the
# Flutter app uses /api/ocr/extract.
from app.api.document import router as document_router
app.include_router(document_router, prefix="/api/ocr", tags=["OCR"])

@app.get("/health", tags=["Health"])
async def health_check():
    """
    Health check endpoint to verify backend operational status.
    """
    return {"status": "ok", "environment": settings.APP_ENV}
