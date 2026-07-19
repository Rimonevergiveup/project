"""
Health Router
Provides liveness / readiness probes and system status.
"""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends

from app.core.database import is_db_connected
from app.core.responses import HealthResponse
from app.core.settings import Settings, get_settings

router = APIRouter(tags=["Health"])


@router.get(
    "/",
    response_model=HealthResponse,
    summary="Root health check",
)
async def root_health(
    settings: Settings = Depends(get_settings),
) -> HealthResponse:
    """
    Root endpoint – used as a liveness probe.
    Returns service name, version, environment, and Supabase connectivity.
    """
    return HealthResponse(
        status="healthy" if is_db_connected() else "degraded",
        service=settings.APP_NAME,
        version=settings.APP_VERSION,
        environment=settings.ENVIRONMENT,
        supabase_connected=is_db_connected(),
        timestamp=datetime.now(timezone.utc),
    )


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Detailed health check",
)
async def health_check(
    settings: Settings = Depends(get_settings),
) -> HealthResponse:
    """
    Detailed health endpoint – suitable for load-balancer readiness probes.
    """
    return HealthResponse(
        status="healthy" if is_db_connected() else "degraded",
        service=settings.APP_NAME,
        version=settings.APP_VERSION,
        environment=settings.ENVIRONMENT,
        supabase_connected=is_db_connected(),
        timestamp=datetime.now(timezone.utc),
    )
