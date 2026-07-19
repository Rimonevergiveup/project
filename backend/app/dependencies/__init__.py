"""FastAPI dependency injection callables."""
from typing import Generator
from fastapi import Depends
from app.config import Settings, get_settings

async def get_db() -> Generator:
    yield None

from app.dependencies.deps import get_current_user
