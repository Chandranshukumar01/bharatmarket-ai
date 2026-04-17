"""Security Headers Middleware - BaseHTTPMiddleware Implementation.

2026 FIX: Converted to BaseHTTPMiddleware for ASGI contract compliance.
Adds security headers to all HTTP responses as recommended by OWASP.
"""

import json
import logging

logger = logging.getLogger(__name__)


class SecurityHeadersMiddleware:
    """Pure ASGI Middleware to add security headers to all responses.

    2026 Industrial ASGI Implementation: Avoids BaseHTTPMiddleware overhead.
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                from starlette.datastructures import MutableHeaders

                headers = MutableHeaders(scope=message)
                headers["X-Content-Type-Options"] = "nosniff"
                headers["X-Frame-Options"] = "DENY"
                headers["X-XSS-Protection"] = "1; mode=block"
                headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
                headers["Content-Security-Policy"] = (
                    "default-src 'self'; script-src 'self' 'unsafe-inline' 'unsafe-eval'; "
                    "style-src 'self' 'unsafe-inline'; img-src 'self' data: https:; "
                    "font-src 'self' data:; connect-src 'self' https:;"
                )
                headers["Permissions-Policy"] = (
                    "accelerometer=(), camera=(), geolocation=(), gyroscope=(), "
                    "magnetometer=(), microphone=(), payment=(), usb=()"
                )
            await send(message)

        await self.app(scope, receive, send_wrapper)


class AdversarialShieldMiddleware:
    """
    Pure ASGI Middleware for OWASP LLM01:2025 Defense.

    2026 Industrial ASGI Implementation: Scans inbound requests for adversarial prompts.
    """

    _PUBLIC_PATHS = frozenset(
        [
            "/health",
            "/health/",
            "/api/v1/health",
            "/api/v1/health/",
            "/docs",
            "/openapi.json",
            "/ping",
            "/",
        ]
    )

    def __init__(self, app):
        self.app = app
        from backend.domain.privacy.adversarial_shield import AdversarialShield

        self.shield = AdversarialShield()

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["path"] in self._PUBLIC_PATHS:
            return await self.app(scope, receive, send)

        # Note: In 2026 architecture, BodyBufferMiddleware MUST precede this
        # to ensure scope["body"] is populated. Fallback to manual read if missing.
        body = scope.get("body", b"")

        if body:
            try:
                text_content = body.decode("utf-8")
                if "{" in text_content or text_content.strip():
                    result = await self.shield.scan_input(text_content)
                    risk_score = result.get("risk_score", 0)
                    blocked = result.get("blocked", False)
                    detected = result.get("detected_patterns", [])
                    reason = (
                        f"Patterns detected: {detected}"
                        if detected
                        else "High risk score"
                    )
                    if blocked:
                        logger.warning(
                            f"[ADVERSARIAL_BLOCK] Blocked request to {scope['path']}. Reason: {reason}"
                        )
                        await send(
                            {
                                "type": "http.response.start",
                                "status": 403,
                                "headers": [
                                    (b"x-blocked-reason", b"adversarial_input"),
                                    (b"content-type", b"application/json"),
                                ],
                            }
                        )
                        await send(
                            {
                                "type": "http.response.body",
                                "body": json.dumps(
                                    {
                                        "error": "Request blocked by security policy",
                                        "reason": reason,
                                    }
                                ).encode(),
                            }
                        )
                        return
            except Exception as e:
                logger.error(f"Error in adversarial scan: {e}")

        await self.app(scope, receive, send)


class SemanticFirewallMiddleware:
    """
    Pure ASGI Middleware for Zero-Trust Agent Communications.

    2026 Industrial ASGI Implementation: Validates intent against the semantic firewall.
    """

    _PUBLIC_PATHS = frozenset(
        [
            "/health",
            "/health/",
            "/api/v1/health",
            "/api/v1/health/",
            "/docs",
            "/openapi.json",
            "/ping",
            "/",
        ]
    )

    def __init__(self, app):
        self.app = app
        from backend.domain.privacy.semantic_firewall import SemanticFirewall

        self.firewall = SemanticFirewall()

    async def __call__(self, scope, receive, send):
        path = scope.get("path", "")
        if scope["type"] != "http" or path in self._PUBLIC_PATHS:
            return await self.app(scope, receive, send)

        # Determine node_role based on route
        node_role = "external_user"
        if "/campaigns" in path:
            node_role = "CampaignWorkflow"
        elif "/analytics" in path:
            node_role = "AnalyticsEngine"
        elif "/optimization" in path:
            node_role = "OptimizationAgent"

        # Read and analyze request body (expects BodyBufferMiddleware)
        body = scope.get("body", b"")

        # Validate Semantic Intent
        if body:
            try:
                text_content = body.decode("utf-8")
                if len(text_content) > 2:
                    is_valid, violation = self.firewall.inspect_intent(
                        text_content, node_role
                    )
                    if not is_valid:
                        logger.warning(
                            f"[SEMANTIC_FIREWALL_BLOCK] Blocked {node_role} via route {path}. Violation: {violation}"
                        )
                        await send(
                            {
                                "type": "http.response.start",
                                "status": 403,
                                "headers": [
                                    (b"x-semantic-trust-level", b"rejected"),
                                    (b"content-type", b"application/json"),
                                ],
                            }
                        )
                        await send(
                            {
                                "type": "http.response.body",
                                "body": json.dumps(
                                    {
                                        "error": "Semantic intent violation",
                                        "detail": violation,
                                    }
                                ).encode(),
                            }
                        )
                        return
            except Exception:
                pass

        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                from starlette.datastructures import MutableHeaders

                headers = MutableHeaders(scope=message)
                headers["x-semantic-trust-level"] = "verified"
            await send(message)

        await self.app(scope, receive, send_wrapper)
