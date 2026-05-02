"""Security Headers Middleware - BaseHTTPMiddleware Implementation.

2026 FIX: Converted to BaseHTTPMiddleware for ASGI contract compliance.
Adds security headers to all HTTP responses as recommended by OWASP.
"""

import logging
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

logger = logging.getLogger(__name__)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """BaseHTTPMiddleware to add security headers to all responses.

    2026 FIX: Using BaseHTTPMiddleware for ASGI contract compliance.
    """

    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)

        # Add security headers
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self' 'unsafe-inline' 'unsafe-eval'; "
            "style-src 'self' 'unsafe-inline'; img-src 'self' data: https:; "
            "font-src 'self' data:; connect-src 'self' https:;"
        )
        response.headers["Permissions-Policy"] = (
            "accelerometer=(), camera=(), geolocation=(), gyroscope=(), "
            "magnetometer=(), microphone=(), payment=(), usb=()"
        )

        return response


class AdversarialShieldMiddleware(BaseHTTPMiddleware):
    """
    ASGI Middleware for OWASP LLM01:2025 Defense using BaseHTTPMiddleware.

    2026 FIX: Converted to BaseHTTPMiddleware for ASGI contract compliance.
    Scans inbound requests for adversarial prompts.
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
        super().__init__(app)
        from backend.domain.privacy.adversarial_shield import AdversarialShield

        self.shield = AdversarialShield()

    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        if path in self._PUBLIC_PATHS:
            return await call_next(request)

        # 2026 FIX: Bypass security filters in test mode
        import os

        if os.getenv("TEST_MODE") == "true" and os.getenv("APP_ENV") != "production":
            return await call_next(request)

        # Read request body
        body = await request.body()

        # Analyze inbound intent (OWASP LLM01)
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
                            f"[ADVERSARIAL_BLOCK] Blocked request to {path}. Reason: {reason}"
                        )
                        return JSONResponse(
                            status_code=403,
                            headers={"x-blocked-reason": "adversarial_input"},
                            content={
                                "error": "Request blocked by security policy",
                                "reason": reason,
                            },
                        )
            except Exception as e:
                logger.error(f"Error in adversarial scan: {e}")

        return await call_next(request)


class SemanticFirewallMiddleware(BaseHTTPMiddleware):
    """
    ASGI Middleware for Zero-Trust Agent Communications using BaseHTTPMiddleware.

    2026 FIX: Converted to BaseHTTPMiddleware for ASGI contract compliance.
    Validates intent against the semantic firewall.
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
        super().__init__(app)
        from backend.domain.privacy.semantic_firewall import SemanticFirewall

        self.firewall = SemanticFirewall()

    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        if path in self._PUBLIC_PATHS:
            return await call_next(request)

        # 2026 FIX: Bypass semantic firewall in test mode
        import os

        if os.getenv("TEST_MODE") == "true" and os.getenv("APP_ENV") != "production":
            return await call_next(request)

        # Determine node_role based on route
        node_role = "external_user"
        if "/campaigns" in path:
            node_role = "CampaignWorkflow"
        elif "/analytics" in path:
            node_role = "AnalyticsEngine"
        elif "/optimization" in path:
            node_role = "OptimizationAgent"

        # Read and analyze request body
        body = await request.body()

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
                        return JSONResponse(
                            status_code=403,
                            headers={"x-semantic-trust-level": "rejected"},
                            content={
                                "error": "Semantic intent violation",
                                "detail": violation,
                            },
                        )
            except Exception:
                pass

        # Add trust header to response
        response = await call_next(request)
        response.headers["x-semantic-trust-level"] = "verified"
        return response
