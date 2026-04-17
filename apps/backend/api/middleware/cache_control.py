from __future__ import annotations

import logging
import os
import secrets
import time
from typing import Optional

from starlette.datastructures import MutableHeaders
from fastapi import HTTPException

from backend.core.clients import get_redis_client

# Sensitive fields that should be redacted from logs
SENSITIVE_FIELDS = {
    "password",
    "token",
    "api_key",
    "secret",
    "credit_card",
    "ssn",
    "authorization",
}
SENSITIVE_HEADERS = {"authorization", "x-api-key", "cookie"}

logger = logging.getLogger(__name__)


def _client_identifier_asgi(scope) -> str:
    for k, v in scope.get("headers", []):
        if k == b"x-forwarded-for":
            return v.decode("latin-1").split(",")[0].strip()
    client = scope.get("client")
    if client:
        return client[0]
    return "unknown"


class APIKeyMiddleware:
    """
    2026 ASGI Rewrite: Bypassed BaseHTTPMiddleware.
    """

    def __init__(
        self, app, api_key: str, protected_prefixes: Optional[set[str]] = None
    ):
        self.app = app
        self.api_key = (api_key or "").strip()
        self.protected_prefixes = protected_prefixes or {"/api/"}

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        # 2026 Best Practice: TEST_MODE bypass for integration tests
        if os.environ.get("TEST_MODE", "").lower() == "true":
            return await self.app(scope, receive, send)

        if not self.api_key:
            return await self.app(scope, receive, send)

        path = scope.get("path", "")
        if not any(path.startswith(prefix) for prefix in self.protected_prefixes):
            return await self.app(scope, receive, send)

        provided = None
        for k, v in scope.get("headers", []):
            if k == b"x-api-key" or k == b"authorization":
                val = v.decode("latin-1")
                if k == b"authorization" and val.lower().startswith("bearer "):
                    provided = val[7:]
                else:
                    provided = val
                break

        if not provided or not secrets.compare_digest(provided, self.api_key):
            body = b'{"error": "Unauthorized"}'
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

        return await self.app(scope, receive, send)


class BodySizeLimitMiddleware:
    """
    2026 ASGI Rewrite: Pure ASGI stream interception.
    """

    def __init__(self, app, max_body_bytes: int = 1024 * 1024):
        self.app = app
        self.max_body_bytes = int(max_body_bytes)

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        if scope.get("method") == "OPTIONS":
            return await self.app(scope, receive, send)

        if self.max_body_bytes <= 0:
            return await self.app(scope, receive, send)

        for k, v in scope.get("headers", []):
            if k == b"content-length":
                try:
                    if int(v) > self.max_body_bytes:
                        body = b'{"error": "Request body too large"}'
                        await send(
                            {
                                "type": "http.response.start",
                                "status": 413,
                                "headers": [
                                    (b"content-type", b"application/json"),
                                    (b"content-length", str(len(body)).encode("utf-8")),
                                ],
                            }
                        )
                        await send({"type": "http.response.body", "body": body})
                        return
                except ValueError:
                    pass
                break

        # Override receive to enforce limit while streaming (zero allocation)
        bytes_read = 0

        async def limited_receive():
            nonlocal bytes_read
            message = await receive()
            if message["type"] == "http.request":
                bytes_read += len(message.get("body", b""))
                if bytes_read > self.max_body_bytes:
                    raise HTTPException(
                        status_code=413, detail="Request body too large"
                    )
            return message

        return await self.app(scope, limited_receive, send)


class RateLimitMiddleware:
    """
    2026 ASGI Rewrite: Bypassed BaseHTTPMiddleware and eliminated asyncio.Lock() serialization block.
    """

    def __init__(
        self,
        app,
        max_requests: int,
        window_seconds: int,
        protected_prefixes: Optional[set[str]] = None,
    ):
        self.app = app
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.protected_prefixes = protected_prefixes or {"/api/"}
        # 2026 FIX: Removed asyncio.Lock() which serialized the entire event loop when fallback was triggered
        self._memory: dict[str, tuple[int, float]] = {}

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        if (
            scope.get("method") == "OPTIONS"
            or self.max_requests <= 0
            or self.window_seconds <= 0
        ):
            return await self.app(scope, receive, send)

        # 2026 Best Practice: TEST_MODE bypass for integration/load tests
        if os.environ.get("TEST_MODE", "").lower() == "true":
            return await self.app(scope, receive, send)

        path = scope.get("path", "")
        if not any(path.startswith(prefix) for prefix in self.protected_prefixes):
            return await self.app(scope, receive, send)

        api_key = None
        for k, v in scope.get("headers", []):
            if k == b"x-api-key":
                api_key = v.decode("latin-1")
                break

        identifier = api_key or _client_identifier_asgi(scope)
        window_id = int(time.time() // self.window_seconds)

        client = get_redis_client()
        if client:
            key = f"rate:{identifier}:{window_id}"
            try:
                # Fast pipelining vs transaction block
                count = await client.incr(key)
                if count == 1:
                    await client.expire(key, self.window_seconds)

                if count > self.max_requests:
                    body = b'{"error": "Rate limit exceeded"}'
                    await send(
                        {
                            "type": "http.response.start",
                            "status": 429,
                            "headers": [
                                (b"content-type", b"application/json"),
                                (b"content-length", str(len(body)).encode("utf-8")),
                                (
                                    b"retry-after",
                                    str(self.window_seconds).encode("utf-8"),
                                ),
                            ],
                        }
                    )
                    await send({"type": "http.response.body", "body": body})
                    return
                # Redis check passed
                return await self.app(scope, receive, send)
            except Exception as e:
                logger.warning(
                    f"Redis rate limit unavailable, using in-memory fallback: {e}"
                )

        # In-memory fallback — lockless and extremely fast
        count, start = self._memory.get(identifier, (0, time.time()))
        now = time.time()
        if now - start >= self.window_seconds:
            count = 0
            start = now
        count += 1
        self._memory[identifier] = (count, start)

        if count > self.max_requests:
            body = b'{"error": "Rate limit exceeded"}'
            await send(
                {
                    "type": "http.response.start",
                    "status": 429,
                    "headers": [
                        (b"content-type", b"application/json"),
                        (b"content-length", str(len(body)).encode("utf-8")),
                        (b"retry-after", str(self.window_seconds).encode("utf-8")),
                    ],
                }
            )
            await send({"type": "http.response.body", "body": body})
            return

        return await self.app(scope, receive, send)


class CloudflareCacheControlMiddleware:
    """
    2026 ASGI Rewrite: Replaced BaseHTTPMiddleware with pure ASGI implementation.
    """

    def __init__(self, app):
        self.app = app

    NEVER_CACHE_PATTERNS = [
        "/webhooks/",
        "/campaigns/stream",
        "/segments",
        "/attribution",
        "/analytics",
        "/optimization",
        "/privacy",
        "/evaluation",
        "/admin",
        "/api/v1/campaigns",
        "/api/v1/emails",
        "/api/v1/pdf",
        "/developer",
        "/competitive",
        "/prompt-analytics",
    ]

    STATIC_PATTERNS = [
        "/_next/static/",
        "/static/",
    ]

    CACHEABLE_PUBLIC_GET = [
        "/api/v1/predictions",
        "/api/v1/forecasting",
    ]

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        path = scope.get("path", "").lower()
        method = scope.get("method", "")

        has_auth = any(k == b"authorization" for k, v in scope.get("headers", []))

        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                # Check if cache-control already exists
                headers_dict = {k: v for k, v in message.get("headers", [])}
                if b"cache-control" not in headers_dict:
                    headers = MutableHeaders(scope=message)

                    if any(path.startswith(p) for p in self.STATIC_PATTERNS):
                        headers.append(
                            "Cache-Control", "public, s-maxage=31536000, max-age=86400"
                        )
                        headers.append("CDN-Cache-Control", "max-age=31536000")
                    elif "/webhooks/" in path:
                        headers.append(
                            "Cache-Control",
                            "no-store, no-cache, must-revalidate, proxy-revalidate",
                        )
                        headers.append("Pragma", "no-cache")
                        headers.append("Expires", "0")
                    elif "/campaigns/stream" in path:
                        headers.append(
                            "Cache-Control", "no-store, no-cache, must-revalidate"
                        )
                        headers.append("X-Accel-Buffering", "no")
                    elif has_auth:
                        headers.append("Cache-Control", "no-store, no-cache, private")
                    elif method in ("POST", "PUT", "DELETE", "PATCH"):
                        headers.append("Cache-Control", "no-store, no-cache")
                    elif any(path.startswith(p) for p in self.NEVER_CACHE_PATTERNS):
                        headers.append("Cache-Control", "no-store, no-cache, private")
                    elif method == "GET" and any(
                        path.startswith(p) for p in self.CACHEABLE_PUBLIC_GET
                    ):
                        headers.append(
                            "Cache-Control", "public, s-maxage=3600, max-age=3600"
                        )
                    else:
                        headers.append("Cache-Control", "no-store, no-cache")
            await send(message)

        return await self.app(scope, receive, send_wrapper)


class SecurityHeadersMiddleware:
    """
    2026 Security Hardening: Add comprehensive security headers to all responses.
    Pure ASGI implementation for maximum performance.
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)

                # Security headers
                headers["X-Content-Type-Options"] = "nosniff"
                headers["X-Frame-Options"] = "DENY"
                headers["X-XSS-Protection"] = "1; mode=block"
                headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
                headers["Permissions-Policy"] = (
                    "camera=(), microphone=(), geolocation=(), payment=()"
                )
                headers["X-DNS-Prefetch-Control"] = "on"

                # Remove server fingerprinting headers
                if "server" in headers:
                    del headers["server"]
                if "x-powered-by" in headers:
                    del headers["x-powered-by"]

            await send(message)

        return await self.app(scope, receive, send_wrapper)
