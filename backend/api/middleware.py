from __future__ import annotations

import asyncio
import os
import secrets
import time
from typing import Optional

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from backend.services.clients import get_redis_client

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


def _client_identifier(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    if request.client:
        return request.client.host
    return "unknown"


class APIKeyMiddleware(BaseHTTPMiddleware):
    def __init__(
        self, app, api_key: str, protected_prefixes: Optional[set[str]] = None
    ):
        super().__init__(app)
        self.api_key = (api_key or "").strip()
        self.protected_prefixes = protected_prefixes or {"/api/"}

    async def dispatch(self, request: Request, call_next):
        if not self.api_key:
            return await call_next(request)

        path = request.url.path
        if not any(path.startswith(prefix) for prefix in self.protected_prefixes):
            return await call_next(request)

        provided = request.headers.get("x-api-key") or request.headers.get(
            "authorization"
        )
        if provided and provided.lower().startswith("bearer "):
            provided = provided[7:]

        if not secrets.compare_digest(provided, self.api_key):
            return JSONResponse(status_code=401, content={"error": "Unauthorized"})

        return await call_next(request)


class BodySizeLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, max_body_bytes: int = 1024 * 1024):
        super().__init__(app)
        self.max_body_bytes = int(max_body_bytes)

    async def dispatch(self, request: Request, call_next):
        if request.method == "OPTIONS":
            return await call_next(request)

        if self.max_body_bytes <= 0:
            return await call_next(request)

        content_length = request.headers.get("content-length")
        if content_length:
            try:
                if int(content_length) > self.max_body_bytes:
                    return JSONResponse(
                        status_code=413, content={"error": "Request body too large"}
                    )
            except Exception as e:
                import logging

                logging.getLogger(__name__).debug(f"Content-Length parsing failed: {e}")

        try:
            body = await request.body()
        except Exception:
            body = b""
        if body and len(body) > self.max_body_bytes:
            return JSONResponse(
                status_code=413, content={"error": "Request body too large"}
            )

        try:
            request._body = body
        except Exception as e:
            import logging

            logging.getLogger(__name__).warning(f"Failed to restore request body: {e}")

        return await call_next(request)


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(
        self,
        app,
        max_requests: int,
        window_seconds: int,
        protected_prefixes: Optional[set[str]] = None,
    ):
        super().__init__(app)
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.protected_prefixes = protected_prefixes or {"/api/"}
        self._lock = asyncio.Lock()
        self._memory: dict[str, tuple[int, float]] = {}

    async def dispatch(self, request: Request, call_next):
        if request.method == "OPTIONS":
            return await call_next(request)

        if self.max_requests <= 0 or self.window_seconds <= 0:
            return await call_next(request)

        path = request.url.path
        if not any(path.startswith(prefix) for prefix in self.protected_prefixes):
            return await call_next(request)

        identifier = request.headers.get("x-api-key") or _client_identifier(request)
        window_id = int(time.time() // self.window_seconds)

        client = get_redis_client()
        if client:
            key = f"rate:{identifier}:{window_id}"
            try:
                count = client.incr(key)
                client.expire(key, self.window_seconds)
                if count > self.max_requests:
                    return JSONResponse(
                        status_code=429,
                        content={"error": "Rate limit exceeded"},
                        headers={"Retry-After": str(self.window_seconds)},
                    )
            except Exception as e:
                import logging

                logging.getLogger(__name__).debug(
                    f"Redis rate limit check failed, falling back to memory: {e}"
                )
            return await call_next(request)

        async with self._lock:
            count, start = self._memory.get(identifier, (0, time.time()))
            now = time.time()
            if now - start >= self.window_seconds:
                count = 0
                start = now
            count += 1
            self._memory[identifier] = (count, start)

        if count > self.max_requests:
            return JSONResponse(
                status_code=429,
                content={"error": "Rate limit exceeded"},
                headers={"Retry-After": str(self.window_seconds)},
            )

        return await call_next(request)
