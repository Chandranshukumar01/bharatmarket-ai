from __future__ import annotations

import hmac
import logging
import os
import time
from typing import Any

import httpx
import jwt
import structlog
from backend.core.config.settings import get_settings

logger = logging.getLogger(__name__)

# 2026 FIX: O(1) public path lookup using frozenset (was O(n) linear search)
_PUBLIC_PATHS_SET = frozenset(
    [
        "/",
        "/health",
        "/health/",
        "/health/live",
        "/health/ready",
        "/api/v1/health/ready",
        "/api/v1/health",
        "/api/v1/health/",
        "/docs",
        "/openapi.json",
        "/redoc",
        "/api/v1/public",
        "/ping",
        "/ping/",
    ]
)


class ClerkAuthMiddleware:
    """Middleware to validate Clerk JWT tokens (Bearer tokens) in the Authorization header.

    2026 ASGI Rewrite: Bypasses BaseHTTPMiddleware for maximum throughput.
    """

    def __init__(self, app, public_paths: list[str] | None = None):
        self.app = app
        self.settings = get_settings()
        if public_paths:
            self._public_paths = _PUBLIC_PATHS_SET | frozenset(public_paths)
        else:
            self._public_paths = _PUBLIC_PATHS_SET
        self.jwks: dict[str, Any] = {}
        self.last_jwks_fetch = 0
        self.jwks_url = f"https://{self._get_clerk_domain()}/.well-known/jwks.json"

    def _get_clerk_domain(self) -> str:
        """Resolve Clerk domain from environment configuration.

        Priority: CLERK_FRONTEND_API env var > Derived from CLERK_PUBLISHABLE_KEY.
        Fails fast if neither is available to prevent silent misrouting.
        """
        import base64

        # 1. Explicit domain from env var (highest priority)
        domain = self.settings.clerk_frontend_api

        # SANITIZATION: Remove protocol if present to prevent "https://https://..."
        if domain:
            domain = domain.replace("https://", "").replace("http://", "").strip().strip("/")

        # 2. Derive domain from publishable key via base64 decode
        if not domain and self.settings.clerk_publishable_key:
            try:
                pk = self.settings.clerk_publishable_key
                # Strip pk_test_ or pk_live_ prefix
                raw = pk.replace("pk_test_", "").replace("pk_live_", "")
                # Add base64 padding
                padded = raw + "=" * (4 - len(raw) % 4)
                decoded = base64.b64decode(padded).decode("utf-8").rstrip("$")
                if decoded and ".clerk." in decoded:
                    domain = decoded
                    logger.info(f"Derived Clerk domain from publishable key: {domain}")
            except Exception as e:
                logger.warning(f"Failed to derive Clerk domain from publishable key: {e}")

        # 3. Fail fast if no domain could be resolved
        if not domain:
            raise RuntimeError(
                "Clerk domain not configured. Set CLERK_FRONTEND_API or "
                "CLERK_PUBLISHABLE_KEY environment variable. "
                "Refusing to use a hardcoded fallback to prevent auth misrouting."
            )

        return domain

    async def _fetch_jwks(self) -> dict[str, Any]:
        """Fetch JWKS from Clerk with caching (24h TTL)."""
        cache_ttl = 86400  # 24 hours in seconds
        if not self.jwks or (time.time() - self.last_jwks_fetch > cache_ttl):
            try:
                # 2026 FIX: Create standalone client instead of relying on app.state
                async with httpx.AsyncClient(timeout=httpx.Timeout(10.0, connect=5.0)) as client:
                    response = await client.get(self.jwks_url)
                    response.raise_for_status()
                    self.jwks = response.json()
                    self.last_jwks_fetch = time.time()
                    logger.info("Successfully fetched Clerk JWKS (24h cache)")
            except Exception as e:
                logger.error(f"Failed to fetch Clerk JWKS: {e}")
        return self.jwks

    _get_jwks = _fetch_jwks

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        # 0. Skip OPTIONS requests (CORS Preflight)
        if scope.get("method") == "OPTIONS":
            return await self.app(scope, receive, send)

        # 2026 Best Practice: TEST_MODE bypass for integration tests
        if (
            os.getenv("TEST_MODE", "").lower() == "true"
            and os.getenv("MOCK_AUTH", "").lower() == "true"
        ):
            # 2026 FIX: Consistent user_id across all integration tests
            scope.setdefault("state", {})["user_id"] = "user_123"
            return await self.app(scope, receive, send)

        # 1. Skip public paths (O(1) lookup using frozenset)
        req_path = scope.get("path", "")
        if req_path in self._public_paths:
            return await self.app(scope, receive, send)

        # 1.5 Test Authentication

        app_env = os.getenv("APP_ENV", "development").lower()
        test_token = None
        auth_header = None
        api_key = None

        # Fast header extraction
        for k, v in scope.get("headers", []):
            if k == b"x-test-token":
                test_token = v.decode("latin-1")
            elif k == b"authorization":
                auth_header = v.decode("latin-1")
            elif k == b"x-auth-token":
                # Fallback header for proxies that strip Authorization
                auth_header = v.decode("latin-1")
            elif k == b"x-api-key":
                api_key = v.decode("latin-1")

        # Secure test authentication: requires TEST_MODE=true + valid test token
        if os.getenv("TEST_MODE") == "true" and app_env != "production" and test_token:
            expected_token = os.getenv("TEST_AUTH_TOKEN", "")
            if expected_token and len(expected_token) >= 32:
                if hmac.compare_digest(test_token.encode(), expected_token.encode()):
                    # Inject test user_id into state (matches test expectations)
                    scope.setdefault("state", {})["user_id"] = "user_123"
                    return await self.app(scope, receive, send)
                else:
                    structlog.get_logger(__name__).warning(
                        "Test token mismatch",
                        got=test_token[:5] + "...",
                        expected=expected_token[:5] + "...",
                    )
            else:
                structlog.get_logger(__name__).warning(
                    "TEST_AUTH_TOKEN not set or too short", len=len(expected_token)
                )
        elif test_token:
            structlog.get_logger(__name__).warning(
                "Test token provided but conditions not met",
                test_mode=os.getenv("TEST_MODE"),
                app_env=app_env,
            )

        # 2. Extract Token
        if not auth_header or not auth_header.startswith("Bearer "):
            # Fallback to API Key for CLI/Testing
            if (
                self.settings.api_key
                and len(self.settings.api_key) > 8
                and api_key == self.settings.api_key
            ):
                return await self.app(scope, receive, send)

            body = b'{"error": "Missing or invalid Authorization header"}'
            await send(
                {
                    "type": "http.response.start",
                    "status": 401,
                    "headers": [
                        (b"content-type", b"application/json"),
                        (b"content-length", str(len(body)).encode("utf-8")),
                    ],
                }
            )
            await send({"type": "http.response.body", "body": body})
            return

        token = auth_header[7:]

        # 3. Validate Token
        try:
            jwks = await self._get_jwks()
            unverified_header = jwt.get_unverified_header(token)
            kid = unverified_header.get("kid")

            key_data = next((k for k in jwks.get("keys", []) if k["kid"] == kid), None)
            if not key_data:
                raise Exception("JWK not found")

            public_key = jwt.algorithms.RSAAlgorithm.from_jwk(key_data)

            payload = jwt.decode(
                token,
                public_key,
                algorithms=["RS256"],
            )

            # 3.5 Verify explicit expiration time
            exp = payload.get("exp")
            if exp and exp < time.time():
                body = b'{"error": "Token expired"}'
                await send(
                    {
                        "type": "http.response.start",
                        "status": 401,
                        "headers": [
                            (b"content-type", b"application/json"),
                            (b"content-length", str(len(body)).encode("utf-8")),
                        ],
                    }
                )
                await send({"type": "http.response.body", "body": body})
                return

            # 4. Inject sub (user_id) into state
            # Pure ASGI state mutation - surfaces to FastAPI via Request.state
            scope.setdefault("state", {})["user_id"] = payload.get("sub")

            return await self.app(scope, receive, send)

        except jwt.ExpiredSignatureError:
            body = b'{"error": "Token expired"}'
            await send(
                {
                    "type": "http.response.start",
                    "status": 401,
                    "headers": [
                        (b"content-type", b"application/json"),
                        (b"content-length", str(len(body)).encode("utf-8")),
                    ],
                }
            )
            await send({"type": "http.response.body", "body": body})
            return
        except Exception as e:
            logger.error(f"Clerk Auth Error: {e}")
            body = b'{"error": "Invalid token"}'
            await send(
                {
                    "type": "http.response.start",
                    "status": 401,
                    "headers": [
                        (b"content-type", b"application/json"),
                        (b"content-length", str(len(body)).encode("utf-8")),
                    ],
                }
            )
            await send({"type": "http.response.body", "body": body})
            return
