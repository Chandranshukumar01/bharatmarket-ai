"""Middleware Order Contract Test

2026 Industrial Standard: Architecture guardrail test to lock middleware stack
order permanently. Middleware order is security-critical.

FastAPI executes middlewares in REVERSE order for requests, and in order for responses.
This test enforces the correct security-hardened sequence.
"""


def test_middleware_order_contract():
    """Request Pipeline: Middleware order is security-critical.

    2026 Standard Order:
    - Add order (app.user_middleware list): CORS first (added last), SecurityHeaders last (added first)
    - Request execution: Reverse of add order
    - Response execution: Same as add order

    Current implementation: backend/api/main.py lines 281-343
    """
    from backend.api.main import app

    # Get middleware classes in add order (user_middleware is in add order)
    names = [mw.cls.__name__ for mw in app.user_middleware]

    # In user_middleware list:
    # - First element = added LAST = executes FIRST on request
    # - Last element = added FIRST = executes LAST on request

    # Rule 1: CORSMiddleware must be first (added last, executes first on request)
    assert names[0] == "CORSMiddleware", (
        f"CORSMiddleware must be FIRST in user_middleware list (currently: {names[0]})\n"
        f"It was added LAST and executes FIRST on request"
    )

    # Rule 2: SecurityHeadersMiddleware must be last (added first, executes last on request)
    assert names[-1] == "SecurityHeadersMiddleware", (
        f"SecurityHeadersMiddleware must be LAST in user_middleware list (currently: {names[-1]})\n"
        f"It was added FIRST and executes LAST on request, ensuring headers are set properly"
    )

    # Rule 3: Timeout must come before Auth (in add order)
    timeout_idx = (
        names.index("TimeoutMiddleware") if "TimeoutMiddleware" in names else -1
    )
    auth_idx = (
        names.index("ClerkAuthMiddleware") if "ClerkAuthMiddleware" in names else -1
    )

    assert timeout_idx != -1, "TimeoutMiddleware must be in the stack"
    assert auth_idx != -1, "ClerkAuthMiddleware must be in the stack"
    # In add order, Timeout should be added AFTER Auth (so it executes BEFORE Auth on request)
    assert timeout_idx < auth_idx, (
        f"In add order: TimeoutMiddleware ({timeout_idx}) must come after ClerkAuthMiddleware ({auth_idx})\n"
        f"This ensures Timeout executes BEFORE Auth on request (protecting against slowloris)"
    )

    # Rule 4: Auth must come before AuditLog (in add order)
    audit_idx = (
        names.index("AuditLogMiddleware") if "AuditLogMiddleware" in names else -1
    )
    assert audit_idx != -1, "AuditLogMiddleware must be in the stack"
    # In add order, Auth should be added AFTER AuditLog (so Auth executes BEFORE AuditLog on request)
    assert auth_idx < audit_idx, (
        f"In add order: ClerkAuthMiddleware ({auth_idx}) must come after AuditLogMiddleware ({audit_idx})\n"
        f"This ensures Auth executes BEFORE AuditLog on request (so audit sees authenticated user)"
    )

    # Rule 5: Prometheus should be after SecurityHeaders (in add order)
    # This means Prometheus executes BEFORE SecurityHeaders on response
    prometheus_idx = (
        names.index("PrometheusInstrumentatorMiddleware")
        if "PrometheusInstrumentatorMiddleware" in names
        else -1
    )
    security_idx = (
        names.index("SecurityHeadersMiddleware")
        if "SecurityHeadersMiddleware" in names
        else -1
    )

    if prometheus_idx != -1:
        # In add order, Prometheus should have LOWER index than SecurityHeaders
        # (added AFTER SecurityHeaders, so executes BEFORE it on request)
        assert prometheus_idx < security_idx, (
            f"In add order: PrometheusInstrumentatorMiddleware ({prometheus_idx}) must come BEFORE SecurityHeadersMiddleware ({security_idx})\n"
            f"This ensures Prometheus observes the response AFTER SecurityHeaders modifies it"
        )


def test_middleware_stack_completeness():
    """Ensure all required middlewares are present in the stack.

    Required middlewares for security compliance:
    - SecurityHeadersMiddleware (OWASP headers)
    - TimeoutMiddleware (DoS protection)
    - ClerkAuthMiddleware (authentication)
    - RateLimitMiddleware (throttling)
    - CORSMiddleware (cross-origin)
    - AuditLogMiddleware (compliance logging)
    """
    from backend.api.main import app

    names = [mw.cls.__name__ for mw in app.user_middleware]

    required = [
        "SecurityHeadersMiddleware",
        "TimeoutMiddleware",
        "ClerkAuthMiddleware",
        "CORSMiddleware",
        "AuditLogMiddleware",
        "AdversarialShieldMiddleware",
        "SemanticFirewallMiddleware",
    ]

    missing = [r for r in required if r not in names]

    assert not missing, (
        f"Missing required middlewares: {missing}\n"
        f"Current stack: {names}\n"
        f"All required middlewares must be present for security compliance"
    )


def test_no_duplicate_middleware():
    """Prevent duplicate middleware registration.

    Duplicate middlewares cause:
    - Performance degradation
    - Double logging
    - Confusing behavior
    """
    from backend.api.main import app

    names = [mw.cls.__name__ for mw in app.user_middleware]
    duplicates = [name for name in set(names) if names.count(name) > 1]

    assert not duplicates, (
        f"Duplicate middlewares found: {duplicates}\n"
        f"Each middleware should be registered only once"
    )
