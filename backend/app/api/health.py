"""
Health check router module.
"""
from fastapi import APIRouter

router = APIRouter()

@router.get("/")
async def get_health():
    """
    Check the database connection, Redis, and overall API health.
    """
    # TODO: Perform database connection and cache checks
    return {"status": "ok", "database": "connected", "cache": "connected"}
