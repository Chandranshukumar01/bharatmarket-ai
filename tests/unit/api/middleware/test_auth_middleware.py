"""Unit tests for ClerkAuthMiddleware in isolation.

Uses: @deep-thinker, @security-audit
These tests verify middleware logic with a dummy FastAPI app.
"""

import pytest
import os
from httpx import AsyncClient, ASGITransport
from fastapi import FastAPI, Request
from unittest.mock import patch

# CRITICAL: Must set BEFORE any backend imports
os.environ["TEST_MODE"] = "false"
os.environ["APP_ENV"] = "testing"

from apps.backend.api.clerk_auth import ClerkAuthMiddleware
from apps.backend.core.config.settings import get_settings


def setup_module():
    """Ensure TEST_MODE is disabled before any tests run."""
    os.environ["TEST_MODE"] = "false"
    os.environ["APP_ENV"] = "testing"
    # Clear settings cache so middleware gets fresh settings
    get_settings.cache_clear()


def teardown_module():
    """Restore normal test environment after module."""
    os.environ["TEST_MODE"] = "true"
    os.environ["APP_ENV"] = "development"
    get_settings.cache_clear()


@pytest.fixture
def auth_client():
    """Setup a dummy app for middleware testing INSIDE fixture."""

    # CRITICAL: Explicitly DISABLE test mode for these tests to ensure Auth is enforced
    old_mode = os.environ.get("TEST_MODE")
    old_env = os.environ.get("APP_ENV")
    old_mock_auth = os.environ.get("MOCK_AUTH")

    os.environ["TEST_MODE"] = "false"
    os.environ["APP_ENV"] = "testing"
    os.environ["MOCK_AUTH"] = "false"

    # CRITICAL: Clear settings cache so middleware gets fresh settings
    get_settings.cache_clear()

    auth_app = FastAPI()

    @auth_app.get("/api/protected")
    async def protected_route(request: Request):
        return {
            "message": "Access Granted",
            "user_id": getattr(request.state, "user_id", None),
        }

    @auth_app.get("/health")
    async def public_route():
        return {"status": "ok"}

    # Wrap with middleware
    auth_app.add_middleware(ClerkAuthMiddleware, public_paths=["/health"])

    from tests.conftest import TEST_AUTH_TOKEN

    yield AsyncClient(
        transport=ASGITransport(app=auth_app),
        base_url="http://test",
        headers={"x-test-token": TEST_AUTH_TOKEN},
    )

    # Restore env
    if old_mode is not None:
        os.environ["TEST_MODE"] = old_mode
    else:
        os.environ["TEST_MODE"] = "true"

    if old_env is not None:
        os.environ["APP_ENV"] = old_env
    else:
        os.environ["APP_ENV"] = "development"


@pytest.mark.asyncio
async def test_auth_missing_header(auth_client):
    """Missing Authorization header returns 401."""
    async with auth_client as client:
        response = await client.get("/api/protected")
        if response.status_code != 401:
            print(
                f"\n[DEBUG] Expected 401, got {response.status_code}. Response: {response.text}"
            )
        assert response.status_code == 401
        assert response.json() == {"error": "Missing or invalid Authorization header"}


@pytest.mark.asyncio
async def test_auth_invalid_token_format(auth_client):
    """Invalid auth scheme (Basic instead of Bearer) returns 401."""
    async with auth_client as client:
        response = await client.get(
            "/api/protected", headers={"Authorization": "Basic 123"}
        )
        assert response.status_code == 401


@pytest.mark.asyncio
async def test_auth_token_decode_failure(auth_client):
    """JWT decode failure returns 401."""
    async with auth_client as client:
        # Mock JWT decode to fail
        with patch("jwt.get_unverified_header") as mock_header:
            mock_header.side_effect = Exception("Invalid token")

            response = await client.get(
                "/api/protected", headers={"Authorization": "Bearer badlist"}
            )
            assert response.status_code == 401
            assert response.json() == {"error": "Invalid token"}


@pytest.mark.asyncio
async def test_auth_bypass_test_mode(auth_client):
    """TEST_MODE bypass works when properly configured."""
    async with auth_client as client:
        # Test TEST_MODE - requires both TEST_MODE=true AND valid x-test-token
        os.environ["TEST_MODE"] = "true"
        os.environ["MOCK_AUTH"] = "false"
        # Clear settings cache so middleware gets fresh settings
        get_settings.cache_clear()

        # Get the test token from conftest.py fixture
        from tests.conftest import TEST_AUTH_TOKEN

        try:
            response = await client.get(
                "/api/protected", headers={"x-test-token": TEST_AUTH_TOKEN}
            )
            assert response.status_code == 200
            assert response.json()["message"] == "Access Granted"
        finally:
            del os.environ["TEST_MODE"]
