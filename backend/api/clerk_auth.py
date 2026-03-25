from __future__ import annotations

import logging
import time
from typing import Any, Dict, Optional

import httpx
import jwt
from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response

from config.settings import get_settings

logger = logging.getLogger(__name__)

# httpx client with connection pooling for free tier (100 max connections)
_httpx_client: Optional[httpx.AsyncClient] = None


def _get_httpx_client() -> httpx.AsyncClient:
    """Get or create httpx async client with connection pooling."""
    global _httpx_client
    if _httpx_client is None:
        # Free tier constraint: 100 max connections
        limits = httpx.Limits(max_connections=100, max_keepalive_connections=20)
        _httpx_client = httpx.AsyncClient(
            limits=limits,
            timeout=httpx.Timeout(10.0, connect=5.0),
        )
    return _httpx_client


class ClerkAuthMiddleware(BaseHTTPMiddleware):
    """Middleware to validate Clerk JWT tokens (Bearer tokens) in the Authorization header."""

    def __init__(self, app, public_paths: Optional[list[str]] = None):
        super().__init__(app)
        self.settings = get_settings()
        self.public_paths = public_paths or [
            "/health",
            "/docs",
            "/openapi.json",
            "/redoc",
        ]
        self.jwks: Dict[str, Any] = {}
        self.last_jwks_fetch = 0
        self.jwks_url = f"https://{self._get_clerk_domain()}/.well-known/jwks.json"

    def _get_clerk_domain(self) -> str:
        # Extract domain from publishable key or use env var
        # Priority: Env var > Derived from key > Default
        domain = self.settings.clerk_frontend_api

        # SANITIZATION: Remove protocol if present to prevent "https://https://..."
        if domain:
            domain = (
                domain.replace("https://", "").replace("http://", "").strip().strip("/")
            )

        if not domain and self.settings.clerk_publishable_key:
            # Derivation: pk_test_Y2xlcmsuYXBwLmNvbSQ -> base64 decode -> clerk.app.com
            # For now, we'll try to find it in the settings or provide a clearer error
            pass
        return (
            domain or "sweet-aardvark-1.clerk.accounts.dev"
        )  # Use the dev domain from your screenshot as fallback

    async def _get_jwks(self):
        """Fetch JWKS from Clerk with 24-hour TTL caching.

        Uses httpx.AsyncClient with connection pooling for free tier compliance.
        Cache TTL: 24 hours (86400 seconds) to reduce API calls.
        """
        # Cache JWKS for 24 hours (free tier optimization)
        CACHE_TTL = 86400  # 24 hours in seconds
        if not self.jwks or (time.time() - self.last_jwks_fetch > CACHE_TTL):
            try:
                client = _get_httpx_client()
                response = await client.get(self.jwks_url)
                response.raise_for_status()
                self.jwks = response.json()
                self.last_jwks_fetch = time.time()
                logger.info("Successfully fetched Clerk JWKS (24h cache)")
            except Exception as e:
                logger.error(f"Failed to fetch Clerk JWKS: {e}")
                # Don't update cache on error - allow retry on next request
        return self.jwks

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        # 0. Skip OPTIONS requests (CORS Preflight)
        if request.method == "OPTIONS":
            return await call_next(request)

        # 1. Skip public paths (2026 Sandbox Strictness: Exact match or explicit wildcard)
        # Note: 2026 best practice prefers router-level dependency injection over middleware path lists.
        # As a fix, we are switching from `startswith` to exact-match to prevent auth bypass.
        req_path = request.url.path
        is_public = req_path in self.public_paths or any(
            req_path.startswith(p.rstrip("*"))
            for p in self.public_paths if p.endswith("*")
        )
        if is_public:
            return await call_next(request)

        # 1.5 Test Authentication (ONLY allowed in non-production environments with valid test token)
        import os
        import hmac
        import secrets

        app_env = os.getenv("APP_ENV", "development").lower()
        test_token = request.headers.get("x-test-token")
        
        # Secure test authentication: requires TEST_MODE=true + valid signed test token
        if os.getenv("TEST_MODE") == "true" and app_env != "production" and test_token:
            # Verify test token using constant-time comparison
            expected_token = os.getenv("TEST_AUTH_TOKEN", "")
            if expected_token and len(expected_token) >= 32:
                if hmac.compare_digest(test_token.encode(), expected_token.encode()):
                    # Log test authentication for audit
                    logger.info("Test authentication successful", extra={
                        "path": request.url.path,
                        "client": request.client.host if request.client else "unknown"
                    })
                    return await call_next(request)
            # Test token invalid - fall through to normal auth
            logger.warning("Invalid test token attempt", extra={
                "path": request.url.path,
                "client": request.client.host if request.client else "unknown"
            })

        # 2. Extract Token
        auth_header = request.headers.get("Authorization")
        if not auth_header or not auth_header.startswith("Bearer "):
            # Fallback to API Key for CLI/Testing ONLY if API_KEY is set in config
            # CRITICAL: Prevent bypass if API_KEY is empty/default
            api_key = request.headers.get("x-api-key")
            if (
                self.settings.api_key
                and len(self.settings.api_key) > 8
                and api_key == self.settings.api_key
            ):
                return await call_next(request)

            return JSONResponse(
                status_code=401,
                content={"error": "Missing or invalid Authorization header"},
            )

        token = auth_header[7:]

        # 3. Validate Token
        try:
            jwks = await self._get_jwks()
            unverified_header = jwt.get_unverified_header(token)
            kid = unverified_header.get("kid")

            # Find the correct key in JWKS
            key_data = next((k for k in jwks.get("keys", []) if k["kid"] == kid), None)
            if not key_data:
                raise Exception("JWK not found")

            public_key = jwt.algorithms.RSAAlgorithm.from_jwk(key_data)

            payload = jwt.decode(
                token,
                public_key,
                algorithms=["RS256"],
            )

            # 3.5 Verify explicit expiration time (defense in depth, PyJWT checks this by default)
            import time

            exp = payload.get("exp")
            if exp and exp < time.time():
                return JSONResponse(status_code=401, content={"error": "Token expired"})

            # 4. Inject sub (user_id) into state
            request.state.user_id = payload.get("sub")

            return await call_next(request)

        except jwt.ExpiredSignatureError:
            return JSONResponse(status_code=401, content={"error": "Token expired"})
        except Exception as e:
            logger.error(f"Clerk Auth Error: {e}")
            return JSONResponse(status_code=401, content={"error": "Invalid token"})
