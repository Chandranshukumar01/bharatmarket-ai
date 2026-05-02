"""Metrics Authentication Middleware

Bearer token authentication for /metrics endpoint to prevent unauthorized access
to system metrics. Used by Prometheus scraping with bearer_token_file configuration.
"""

import structlog
import hmac

logger = structlog.get_logger(__name__)


import json


class MetricsAuthMiddleware:
    """Bearer token authentication for /metrics endpoint.

    2026 Industrial ASGI Implementation: Pure ASGI to avoid BaseHTTPMiddleware overhead.
    """

    def __init__(self, app, secret_token: str):
        self.app = app
        self.secret_token = secret_token

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        path = scope.get("path", "").rstrip("/")
        if path == "/metrics":
            # Extract Authorization header from scope
            auth_header = ""
            for k, v in scope.get("headers", []):
                if k == b"authorization":
                    auth_header = v.decode("latin-1")
                    break

            # Validate Bearer token format
            if not auth_header or not auth_header.startswith("Bearer "):
                logger.warning(
                    "Metrics auth failed: missing or invalid Authorization header",
                    path=path,
                )
                await send(
                    {
                        "type": "http.response.start",
                        "status": 401,
                        "headers": [(b"content-type", b"application/json")],
                    }
                )
                await send(
                    {
                        "type": "http.response.body",
                        "body": json.dumps({"detail": "Unauthorized"}).encode(),
                    }
                )
                return

            # Extract token
            token = auth_header[7:]

            # Constant-time comparison
            if not self._constant_time_compare(token, self.secret_token):
                logger.warning("Metrics auth failed: invalid token", path=path)
                await send(
                    {
                        "type": "http.response.start",
                        "status": 401,
                        "headers": [(b"content-type", b"application/json")],
                    }
                )
                await send(
                    {
                        "type": "http.response.body",
                        "body": json.dumps({"detail": "Unauthorized"}).encode(),
                    }
                )
                return

        await self.app(scope, receive, send)

    def _constant_time_compare(self, a: str, b: str) -> bool:
        if len(a) != len(b):
            return False
        return hmac.compare_digest(a.encode(), b.encode())
