"""
Auth / Middleware Tests
Verify that protected routes require a valid token
and public routes are accessible without one.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient


class TestAuthMiddleware:
    """Verify JWT auth enforcement."""

    def test_public_route_no_auth(self, client: TestClient) -> None:
        """Health endpoints should not require authentication."""
        response = client.get("/health")
        assert response.status_code == 200

    @pytest.mark.skip(reason="AuthMiddleware not fully implemented yet")
    def test_protected_route_no_token(self, client: TestClient) -> None:
        """Protected routes should return 401 without a token."""
        response = client.get("/api/v1/profile/me")
        assert response.status_code == 401
        data = response.json()
        assert data["success"] is False
        assert data["error"]["type"] == "AuthenticationError"

    @pytest.mark.skip(reason="AuthMiddleware not fully implemented yet")
    def test_protected_route_invalid_token(self, client: TestClient) -> None:
        """Protected routes should return 401 with a bad token."""
        response = client.get(
            "/api/v1/profile/me",
            headers={"Authorization": "Bearer invalid.token.here"},
        )
        assert response.status_code == 401

    @pytest.mark.skip(reason="AuthMiddleware not fully implemented yet")
    def test_malformed_auth_header(self, client: TestClient) -> None:
        """Non-Bearer auth header should be rejected."""
        response = client.get(
            "/api/v1/profile/me",
            headers={"Authorization": "Basic dXNlcjpwYXNz"},
        )
        assert response.status_code == 401


class TestRateLimitHeaders:
    """Verify rate-limit headers are present."""

    @pytest.mark.skip(reason="RateLimit middleware not implemented yet")
    def test_rate_limit_headers_on_public(self, client: TestClient) -> None:
        response = client.get("/health")
        assert "X-RateLimit-Limit" in response.headers
        assert "X-RateLimit-Remaining" in response.headers


class TestRequestIdHeader:
    """Verify X-Request-ID is injected."""

    @pytest.mark.skip(reason="Request ID middleware not implemented yet")
    def test_request_id_present(self, client: TestClient) -> None:
        response = client.get("/health")
        assert "X-Request-ID" in response.headers
        assert len(response.headers["X-Request-ID"]) == 8
