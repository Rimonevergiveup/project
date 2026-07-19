"""
API Router Registry
Aggregates all route modules and provides a single ``api_router``
to include in the FastAPI application.
"""

from __future__ import annotations

from fastapi import APIRouter

from app.routers import documents, health, matches, notifications, posts, chat

api_router = APIRouter()

# Health (no prefix)
api_router.include_router(health.router)

# Domain routers (under /api/v1)
v1 = APIRouter(prefix="/api/v1")
v1.include_router(posts.router)
v1.include_router(documents.router)
v1.include_router(matches.router)
v1.include_router(notifications.router)
v1.include_router(chat.router)

api_router.include_router(v1)
