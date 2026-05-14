"""ASGI Body Buffer Middleware.

2026 Industry Standard: Centralized body buffering to prevent ASGI contract violations.
Ensures only ONE middleware consumes `receive()`, all others use cached body from scope.
"""

from collections.abc import Awaitable, Callable


class BodyBufferMiddleware:
    """
    Pure ASGI middleware that buffers the request body and stores it in scope.

    CRITICAL: This must be the FIRST middleware in the stack that touches the body.
    All downstream middlewares must access body via:
        - scope["body"] (bytes, synchronous)
        - await request.body() (if using BaseHTTPMiddleware)

    2026 Best Practice: Prevents "Unexpected message received: http.request" errors
    caused by multiple middlewares competing to consume the receive() channel.

    ASGI Contract: The receive() channel is stateful and consumable only once.
    This middleware provides a replayable cached_receive for downstream consumers.
    """

    def __init__(self, app, max_body_bytes: int = 10 * 1024 * 1024):
        self.app = app
        self.max_body_bytes = max_body_bytes

    async def __call__(
        self,
        scope: dict,
        receive: Callable[[], Awaitable[dict]],
        send: Callable[[dict], Awaitable[None]],
    ):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        # Bypass body buffering for health checks and streaming endpoints
        path = scope.get("path", "")
        if (
            path.startswith("/health")
            or path.startswith("/api/v1/health")
            or path == "/api/v1/campaigns/stream"
            or path == "/api/v1/campaigns/generate/stream"
        ):
            return await self.app(scope, receive, send)

        # Buffer the entire body
        body_chunks = []
        more_body = True

        while more_body:
            message = await receive()
            body_chunks.append(message.get("body", b""))
            more_body = message.get("more_body", False)

        full_body = b"".join(body_chunks)

        # Store in scope for synchronous access by downstream middlewares
        scope["body"] = full_body

        # 2026 FIX: Return full body on every call (matches Starlette Request.body() caching)
        # This prevents BaseHTTPMiddleware's _CachedRequest from getting confused
        async def cached_receive():
            return {
                "type": "http.request",
                "body": full_body,
                "more_body": False,
            }

        await self.app(scope, cached_receive, send)
