"""
Aggregated router for api endpoints.
"""
from fastapi import APIRouter
from app.api import auth, lost, found, document, match, notification, health, document_post
from app.routers import chat

api_router = APIRouter()

# Register nested routers
api_router.include_router(health.router, prefix="/health", tags=["Health"])
api_router.include_router(auth.router, prefix="/auth", tags=["Authentication"])
api_router.include_router(lost.router, prefix="/lost", tags=["Lost Reports"])
api_router.include_router(found.router, prefix="/found", tags=["Found Reports"])
api_router.include_router(document_post.router, prefix="/documents", tags=["Document Posts"])
api_router.include_router(document.router, prefix="/document", tags=["Document Parsing"])
api_router.include_router(match.router, prefix="/match", tags=["Matching Engine"])
api_router.include_router(notification.router, prefix="/notification", tags=["Notifications"])
api_router.include_router(chat.router)
