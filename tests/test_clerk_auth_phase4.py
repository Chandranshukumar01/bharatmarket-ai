"""Comprehensive tests for clerk_auth.py - Phase 4 coverage target.

This test file covers all public functions and classes in backend/api/clerk_auth.py
to achieve >80% coverage for this zero-coverage module.

Test strategy:
- ASGI middleware tests using mock scope/receive/send
- JWT token validation with mocked JWKS
- Public path bypass testing
- Test token authentication flow
- API key fallback testing
"""

from __future__ import annotations

import asyncio
import base64
import json
import os
import sys
import time
from unittest.mock import AsyncMock, MagicMock, Mock, patch, ANY

import pytest
import pytest_asyncio

# Ensure backend is in path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from backend.api.clerk_auth import (
    ClerkAuthMiddleware,
    _PUBLIC_PATHS_SET,
)


# ============================================================================
# Public Paths Tests
# ============================================================================

class TestPublicPaths:
    """Tests for public path configuration."""

    def test_public_paths_set_exists(self):
        """Test public paths frozenset exists."""
        assert isinstance(_PUBLIC_PATHS_SET, frozenset)
        assert len(_PUBLIC_PATHS_SET) > 0

    def test_public_paths_contains_common_paths(self):
        """Test common public paths are included."""
        assert "/" in _PUBLIC_PATHS_SET
        assert "/health" in _PUBLIC_PATHS_SET
        assert "/docs" in _PUBLIC_PATHS_SET
        assert "/ping" in _PUBLIC_PATHS_SET


# ============================================================================
# Helper Functions
# ============================================================================

def create_mock_scope(
    path: str = "/test",
    method: str = "GET",
    headers: list = None,
    scope_type: str = "http"
) -> dict:
    """Create a mock ASGI scope."""
    if headers is None:
        headers = []
    # Convert string headers to bytes
    byte_headers = []
    for key, value in headers:
        if isinstance(key, str):
            key = key.encode("latin-1")
        if isinstance(value, str):
            value = value.encode("latin-1")
        byte_headers.append((key, value))
    
    return {
        "type": scope_type,
        "path": path,
        "method": method,
        "headers": byte_headers,
        "state": {},
    }


async def mock_receive():
    """Mock receive function."""
    return {"type": "http.request", "body": b""}


class MockSend:
    """Mock send function that captures responses."""
    
    def __init__(self):
        self.messages = []
    
    async def __call__(self, message: dict):
        self.messages.append(message)


# ============================================================================
# ClerkAuthMiddleware Initialization Tests
# ============================================================================

class TestClerkAuthMiddlewareInit:
    """Tests for middleware initialization."""

    def test_init_default(self, monkeypatch):
        """Test middleware initialization with default settings."""
        mock_app = AsyncMock()
        
        # Mock settings
        mock_settings = MagicMock()
        mock_settings.clerk_frontend_api = "test.clerk.accounts.dev"
        mock_settings.clerk_publishable_key = None
        
        monkeypatch.setattr(
            "backend.api.clerk_auth.get_settings",
            lambda: mock_settings
        )
        
        middleware = ClerkAuthMiddleware(mock_app)
        
        assert middleware.app == mock_app
        assert middleware.jwks == {}
        assert middleware.last_jwks_fetch == 0
        assert "test.clerk.accounts.dev" in middleware.jwks_url

    def test_init_with_public_paths(self, monkeypatch):
        """Test middleware with custom public paths."""
        mock_app = AsyncMock()
        
        mock_settings = MagicMock()
        mock_settings.clerk_frontend_api = "test.clerk.accounts.dev"
        
        monkeypatch.setattr(
            "backend.api.clerk_auth.get_settings",
            lambda: mock_settings
        )
        
        custom_paths = ["/custom/public"]
        middleware = ClerkAuthMiddleware(mock_app, public_paths=custom_paths)
        
        assert "/custom/public" in middleware._public_paths
        assert "/health" in middleware._public_paths  # Default still included

    def test_get_clerk_domain_from_settings(self, monkeypatch):
        """Test domain extraction from settings."""
        mock_app = AsyncMock()
        
        mock_settings = MagicMock()
        mock_settings.clerk_frontend_api = "myapp.clerk.accounts.dev"
        mock_settings.clerk_publishable_key = None
        
        monkeypatch.setattr(
            "backend.api.clerk_auth.get_settings",
            lambda: mock_settings
        )
        
        middleware = ClerkAuthMiddleware(mock_app)
        domain = middleware._get_clerk_domain()
        
        assert domain == "myapp.clerk.accounts.dev"

    def test_get_clerk_domain_sanitization(self, monkeypatch):
        """Test domain sanitization removes protocols."""
        mock_app = AsyncMock()
        
        mock_settings = MagicMock()
        mock_settings.clerk_frontend_api = "https://myapp.clerk.accounts.dev"
        mock_settings.clerk_publishable_key = None
        
        monkeypatch.setattr(
            "backend.api.clerk_auth.get_settings",
            lambda: mock_settings
        )
        
        middleware = ClerkAuthMiddleware(mock_app)
        domain = middleware._get_clerk_domain()
        
        assert "https://" not in domain
        assert domain == "myapp.clerk.accounts.dev"

    def test_get_clerk_domain_fallback(self, monkeypatch):
        """Test domain fallback when not configured."""
        mock_app = AsyncMock()
        
        mock_settings = MagicMock()
        mock_settings.clerk_frontend_api = None
        mock_settings.clerk_publishable_key = None
        
        monkeypatch.setattr(
            "backend.api.clerk_auth.get_settings",
            lambda: mock_settings
        )
        
        middleware = ClerkAuthMiddleware(mock_app)
        domain = middleware._get_clerk_domain()
        
        assert "clerk.accounts.dev" in domain


# ============================================================================
# JWKS Fetch Tests
# ============================================================================

class TestJWKSFetch:
    """Tests for JWKS fetching."""

    @pytest.mark.asyncio
    async def test_fetch_jwks_cold_cache(self, monkeypatch):
        """Test fetching JWKS when cache is cold."""
        mock_app = AsyncMock()
        
        mock_settings = MagicMock()
        mock_settings.clerk_frontend_api = "test.clerk.accounts.dev"
        
        monkeypatch.setattr(
            "backend.api.clerk_auth.get_settings",
            lambda: mock_settings
        )
        
        middleware = ClerkAuthMiddleware(mock_app)
        
        # Mock httpx client
        mock_response = MagicMock()
        mock_response.json.return_value = {"keys": [{"kid": "test-key"}]}
        mock_response.raise_for_status = MagicMock()
        
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.get = AsyncMock(return_value=mock_response)
        
        monkeypatch.setattr(
            "httpx.AsyncClient",
            lambda **kwargs: mock_client
        )
        
        jwks = await middleware._fetch_jwks()
        
        assert "keys" in jwks
        assert middleware.jwks == jwks
        assert middleware.last_jwks_fetch > 0

    @pytest.mark.asyncio
    async def test_fetch_jwks_warm_cache(self, monkeypatch):
        """Test returning cached JWKS when cache is warm."""
        mock_app = AsyncMock()
        
        mock_settings = MagicMock()
        mock_settings.clerk_frontend_api = "test.clerk.accounts.dev"
        
        monkeypatch.setattr(
            "backend.api.clerk_auth.get_settings",
            lambda: mock_settings
        )
        
        middleware = ClerkAuthMiddleware(mock_app)
        
        # Set warm cache
        cached_jwks = {"keys": [{"kid": "cached-key"}]}
        middleware.jwks = cached_jwks
        middleware.last_jwks_fetch = time.time()  # Just now
        
        jwks = await middleware._fetch_jwks()
        
        assert jwks == cached_jwks

    @pytest.mark.asyncio
    async def test_fetch_jwks_expired_cache(self, monkeypatch):
        """Test fetching when cache is expired."""
        mock_app = AsyncMock()
        
        mock_settings = MagicMock()
        mock_settings.clerk_frontend_api = "test.clerk.accounts.dev"
        
        monkeypatch.setattr(
            "backend.api.clerk_auth.get_settings",
            lambda: mock_settings
        )
        
        middleware = ClerkAuthMiddleware(mock_app)
        
        # Set expired cache (25 hours ago)
        middleware.jwks = {"keys": [{"kid": "old-key"}]}
        middleware.last_jwks_fetch = time.time() - (25 * 3600)
        
        # Mock httpx client
        mock_response = MagicMock()
        mock_response.json.return_value = {"keys": [{"kid": "new-key"}]}
        mock_response.raise_for_status = MagicMock()
        
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.get = AsyncMock(return_value=mock_response)
        
        monkeypatch.setattr(
            "httpx.AsyncClient",
            lambda **kwargs: mock_client
        )
        
        jwks = await middleware._fetch_jwks()
        
        assert jwks["keys"][0]["kid"] == "new-key"


# ============================================================================
# ASGI Middleware Tests
# ============================================================================

class TestASGIHandler:
    """Tests for the main ASGI __call__ method."""

    @pytest.mark.asyncio
    async def test_non_http_scope(self, monkeypatch):
        """Test bypass for non-HTTP scopes (e.g., WebSocket)."""
        mock_app = AsyncMock()
        
        mock_settings = MagicMock()
        mock_settings.clerk_frontend_api = "test.clerk.accounts.dev"
        
        monkeypatch.setattr(
            "backend.api.clerk_auth.get_settings",
            lambda: mock_settings
        )
        
        middleware = ClerkAuthMiddleware(mock_app)
        
        scope = create_mock_scope(scope_type="websocket")
        send = MockSend()
        
        await middleware(scope, mock_receive, send)
        
        mock_app.assert_called_once()

    @pytest.mark.asyncio
    async def test_options_request(self, monkeypatch):
        """Test bypass for OPTIONS requests (CORS preflight)."""
        mock_app = AsyncMock()
        
        mock_settings = MagicMock()
        mock_settings.clerk_frontend_api = "test.clerk.accounts.dev"
        
        monkeypatch.setattr(
            "backend.api.clerk_auth.get_settings",
            lambda: mock_settings
        )
        
        middleware = ClerkAuthMiddleware(mock_app)
        
        scope = create_mock_scope(method="OPTIONS")
        send = MockSend()
        
        await middleware(scope, mock_receive, send)
        
        mock_app.assert_called_once()

    @pytest.mark.asyncio
    async def test_public_path_bypass(self, monkeypatch):
        """Test bypass for public paths."""
        mock_app = AsyncMock()
        
        mock_settings = MagicMock()
        mock_settings.clerk_frontend_api = "test.clerk.accounts.dev"
        
        monkeypatch.setattr(
            "backend.api.clerk_auth.get_settings",
            lambda: mock_settings
        )
        
        middleware = ClerkAuthMiddleware(mock_app)
        
        scope = create_mock_scope(path="/health")
        send = MockSend()
        
        await middleware(scope, mock_receive, send)
        
        mock_app.assert_called_once()

    @pytest.mark.asyncio
    async def test_missing_auth_header(self, monkeypatch):
        """Test 401 response when Authorization header missing."""
        mock_app = AsyncMock()
        
        mock_settings = MagicMock()
        mock_settings.clerk_frontend_api = "test.clerk.accounts.dev"
        mock_settings.api_key = ""
        
        monkeypatch.setattr(
            "backend.api.clerk_auth.get_settings",
            lambda: mock_settings
        )
        
        middleware = ClerkAuthMiddleware(mock_app)
        
        scope = create_mock_scope(path="/protected")
        send = MockSend()
        
        await middleware(scope, mock_receive, send)
        
        # Check response was sent
        assert len(send.messages) == 2
        assert send.messages[0]["type"] == "http.response.start"
        assert send.messages[0]["status"] == 401
        mock_app.assert_not_called()

    @pytest.mark.asyncio
    async def test_api_key_fallback(self, monkeypatch):
        """Test API key authentication fallback."""
        mock_app = AsyncMock()
        
        mock_settings = MagicMock()
        mock_settings.clerk_frontend_api = "test.clerk.accounts.dev"
        mock_settings.api_key = "valid-api-key-123"
        
        monkeypatch.setattr(
            "backend.api.clerk_auth.get_settings",
            lambda: mock_settings
        )
        
        middleware = ClerkAuthMiddleware(mock_app)
        
        scope = create_mock_scope(
            path="/protected",
            headers=[("x-api-key", "valid-api-key-123")]
        )
        send = MockSend()
        
        await middleware(scope, mock_receive, send)
        
        mock_app.assert_called_once()

    @pytest.mark.asyncio
    async def test_api_key_mismatch(self, monkeypatch):
        """Test 401 when API key doesn't match."""
        mock_app = AsyncMock()
        
        mock_settings = MagicMock()
        mock_settings.clerk_frontend_api = "test.clerk.accounts.dev"
        mock_settings.api_key = "valid-api-key-123"
        
        monkeypatch.setattr(
            "backend.api.clerk_auth.get_settings",
            lambda: mock_settings
        )
        
        middleware = ClerkAuthMiddleware(mock_app)
        
        scope = create_mock_scope(
            path="/protected",
            headers=[("x-api-key", "wrong-key")]
        )
        send = MockSend()
        
        await middleware(scope, mock_receive, send)
        
        assert len(send.messages) == 2
        assert send.messages[0]["status"] == 401
        mock_app.assert_not_called()


# ============================================================================
# Test Token Authentication Tests
# ============================================================================

class TestTestTokenAuth:
    """Tests for test token authentication (TEST_MODE)."""

    @pytest.mark.asyncio
    async def test_test_token_valid(self, monkeypatch):
        """Test valid test token bypass."""
        mock_app = AsyncMock()
        
        mock_settings = MagicMock()
        mock_settings.clerk_frontend_api = "test.clerk.accounts.dev"
        mock_settings.api_key = ""
        
        monkeypatch.setattr(
            "backend.api.clerk_auth.get_settings",
            lambda: mock_settings
        )
        
        # Set test environment
        monkeypatch.setenv("TEST_MODE", "true")
        monkeypatch.setenv("APP_ENV", "development")
        test_token = "a" * 32  # Valid length test token
        monkeypatch.setenv("TEST_AUTH_TOKEN", test_token)
        
        middleware = ClerkAuthMiddleware(mock_app)
        
        scope = create_mock_scope(
            path="/protected",
            headers=[("x-test-token", test_token)]
        )
        send = MockSend()
        
        await middleware(scope, mock_receive, send)
        
        mock_app.assert_called_once()

    @pytest.mark.asyncio
    async def test_test_token_invalid(self, monkeypatch):
        """Test invalid test token rejected."""
        mock_app = AsyncMock()
        
        mock_settings = MagicMock()
        mock_settings.clerk_frontend_api = "test.clerk.accounts.dev"
        mock_settings.api_key = ""
        
        monkeypatch.setattr(
            "backend.api.clerk_auth.get_settings",
            lambda: mock_settings
        )
        
        # Set test environment
        monkeypatch.setenv("TEST_MODE", "true")
        monkeypatch.setenv("APP_ENV", "development")
        monkeypatch.setenv("TEST_AUTH_TOKEN", "valid-token-12345678901234567890123456789012")
        
        middleware = ClerkAuthMiddleware(mock_app)
        
        scope = create_mock_scope(
            path="/protected",
            headers=[("x-test-token", "wrong-token")]
        )
        send = MockSend()
        
        await middleware(scope, mock_receive, send)
        
        # Should fall through to JWT check and fail
        assert len(send.messages) == 2
        assert send.messages[0]["status"] == 401

    @pytest.mark.asyncio
    async def test_test_token_production_blocked(self, monkeypatch):
        """Test test token blocked in production."""
        mock_app = AsyncMock()
        
        mock_settings = MagicMock()
        mock_settings.clerk_frontend_api = "test.clerk.accounts.dev"
        mock_settings.api_key = ""
        
        monkeypatch.setattr(
            "backend.api.clerk_auth.get_settings",
            lambda: mock_settings
        )
        
        # Set production environment
        monkeypatch.setenv("TEST_MODE", "true")
        monkeypatch.setenv("APP_ENV", "production")
        monkeypatch.setenv("TEST_AUTH_TOKEN", "valid-token-12345678901234567890123456789012")
        
        middleware = ClerkAuthMiddleware(mock_app)
        
        scope = create_mock_scope(
            path="/protected",
            headers=[("x-test-token", "valid-token-12345678901234567890123456789012")]
        )
        send = MockSend()
        
        await middleware(scope, mock_receive, send)
        
        # Should fall through to JWT check and fail
        assert len(send.messages) == 2
        assert send.messages[0]["status"] == 401


# ============================================================================
# JWT Validation Tests
# ============================================================================

class TestJWTValidation:
    """Tests for JWT token validation."""

    @pytest.mark.asyncio
    async def test_valid_jwt_token(self, monkeypatch):
        """Test successful JWT validation."""
        mock_app = AsyncMock()
        
        mock_settings = MagicMock()
        mock_settings.clerk_frontend_api = "test.clerk.accounts.dev"
        mock_settings.api_key = ""
        
        monkeypatch.setattr(
            "backend.api.clerk_auth.get_settings",
            lambda: mock_settings
        )
        
        middleware = ClerkAuthMiddleware(mock_app)
        
        # Mock JWKS
        middleware.jwks = {
            "keys": [{
                "kid": "test-key-id",
                "kty": "RSA",
                "n": "test-modulus",
                "e": "AQAB"
            }]
        }
        middleware.last_jwks_fetch = time.time()
        
        # Mock JWT operations
        mock_header = {"kid": "test-key-id"}
        mock_payload = {"sub": "user_123", "exp": time.time() + 3600}
        
        with patch("jwt.get_unverified_header", return_value=mock_header):
            with patch("jwt.algorithms.RSAAlgorithm.from_jwk") as mock_from_jwk:
                mock_key = MagicMock()
                mock_from_jwk.return_value = mock_key
                
                with patch("jwt.decode", return_value=mock_payload):
                    scope = create_mock_scope(
                        path="/protected",
                        headers=[("authorization", "Bearer valid_token_here")]
                    )
                    send = MockSend()
                    
                    await middleware(scope, mock_receive, send)
                    
                    mock_app.assert_called_once()
                    # Check user_id was injected
                    call_args = mock_app.call_args
                    scope_arg = call_args[0][0]
                    assert scope_arg.get("state", {}).get("user_id") == "user_123"

    @pytest.mark.asyncio
    async def test_expired_token(self, monkeypatch):
        """Test 401 for expired token."""
        mock_app = AsyncMock()
        
        mock_settings = MagicMock()
        mock_settings.clerk_frontend_api = "test.clerk.accounts.dev"
        mock_settings.api_key = ""
        
        monkeypatch.setattr(
            "backend.api.clerk_auth.get_settings",
            lambda: mock_settings
        )
        
        middleware = ClerkAuthMiddleware(mock_app)
        
        middleware.jwks = {
            "keys": [{
                "kid": "test-key-id",
                "kty": "RSA",
                "n": "test-modulus",
                "e": "AQAB"
            }]
        }
        middleware.last_jwks_fetch = time.time()
        
        mock_header = {"kid": "test-key-id"}
        # Expired payload
        mock_payload = {"sub": "user_123", "exp": time.time() - 3600}
        
        with patch("jwt.get_unverified_header", return_value=mock_header):
            with patch("jwt.algorithms.RSAAlgorithm.from_jwk") as mock_from_jwk:
                mock_key = MagicMock()
                mock_from_jwk.return_value = mock_key
                
                with patch("jwt.decode", return_value=mock_payload):
                    scope = create_mock_scope(
                        path="/protected",
                        headers=[("authorization", "Bearer expired_token")]
                    )
                    send = MockSend()
                    
                    await middleware(scope, mock_receive, send)
                    
                    assert len(send.messages) == 2
                    assert send.messages[0]["status"] == 401
                    mock_app.assert_not_called()

    @pytest.mark.asyncio
    async def test_jwt_expired_signature_error(self, monkeypatch):
        """Test handling of ExpiredSignatureError."""
        mock_app = AsyncMock()
        
        mock_settings = MagicMock()
        mock_settings.clerk_frontend_api = "test.clerk.accounts.dev"
        mock_settings.api_key = ""
        
        monkeypatch.setattr(
            "backend.api.clerk_auth.get_settings",
            lambda: mock_settings
        )
        
        middleware = ClerkAuthMiddleware(mock_app)
        
        middleware.jwks = {
            "keys": [{"kid": "test-key-id", "kty": "RSA", "n": "test", "e": "AQAB"}]
        }
        middleware.last_jwks_fetch = time.time()
        
        import jwt as jwt_lib
        
        with patch("jwt.get_unverified_header", return_value={"kid": "test-key-id"}):
            with patch("jwt.algorithms.RSAAlgorithm.from_jwk") as mock_from_jwk:
                mock_from_jwk.return_value = MagicMock()
                
                with patch("jwt.decode", side_effect=jwt_lib.ExpiredSignatureError("Token expired")):
                    scope = create_mock_scope(
                        path="/protected",
                        headers=[("authorization", "Bearer expired_token")]
                    )
                    send = MockSend()
                    
                    await middleware(scope, mock_receive, send)
                    
                    assert len(send.messages) == 2
                    assert send.messages[0]["status"] == 401

    @pytest.mark.asyncio
    async def test_jwt_generic_error(self, monkeypatch):
        """Test handling of generic JWT errors."""
        mock_app = AsyncMock()
        
        mock_settings = MagicMock()
        mock_settings.clerk_frontend_api = "test.clerk.accounts.dev"
        mock_settings.api_key = ""
        
        monkeypatch.setattr(
            "backend.api.clerk_auth.get_settings",
            lambda: mock_settings
        )
        
        middleware = ClerkAuthMiddleware(mock_app)
        
        middleware.jwks = {
            "keys": [{"kid": "test-key-id", "kty": "RSA", "n": "test", "e": "AQAB"}]
        }
        middleware.last_jwks_fetch = time.time()
        
        with patch("jwt.get_unverified_header", return_value={"kid": "test-key-id"}):
            with patch("jwt.algorithms.RSAAlgorithm.from_jwk") as mock_from_jwk:
                mock_from_jwk.return_value = MagicMock()
                
                with patch("jwt.decode", side_effect=Exception("Invalid token")):
                    scope = create_mock_scope(
                        path="/protected",
                        headers=[("authorization", "Bearer bad_token")]
                    )
                    send = MockSend()
                    
                    await middleware(scope, mock_receive, send)
                    
                    assert len(send.messages) == 2
                    assert send.messages[0]["status"] == 401

    @pytest.mark.asyncio
    async def test_jwk_not_found(self, monkeypatch):
        """Test 401 when JWK key ID not found."""
        mock_app = AsyncMock()
        
        mock_settings = MagicMock()
        mock_settings.clerk_frontend_api = "test.clerk.accounts.dev"
        mock_settings.api_key = ""
        
        monkeypatch.setattr(
            "backend.api.clerk_auth.get_settings",
            lambda: mock_settings
        )
        
        middleware = ClerkAuthMiddleware(mock_app)
        
        middleware.jwks = {
            "keys": [{"kid": "different-key-id", "kty": "RSA", "n": "test", "e": "AQAB"}]
        }
        middleware.last_jwks_fetch = time.time()
        
        with patch("jwt.get_unverified_header", return_value={"kid": "unknown-key-id"}):
            scope = create_mock_scope(
                path="/protected",
                headers=[("authorization", "Bearer token_with_unknown_kid")]
            )
            send = MockSend()
            
            await middleware(scope, mock_receive, send)
            
            assert len(send.messages) == 2
            assert send.messages[0]["status"] == 401
