"""API Middleware exports for BharatMarket AI.

Provides security, caching, and monitoring middleware.
"""

from backend.api.middleware.body_buffer import BodyBufferMiddleware
from backend.api.middleware.cache_control import (
    APIKeyMiddleware,
    BodySizeLimitMiddleware,
    RateLimitMiddleware,
    CloudflareCacheControlMiddleware,
    SecurityHeadersMiddleware,
    _client_identifier_asgi,
)
from backend.api.middleware.security import (
    SecurityHeadersMiddleware as SecurityHeadersBaseHTTPMiddleware,
    AdversarialShieldMiddleware,
    SemanticFirewallMiddleware,
)
from backend.api.middleware.metrics_auth import MetricsAuthMiddleware
from backend.api.middleware.task_manager import TaskManagerMiddleware

# Consolidated middleware (2026 optimized)
from backend.api.middleware.consolidated.cloudflare_2026 import Cloudflare2026Middleware
from backend.api.middleware.consolidated.audit_logging import AuditLogMiddleware

__all__ = [
    "BodyBufferMiddleware",
    "APIKeyMiddleware",
    "BodySizeLimitMiddleware",
    "RateLimitMiddleware",
    "CloudflareCacheControlMiddleware",
    "SecurityHeadersMiddleware",
    "AdversarialShieldMiddleware",
    "SemanticFirewallMiddleware",
    "MetricsAuthMiddleware",
    "TaskManagerMiddleware",
    "Cloudflare2026Middleware",
    "AuditLogMiddleware",
]
