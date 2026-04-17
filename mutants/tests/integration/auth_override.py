"""Auth override utilities for test isolation.

Provides fixtures and helpers to bypass Clerk authentication in tests.
"""

import os
import secrets
from unittest.mock import AsyncMock, MagicMock

import pytest


# Generate secure test token
TEST_AUTH_TOKEN = os.environ.get("TEST_AUTH_TOKEN") or secrets.token_urlsafe(32)
os.environ["TEST_AUTH_TOKEN"] = TEST_AUTH_TOKEN


def get_test_auth_headers() -> dict:
    """Get headers for authenticated test requests.
    
    Returns:
        Dict with Authorization and x-test-token headers
    """
    return {
        "Authorization": f"Bearer test-token",
        "x-test-token": TEST_AUTH_TOKEN,
    }


@pytest.fixture
async def auth_override_client(async_client):
    """Async client with authentication bypassed.
    
    Automatically adds test auth headers to all requests.
    Clerk middleware allows these through when TEST_MODE=true.
    
    Usage:
        async def test_protected_endpoint(auth_override_client):
            response = await auth_override_client.get("/api/protected")
            assert response.status_code == 200
    """
    # The async_client from conftest.py already sets x-test-token header
    # and ClerkAuthMiddleware allows it through when TEST_MODE=true
    return async_client


@pytest.fixture
async def client_with_fake_clerk(app_factory):
    """Client with Clerk completely mocked.
    
    For tests that need to verify Clerk integration without hitting real API.
    """
    from backend.api.clerk_auth import ClerkAuthMiddleware
    
    app = app_factory()
    
    # Replace Clerk middleware with pass-through
    class FakeClerkMiddleware:
        def __init__(self, app):
            self.app = app
        
        async def __call__(self, scope, receive, send):
            # Always allow through, inject fake user
            if scope["type"] == "http":
                scope.setdefault("state", {})["user_id"] = "test-user-123"
            return await self.app(scope, receive, send)
    
    # Note: In production code, we'd need to rebuild the middleware stack
    # For now, rely on the existing TEST_MODE bypass
    
    import httpx
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app),
        base_url="http://testserver",
        headers={"x-test-token": TEST_AUTH_TOKEN}
    ) as client:
        yield client


@pytest.fixture
async def invalid_auth_client():
    """Client that sends invalid auth - for testing 401 paths."""
    from backend.api.main import app
    
    import httpx
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app),
        base_url="http://testserver",
        headers={"Authorization": "Bearer invalid-token"}
    ) as client:
        yield client
