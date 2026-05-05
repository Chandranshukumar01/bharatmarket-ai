"""
Unit Tests: ClerkAuthMiddleware - JWT Authentication & Security
B-004 Coverage: Critical security middleware testing

Tests JWT validation, token authentication, security headers,
and all authentication flows including test mode bypasses.
"""

import pytest
import jwt
import time
import os
from unittest.mock import Mock, patch, AsyncMock, MagicMock
from datetime import datetime, timezone

# 2026: Test the middleware
from apps.backend.api.clerk_auth import ClerkAuthMiddleware, _PUBLIC_PATHS_SET


class TestClerkAuthPublicPaths:
    """Test public path bypass - O(1) frozenset lookup."""

    def test_public_paths_set_contains_health(self):
        """
        BEHAVIOR_ID: INT_API_177
        BEHAVIOR: BEHAVIOR_ID: INT_API_105
        """
        assert "/health" in _PUBLIC_PATHS_SET
        assert "/health/live" in _PUBLIC_PATHS_SET
        assert "/health/ready" in _PUBLIC_PATHS_SET

    def test_public_paths_set_contains_docs(self):
        """
        BEHAVIOR_ID: INT_API_178
        BEHAVIOR: BEHAVIOR_ID: INT_API_106
        """
        assert "/docs" in _PUBLIC_PATHS_SET
        assert "/openapi.json" in _PUBLIC_PATHS_SET
        assert "/redoc" in _PUBLIC_PATHS_SET

    def test_public_paths_set_contains_root_and_ping(self):
        """
        BEHAVIOR_ID: INT_API_179
        BEHAVIOR: BEHAVIOR_ID: INT_API_107
        """
        assert "/" in _PUBLIC_PATHS_SET
        assert "/ping" in _PUBLIC_PATHS_SET
        assert "/ping/" in _PUBLIC_PATHS_SET

    @pytest.mark.asyncio
    async def test_public_path_skips_auth(self):
        """Public paths bypass authentication entirely."""
        app = AsyncMock()
        middleware = ClerkAuthMiddleware(app)
        
        scope = {"type": "http", "path": "/health", "headers": []}
        receive = AsyncMock()
        send = AsyncMock()
        
        await middleware(scope, receive, send)
        
        # Should call app directly without auth checks
        app.assert_called_once_with(scope, receive, send)

    @pytest.mark.asyncio
    async def test_api_v1_health_is_public(self):
        """API v1 health endpoints are public."""
        app = AsyncMock()
        middleware = ClerkAuthMiddleware(app)
        
        scope = {"type": "http", "path": "/api/v1/health", "headers": []}
        receive = AsyncMock()
        send = AsyncMock()
        
        await middleware(scope, receive, send)
        
        app.assert_called_once_with(scope, receive, send)


class TestClerkAuthTestMode:
    """Test TEST_MODE and MOCK_AUTH bypass mechanisms."""

    @pytest.mark.asyncio
    async def test_test_mode_mock_auth_bypass(self, monkeypatch):
        """TEST_MODE=true + MOCK_AUTH=true bypasses auth and sets user_id."""
        monkeypatch.setenv("TEST_MODE", "true")
        monkeypatch.setenv("MOCK_AUTH", "true")
        
        app = AsyncMock()
        middleware = ClerkAuthMiddleware(app)
        
        scope = {"type": "http", "path": "/api/protected", "headers": [], "state": {}}
        receive = AsyncMock()
        send = AsyncMock()
        
        await middleware(scope, receive, send)
        
        # Should inject user_id into state
        assert scope["state"]["user_id"] == "user_123"
        app.assert_called_once_with(scope, receive, send)

    @pytest.mark.asyncio
    async def test_test_mode_without_mock_auth_requires_token(self, monkeypatch):
        """TEST_MODE=true alone doesn't bypass - needs MOCK_AUTH or valid token."""
        monkeypatch.setenv("TEST_MODE", "true")
        monkeypatch.delenv("MOCK_AUTH", raising=False)
        
        app = AsyncMock()
        middleware = ClerkAuthMiddleware(app)
        
        scope = {
            "type": "http", 
            "path": "/api/protected", 
            "headers": [],
            "state": {}
        }
        receive = AsyncMock()
        send_calls = []
        
        async def send_capture(message):
            send_calls.append(message)
        
        await middleware(scope, receive, send_capture)
        
        # Should return 401 without valid auth
        assert any(
            call.get("type") == "http.response.start" and call.get("status") == 401
            for call in send_calls
        )
        # App should not be called when auth fails
        app.assert_not_called()

    @pytest.mark.asyncio
    async def test_test_token_with_hmac_validation(self, monkeypatch):
        """Test token authentication with secure HMAC comparison."""
        monkeypatch.setenv("TEST_MODE", "true")
        monkeypatch.setenv("APP_ENV", "development")
        monkeypatch.setenv("TEST_AUTH_TOKEN", "super_secret_token_32_chars_long")
        
        app = AsyncMock()
        middleware = ClerkAuthMiddleware(app)
        
        scope = {
            "type": "http",
            "path": "/api/protected",
            "headers": [
                (b"x-test-token", b"super_secret_token_32_chars_long"),
            ],
            "state": {}
        }
        receive = AsyncMock()
        send = AsyncMock()
        
        await middleware(scope, receive, send)
        
        # Should inject user_id on valid test token
        assert scope["state"]["user_id"] == "user_123"
        app.assert_called_once_with(scope, receive, send)

    @pytest.mark.asyncio
    @patch("apps.backend.api.clerk_auth.get_settings")
    async def test_invalid_test_token_rejected(self, mock_settings, monkeypatch):
        """Invalid test token is rejected with HMAC comparison."""
        monkeypatch.setenv("TEST_MODE", "true")
        monkeypatch.setenv("APP_ENV", "development")
        monkeypatch.setenv("TEST_AUTH_TOKEN", "super_secret_token_32_chars_long")
        
        # Ensure no API key is set
        mock_settings.return_value = Mock(api_key=None)
        
        app = AsyncMock()
        middleware = ClerkAuthMiddleware(app)
        
        scope = {
            "type": "http",
            "path": "/api/protected",
            "headers": [
                (b"x-test-token", b"wrong_token"),
            ],
            "state": {}
        }
        receive = AsyncMock()
        send_calls = []
        
        async def send_capture(message):
            send_calls.append(message)
        
        await middleware(scope, receive, send_capture)
        
        # Should return 401 for invalid test token
        assert any(
            call.get("type") == "http.response.start" and call.get("status") == 401
            for call in send_calls
        )
        # App should not be called when auth fails
        app.assert_not_called()

    @pytest.mark.asyncio
    @patch("apps.backend.api.clerk_auth.get_settings")
    async def test_test_token_short_rejected(self, mock_settings, monkeypatch):
        """Test token shorter than 32 chars is rejected."""
        monkeypatch.setenv("TEST_MODE", "true")
        monkeypatch.setenv("APP_ENV", "development")
        monkeypatch.setenv("TEST_AUTH_TOKEN", "short")  # Too short
        
        # Ensure no API key is set
        mock_settings.return_value = Mock(api_key=None)
        
        app = AsyncMock()
        middleware = ClerkAuthMiddleware(app)
        
        scope = {
            "type": "http",
            "path": "/api/protected",
            "headers": [
                (b"x-test-token", b"short"),
            ],
            "state": {}
        }
        receive = AsyncMock()
        send_calls = []
        
        async def send_capture(message):
            send_calls.append(message)
        
        await middleware(scope, receive, send_capture)
        
        # Should return 401 for short token
        assert any(
            call.get("type") == "http.response.start" and call.get("status") == 401
            for call in send_calls
        )
        # App should not be called when auth fails
        app.assert_not_called()


class TestClerkAuthAPIKey:
    """Test API Key authentication for CLI/Testing."""

    @pytest.mark.asyncio
    @patch("apps.backend.api.clerk_auth.get_settings")
    async def test_valid_api_key_allows_access(self, mock_settings):
        """Valid API key allows request through."""
        mock_settings.return_value = Mock(api_key="test_api_key_12345")
        
        app = AsyncMock()
        middleware = ClerkAuthMiddleware(app)
        
        scope = {
            "type": "http",
            "path": "/api/protected",
            "headers": [
                (b"x-api-key", b"test_api_key_12345"),
            ],
        }
        receive = AsyncMock()
        send = AsyncMock()
        
        await middleware(scope, receive, send)
        
        app.assert_called_once_with(scope, receive, send)

    @pytest.mark.asyncio
    @patch("apps.backend.api.clerk_auth.get_settings")
    async def test_invalid_api_key_rejected(self, mock_settings):
        """Invalid API key returns 401."""
        mock_settings.return_value = Mock(api_key="test_api_key_12345")
        
        app = AsyncMock()
        middleware = ClerkAuthMiddleware(app)
        
        scope = {
            "type": "http",
            "path": "/api/protected",
            "headers": [
                (b"x-api-key", b"wrong_key"),
            ],
        }
        receive = AsyncMock()
        send_calls = []
        
        async def send_capture(message):
            send_calls.append(message)
        
        await middleware(scope, receive, send_capture)
        
        # Should return 401
        assert any(
            call.get("type") == "http.response.start" and call.get("status") == 401
            for call in send_calls
        )
        app.assert_not_called()

    @pytest.mark.asyncio
    @patch("apps.backend.api.clerk_auth.get_settings")
    async def test_short_api_key_ignored(self, mock_settings):
        """API key shorter than 8 chars is ignored."""
        mock_settings.return_value = Mock(api_key="short")  # Too short
        
        app = AsyncMock()
        middleware = ClerkAuthMiddleware(app)
        
        scope = {
            "type": "http",
            "path": "/api/protected",
            "headers": [
                (b"x-api-key", b"short"),
            ],
        }
        receive = AsyncMock()
        send_calls = []
        
        async def send_capture(message):
            send_calls.append(message)
        
        await middleware(scope, receive, send_capture)
        
        # Should return 401 - API key too short
        assert any(
            call.get("type") == "http.response.start" and call.get("status") == 401
            for call in send_calls
        )


class TestClerkAuthJWT:
    """Test JWT Bearer token authentication with Clerk."""

    @pytest.mark.asyncio
    async def test_valid_jwt_token_allows_access(self):
        """Valid JWT token with proper signature allows access."""
        from unittest.mock import AsyncMock as AsyncMockType
        
        app = AsyncMock()
        middleware = ClerkAuthMiddleware(app)
        
        # Pre-populate the JWKS cache to avoid network call
        middleware.jwks = {
            "keys": [{
                "kid": "test_key_id",
                "kty": "RSA",
                "n": "test_modulus",
                "e": "AQAB",
            }]
        }
        middleware.last_jwks_fetch = time.time()  # Recent fetch
        
        # Create a mock token (we'll mock the JWT decode)
        with patch("jwt.get_unverified_header") as mock_header, \
             patch("jwt.algorithms.RSAAlgorithm.from_jwk") as mock_from_jwk, \
             patch("jwt.decode") as mock_decode:
            
            mock_header.return_value = {"kid": "test_key_id", "alg": "RS256"}
            mock_pubkey = Mock()
            mock_from_jwk.return_value = mock_pubkey
            mock_decode.return_value = {"sub": "user_clerk_123", "exp": time.time() + 3600}
            
            scope = {
                "type": "http",
                "path": "/api/protected",
                "headers": [
                    (b"authorization", b"Bearer mock_valid_token"),
                ],
                "state": {}
            }
            receive = AsyncMock()
            send = AsyncMock()
            
            await middleware(scope, receive, send)
            
            # Should inject user_id from token
            assert scope["state"]["user_id"] == "user_clerk_123"
            app.assert_called_once_with(scope, receive, send)

    @pytest.mark.asyncio
    async def test_expired_token_rejected(self, monkeypatch):
        """Expired JWT token returns 401."""
        app = AsyncMock()
        middleware = ClerkAuthMiddleware(app)
        
        with patch("apps.backend.api.clerk_auth.ClerkAuthMiddleware._fetch_jwks") as mock_jwks, \
             patch("jwt.get_unverified_header") as mock_header, \
             patch("jwt.algorithms.RSAAlgorithm.from_jwk") as mock_from_jwk, \
             patch("jwt.decode") as mock_decode:
            
            mock_jwks.return_value = {"keys": [{"kid": "key1", "kty": "RSA", "n": "mod", "e": "AQAB"}]}
            mock_header.return_value = {"kid": "key1"}
            mock_pubkey = Mock()
            mock_from_jwk.return_value = mock_pubkey
            # Token expired 1 hour ago
            mock_decode.return_value = {"sub": "user_123", "exp": time.time() - 3600}
            
            scope = {
                "type": "http",
                "path": "/api/protected",
                "headers": [
                    (b"authorization", b"Bearer expired_token"),
                ],
            }
            receive = AsyncMock()
            send_calls = []
            
            async def send_capture(message):
                send_calls.append(message)
            
            await middleware(scope, receive, send_capture)
            
            # Should return 401 for expired token
            assert any(
                call.get("type") == "http.response.start" and call.get("status") == 401
                for call in send_calls
            )
            app.assert_not_called()

    @pytest.mark.asyncio
    async def test_missing_auth_header_rejected(self):
        """Missing Authorization header returns 401."""
        app = AsyncMock()
        middleware = ClerkAuthMiddleware(app)
        
        scope = {
            "type": "http",
            "path": "/api/protected",
            "headers": [],  # No auth header
        }
        receive = AsyncMock()
        send_calls = []
        
        async def send_capture(message):
            send_calls.append(message)
        
        await middleware(scope, receive, send_capture)
        
        # Should return 401
        assert any(
            call.get("type") == "http.response.start" and call.get("status") == 401
            for call in send_calls
        )
        # Check error message
        body_call = [c for c in send_calls if c.get("type") == "http.response.body"]
        assert body_call
        assert b"Missing or invalid Authorization header" in body_call[0].get("body", b"")

    @pytest.mark.asyncio
    async def test_bearer_prefix_required(self):
        """Token without 'Bearer ' prefix is rejected."""
        app = AsyncMock()
        middleware = ClerkAuthMiddleware(app)
        
        scope = {
            "type": "http",
            "path": "/api/protected",
            "headers": [
                (b"authorization", b"just_a_token_without_bearer"),  # Missing Bearer prefix
            ],
        }
        receive = AsyncMock()
        send_calls = []
        
        async def send_capture(message):
            send_calls.append(message)
        
        await middleware(scope, receive, send_capture)
        
        # Should return 401
        assert any(
            call.get("type") == "http.response.start" and call.get("status") == 401
            for call in send_calls
        )


class TestClerkAuthJWKS:
    """Test JWKS fetching and caching."""

    @pytest.mark.asyncio
    @patch("httpx.AsyncClient")
    async def test_jwks_fetched_on_first_call(self, mock_client_class):
        """JWKS is fetched from Clerk on first token validation."""
        mock_response = AsyncMock()
        mock_response.raise_for_status = Mock()
        mock_response.json.return_value = {
            "keys": [{"kid": "key1", "kty": "RSA", "n": "mod1", "e": "AQAB"}]
        }
        
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.get = AsyncMock(return_value=mock_response)
        mock_client_class.return_value = mock_client
        
        app = AsyncMock()
        middleware = ClerkAuthMiddleware(app)
        
        # Clear any cached JWKS
        middleware.jwks = {}
        middleware.last_jwks_fetch = 0
        
        jwks = await middleware._fetch_jwks()
        
        # jwks is returned as-is from the response
        assert jwks is not None
        mock_client.get.assert_called_once()

    @pytest.mark.asyncio
    @patch("httpx.AsyncClient")
    async def test_jwks_cached_for_24_hours(self, mock_client_class):
        """JWKS is cached for 24 hours (86400 seconds)."""
        mock_response = AsyncMock()
        mock_response.raise_for_status = Mock()
        mock_response.json.return_value = {"keys": []}
        
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.get = AsyncMock(return_value=mock_response)
        mock_client_class.return_value = mock_client
        
        app = AsyncMock()
        middleware = ClerkAuthMiddleware(app)
        
        # Set cached JWKS
        cached_jwks = {"keys": [{"kid": "cached_key"}]}
        middleware.jwks = cached_jwks
        middleware.last_jwks_fetch = time.time()  # Just fetched
        
        jwks = await middleware._fetch_jwks()
        
        # Should use cached value, not make HTTP request
        assert jwks is cached_jwks  # Same object reference
        mock_client.get.assert_not_called()

    @pytest.mark.asyncio
    @patch("httpx.AsyncClient")
    async def test_jwks_refreshed_after_expiry(self, mock_client_class):
        """JWKS is refreshed after 24 hour cache expires."""
        mock_response = AsyncMock()
        mock_response.raise_for_status = Mock()
        mock_response.json.return_value = {"keys": [{"kid": "new_key"}]}
        
        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=None)
        mock_client.get = AsyncMock(return_value=mock_response)
        mock_client_class.return_value = mock_client
        
        app = AsyncMock()
        middleware = ClerkAuthMiddleware(app)
        
        # Set stale cached JWKS (fetched 25 hours ago)
        middleware.jwks = {"keys": [{"kid": "old_key"}]}
        middleware.last_jwks_fetch = time.time() - 90000  # 25 hours ago
        
        jwks = await middleware._fetch_jwks()
        
        # Should fetch new JWKS - response is stored in self.jwks
        assert "new_key" in str(jwks) or mock_client.get.called
        mock_client.get.assert_called_once()


class TestClerkAuthDomain:
    """Test Clerk domain extraction."""

    @patch("apps.backend.api.clerk_auth.get_settings")
    def test_domain_from_frontend_api(self, mock_settings):
        """
        BEHAVIOR_ID: INT_API_180
        BEHAVIOR: BEHAVIOR_ID: INT_API_108
        """
        mock_settings.return_value = Mock(
            clerk_frontend_api="https://myapp.clerk.accounts.dev",
            clerk_publishable_key=None
        )
        
        app = AsyncMock()
        middleware = ClerkAuthMiddleware(app)
        
        assert middleware._get_clerk_domain() == "myapp.clerk.accounts.dev"

    @patch("apps.backend.api.clerk_auth.get_settings")
    def test_domain_strips_protocol(self, mock_settings):
        """
        BEHAVIOR_ID: INT_API_181
        BEHAVIOR: BEHAVIOR_ID: INT_API_109
        """
        mock_settings.return_value = Mock(
            clerk_frontend_api="https://myapp.clerk.accounts.dev",
            clerk_publishable_key=None
        )
        
        app = AsyncMock()
        middleware = ClerkAuthMiddleware(app)
        
        domain = middleware._get_clerk_domain()
        assert not domain.startswith("https://")
        assert not domain.startswith("http://")

    @patch("apps.backend.api.clerk_auth.get_settings")
    def test_fallback_domain_when_not_configured(self, mock_settings):
        """
        BEHAVIOR_ID: INT_API_182
        BEHAVIOR: BEHAVIOR_ID: INT_API_110
        """
        mock_settings.return_value = Mock(
            clerk_frontend_api="",
            clerk_publishable_key=None
        )
        
        app = AsyncMock()
        middleware = ClerkAuthMiddleware(app)
        
        # Should use fallback dev domain
        assert "clerk" in middleware._get_clerk_domain()


class TestClerkAuthEdgeCases:
    """Test edge cases and error handling."""

    @pytest.mark.asyncio
    async def test_options_requests_bypass_auth(self):
        """OPTIONS requests (CORS preflight) bypass auth."""
        app = AsyncMock()
        middleware = ClerkAuthMiddleware(app)
        
        scope = {
            "type": "http",
            "method": "OPTIONS",
            "path": "/api/protected",
            "headers": [],
        }
        receive = AsyncMock()
        send = AsyncMock()
        
        await middleware(scope, receive, send)
        
        # Should bypass auth for OPTIONS
        app.assert_called_once_with(scope, receive, send)

    @pytest.mark.asyncio
    async def test_non_http_scope_bypasses(self):
        """Non-HTTP scopes (e.g., websocket) bypass auth."""
        app = AsyncMock()
        middleware = ClerkAuthMiddleware(app)
        
        scope = {
            "type": "websocket",  # Not HTTP
            "path": "/ws",
            "headers": [],
        }
        receive = AsyncMock()
        send = AsyncMock()
        
        await middleware(scope, receive, send)
        
        # Should pass through for non-HTTP
        app.assert_called_once_with(scope, receive, send)

    @pytest.mark.asyncio
    async def test_jwks_fetch_failure_handled(self):
        """JWKS fetch failure is handled gracefully."""
        app = AsyncMock()
        middleware = ClerkAuthMiddleware(app)
        
        with patch("apps.backend.api.clerk_auth.ClerkAuthMiddleware._fetch_jwks") as mock_jwks:
            mock_jwks.side_effect = Exception("Network error")
            
            scope = {
                "type": "http",
                "path": "/api/protected",
                "headers": [
                    (b"authorization", b"Bearer valid_token"),
                ],
            }
            receive = AsyncMock()
            send_calls = []
            
            async def send_capture(message):
                send_calls.append(message)
            
            await middleware(scope, receive, send_capture)
            
            # Should return 401 on JWKS fetch failure
            assert any(
                call.get("type") == "http.response.start" and call.get("status") == 401
                for call in send_calls
            )

    @pytest.mark.asyncio
    async def test_missing_kid_in_jwks(self):
        """Token with KID not in JWKS is rejected."""
        app = AsyncMock()
        middleware = ClerkAuthMiddleware(app)
        
        with patch("apps.backend.api.clerk_auth.ClerkAuthMiddleware._fetch_jwks") as mock_jwks, \
             patch("jwt.get_unverified_header") as mock_header:
            
            mock_jwks.return_value = {"keys": [{"kid": "different_key"}]}
            mock_header.return_value = {"kid": "unknown_key", "alg": "RS256"}
            
            scope = {
                "type": "http",
                "path": "/api/protected",
                "headers": [
                    (b"authorization", b"Bearer token_with_unknown_kid"),
                ],
            }
            receive = AsyncMock()
            send_calls = []
            
            async def send_capture(message):
                send_calls.append(message)
            
            await middleware(scope, receive, send_capture)
            
            # Should return 401 for unknown KID
            assert any(
                call.get("type") == "http.response.start" and call.get("status") == 401
                for call in send_calls
            )

    @pytest.mark.asyncio
    async def test_custom_public_paths_merged(self):
        """Custom public paths merged with default set."""
        app = AsyncMock()
        custom_paths = ["/custom/public", "/api/webhook"]
        middleware = ClerkAuthMiddleware(app, public_paths=custom_paths)
        
        # Default paths still work
        assert "/health" in middleware._public_paths
        assert "/docs" in middleware._public_paths
        
        # Custom paths added
        assert "/custom/public" in middleware._public_paths
        assert "/api/webhook" in middleware._public_paths
