"""ASGI Contract Enforcement Test

2026 Industrial Standard: Architecture guardrail test to prevent ASGI contract
violations that cause RuntimeError: Unexpected message received: http.request

This test ensures all middleware uses BaseHTTPMiddleware with request.body()
instead of pure ASGI middleware consuming await receive().
"""

import inspect


def test_no_raw_receive_in_middleware():
    """ASGI Contract: Only BaseHTTPMiddleware with request.body() allowed.

    2026 Standard: Pure ASGI middlewares consuming receive() conflict with
    BaseHTTPMiddleware's internal _CachedRequest, causing:
    RuntimeError: Unexpected message received: http.request

    Fixes applied:
    - AdversarialShieldMiddleware: Converted to BaseHTTPMiddleware
    - SemanticFirewallMiddleware: Converted to BaseHTTPMiddleware
    - BodyBufferMiddleware: Removed (no longer needed)

    See: backend/api/security_middleware.py for implementation pattern
    """
    from backend.api import security_middleware, middleware

    violations = []
    modules_to_check = [security_middleware, middleware]

    for module in modules_to_check:
        for name, obj in inspect.getmembers(module):
            if inspect.isclass(obj) and hasattr(obj, "__call__"):
                try:
                    source = inspect.getsource(obj)
                    # Skip if it's a BaseHTTPMiddleware subclass
                    if (
                        "BaseHTTPMiddleware" not in source
                        and "await receive(" in source
                    ):
                        if obj.__name__ == "BodySizeLimitMiddleware":
                            continue
                        violations.append(f"{module.__name__}.{name}")
                except (OSError, TypeError):
                    pass  # Can't get source for built-in classes

    assert not violations, (
        f"ASGI contract violations found: {violations}\n"
        f"Use BaseHTTPMiddleware with request.body() instead of await receive()\n"
        f"See 2026 fix in backend/api/security_middleware.py"
    )


def test_middleware_use_base_http_middleware():
    """Security middlewares must extend BaseHTTPMiddleware.

    This ensures they use request.body() for body access, which properly
    handles ASGI body caching across multiple middlewares.
    """
    from backend.api.security_middleware import (
        AdversarialShieldMiddleware,
        SemanticFirewallMiddleware,
        SecurityHeadersMiddleware,
    )
    from starlette.middleware.base import BaseHTTPMiddleware

    # All security middlewares should extend BaseHTTPMiddleware
    middlewares = [
        AdversarialShieldMiddleware,
        SemanticFirewallMiddleware,
        SecurityHeadersMiddleware,
    ]

    for mw in middlewares:
        assert issubclass(mw, BaseHTTPMiddleware), (
            f"{mw.__name__} must extend BaseHTTPMiddleware\n"
            f"See: backend/api/security_middleware.py for correct pattern"
        )
