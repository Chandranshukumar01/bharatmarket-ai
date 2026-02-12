from __future__ import annotations

import logging
import time
from typing import Any, Dict, Optional

import anyio
import jwt
import requests
from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response

from config.settings import get_settings

logger = logging.getLogger(__name__)


class ClerkAuthMiddleware(BaseHTTPMiddleware):
    """Middleware to validate Clerk JWT tokens (Bearer tokens) in the Authorization header."""

    def __init__(self, app, public_paths: Optional[list[str]] = None):
        super().__init__(app)
        self.settings = get_settings()
        self.public_paths = public_paths or [
            "/",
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
        # Cache JWKS for 1 hour
        if not self.jwks or (time.time() - self.last_jwks_fetch > 3600):
            try:

                def fetch():
                    return requests.get(self.jwks_url, timeout=10).json()

                self.jwks = await anyio.to_thread.run_sync(fetch)
                self.last_jwks_fetch = time.time()
                logger.info("Successfully fetched Clerk JWKS")
            except Exception as e:
                logger.error(f"Failed to fetch Clerk JWKS: {e}")
        return self.jwks

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        # 0. Skip OPTIONS requests (CORS Preflight)
        if request.method == "OPTIONS":
            return await call_next(request)

        # 1. Skip public paths
        if any(request.url.path.startswith(p) for p in self.public_paths):
            return await call_next(request)

        # 1.5 Test Bypass (ONLY allowed in non-production environments)
        import os

        app_env = os.getenv("APP_ENV", "development").lower()
        if os.getenv("TEST_MODE") == "true" and app_env != "production":
            return await call_next(request)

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
