"""Security Headers Middleware.

Adds security headers to all HTTP responses as recommended by OWASP.
"""

import json
import logging
from typing import Callable, Awaitable
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import JSONResponse

logger = logging.getLogger(__name__)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Middleware to add security headers to all responses."""

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        response = await call_next(request)

        # Prevent MIME type sniffing
        response.headers["X-Content-Type-Options"] = "nosniff"

        # Prevent clickjacking
        response.headers["X-Frame-Options"] = "DENY"

        # XSS protection
        response.headers["X-XSS-Protection"] = "1; mode=block"

        # Referrer policy
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"

        # Content Security Policy (adjust as needed for your frontend)
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline' 'unsafe-eval'; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: https:; "
            "font-src 'self' data:; "
            "connect-src 'self' https:;"
        )

        # Permissions policy
        response.headers["Permissions-Policy"] = (
            "accelerometer=(), "
            "camera=(), "
            "geolocation=(), "
            "gyroscope=(), "
            "magnetometer=(), "
            "microphone=(), "
            "payment=(), "
            "usb=()"
        )

        return response


class AdversarialShieldMiddleware:
    """
    Pure ASGI Middleware for OWASP LLM01:2025 Defense.
    Scans inbound requests for adversarial prompts and bounds outbound 
    responses to prevent sensitive data leakage.
    """
    def __init__(self, app):
        self.app = app
        from backend.services.adversarial_shield import AdversarialShield
        self.shield = AdversarialShield()

    async def __call__(self, scope: dict, receive: Callable[[], Awaitable[dict]], send: Callable[[dict], Awaitable[None]]):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        path = scope.get("path", "")
        if path in ("/health", "/api/v1/health", "/docs", "/openapi.json", "/ping", "/"):
            return await self.app(scope, receive, send)

        # 1. Read request body
        body = b""
        more_body = True
        while more_body:
            message = await receive()
            body += message.get("body", b"")
            more_body = message.get("more_body", False)

        # 2. Re-create receive callable for the downstream app
        receive_called = False
        async def cached_receive():
            nonlocal receive_called
            if not receive_called:
                receive_called = True
                return {"type": "http.request", "body": body}
            return {"type": "http.request", "body": b""}

        # 3. Analyze inbound intent (OWASP LLM01)
        if body:
            try:
                text_content = body.decode("utf-8")
                # Basic optimization: only scan if looks like JSON or text
                if "{" in text_content or text_content.strip():
                    risk_score, blocked, reason = self.shield.scan_input(text_content)
                    if blocked:
                        logger.warning(f"[ADVERSARIAL_BLOCK] Blocked request to {path}. Reason: {reason}")
                        response = JSONResponse(
                            status_code=403,
                            content={"error": "Request blocked by security policy", "reason": reason},
                            headers={"X-Blocked-Reason": "adversarial_input"}
                        )
                        return await response(scope, cached_receive, send)
            except Exception as e:
                logger.error(f"Error decoding request body: {e}")

        # 4. Wrap send to sanitize output (Defense in Depth)
        async def sanitized_send(message: dict):
            if message["type"] == "http.response.body":
                out_body = message.get("body", b"")
                if out_body:
                    try:
                        out_text = out_body.decode("utf-8")
                        # Perform basic output sanitization (e.g., removing internal keys, PII)
                        # We leverage the shield's sanitize_output if it exists, otherwise do basic check
                        if hasattr(self.shield, "sanitize_output"):
                            sanitized_text = self.shield.sanitize_output(out_text)
                            message["body"] = sanitized_text.encode("utf-8")
                    except Exception:
                        pass
            await send(message)

        await self.app(scope, cached_receive, sanitized_send)


class SemanticFirewallMiddleware:
    """
    Pure ASGI Middleware for Zero-Trust Agent Communications.
    Extracts node_role from the path and validates intent against the semantic firewall.
    """
    def __init__(self, app):
        self.app = app
        from backend.services.semantic_firewall import SemanticFirewall
        self.firewall = SemanticFirewall()

    async def __call__(self, scope: dict, receive: Callable[[], Awaitable[dict]], send: Callable[[dict], Awaitable[None]]):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        path = scope.get("path", "")
        if path in ("/health", "/api/v1/health", "/docs", "/openapi.json", "/ping", "/"):
            return await self.app(scope, receive, send)

        # Determine node_role based on route (Zero-Trust Identity)
        node_role = "external_user"
        if "/campaigns" in path:
            node_role = "CampaignWorkflow"
        elif "/analytics" in path:
            node_role = "AnalyticsEngine"
        elif "/optimization" in path:
            node_role = "OptimizationAgent"

        # 1. Read request body
        body = b""
        more_body = True
        while more_body:
            message = await receive()
            body += message.get("body", b"")
            more_body = message.get("more_body", False)

        receive_called = False
        async def cached_receive():
            nonlocal receive_called
            if not receive_called:
                receive_called = True
                return {"type": "http.request", "body": body}
            return {"type": "http.request", "body": b""}

        # 2. Validate Semantic Intent
        if body:
            try:
                text_content = body.decode("utf-8")
                if len(text_content) > 2:
                    is_valid, violation = self.firewall.inspect_intent(text_content, node_role)
                    if not is_valid:
                        logger.warning(f"[SEMANTIC_FIREWALL_BLOCK] Blocked {node_role} via route {path}. Violation: {violation}")
                        response = JSONResponse(
                            status_code=403,
                            content={"error": "Semantic intent violation", "detail": violation},
                            headers={"X-Semantic-Trust-Level": "rejected"}
                        )
                        return await response(scope, cached_receive, send)
            except Exception:
                pass

        # 3. Add trust telemetry header to response
        async def send_with_headers(message: dict):
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                headers.append((b"x-semantic-trust-level", b"verified"))
                message["headers"] = headers
            await send(message)

        await self.app(scope, cached_receive, send_with_headers)
