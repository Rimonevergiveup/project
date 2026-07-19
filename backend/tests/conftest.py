"""
Shared test fixtures and configuration.
"""

from __future__ import annotations

import os
from typing import Generator

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="session", autouse=True)
def _set_test_env() -> None:
    """Force test environment variables before the app loads settings."""
    os.environ.setdefault("ENVIRONMENT", "testing")
    os.environ.setdefault("SUPABASE_URL", "https://test.supabase.co")
    os.environ.setdefault("SUPABASE_ANON_KEY", "test-anon-key")
    os.environ.setdefault("SUPABASE_SERVICE_KEY", "test-service-key")
    os.environ.setdefault("JWT_SECRET", "test-jwt-secret-for-ci")
    os.environ.setdefault("LOG_LEVEL", "WARNING")


@pytest.fixture()
def client() -> Generator[TestClient, None, None]:
    """
    Provide a ``TestClient`` wired to the application.
    Each test gets a fresh client (but shares the session-scoped env).
    """
    from app.main import app

    with TestClient(app, raise_server_exceptions=False) as c:
        yield c
