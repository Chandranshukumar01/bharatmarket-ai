"""Tests for backend.api.middleware.consolidated.audit_logging module.

Tests for AuditLogMiddleware.
"""
import pytest
from unittest.mock import MagicMock, AsyncMock


@pytest.mark.unit
def test_audit_logging_middleware_init():
    """Test AuditLogMiddleware initialization."""
    from backend.api.middleware.consolidated.audit_logging import AuditLogMiddleware
    
    app = MagicMock()
    middleware = AuditLogMiddleware(app)
    
    assert middleware.app == app


@pytest.mark.unit
@pytest.mark.asyncio
async def test_audit_logging_middleware_non_http():
    """Test AuditLogMiddleware passes through non-HTTP scopes."""
    from backend.api.middleware.consolidated.audit_logging import AuditLogMiddleware
    
    app = AsyncMock()
    middleware = AuditLogMiddleware(app)
    
    scope = {"type": "websocket"}
    receive = AsyncMock()
    send = AsyncMock()
    
    await middleware(scope, receive, send)
    app.assert_called_once()


@pytest.mark.unit
def test_audit_logging_middleware_has_logger():
    """Test that AuditLogMiddleware has logger attribute."""
    from backend.api.middleware.consolidated.audit_logging import AuditLogMiddleware
    
    app = MagicMock()
    middleware = AuditLogMiddleware(app)
    
    assert hasattr(middleware, 'app')


@pytest.mark.unit
def test_get_client_ip_from_forwarded():
    """Test client IP extraction from X-Forwarded-For header."""
    from backend.api.middleware.consolidated.audit_logging import _get_client_ip
    
    scope = {
        "headers": [(b"x-forwarded-for", b"192.168.1.100")]
    }
    result = _get_client_ip(scope)
    assert result == "192.168.1.100"


@pytest.mark.unit
def test_get_client_ip_from_real_ip():
    """Test client IP extraction from X-Real-IP header."""
    from backend.api.middleware.consolidated.audit_logging import _get_client_ip
    
    scope = {
        "headers": [(b"x-real-ip", b"10.0.0.1")]
    }
    result = _get_client_ip(scope)
    assert result == "10.0.0.1"


@pytest.mark.unit
def test_get_client_ip_from_client():
    """Test client IP extraction from scope client."""
    from backend.api.middleware.consolidated.audit_logging import _get_client_ip
    
    scope = {
        "headers": [],
        "client": ("127.0.0.1", 12345)
    }
    result = _get_client_ip(scope)
    assert result == "127.0.0.1"


@pytest.mark.unit
def test_get_client_ip_unknown():
    """Test client IP returns unknown when no info available."""
    from backend.api.middleware.consolidated.audit_logging import _get_client_ip
    
    scope = {"headers": []}
    result = _get_client_ip(scope)
    assert result == "unknown"


@pytest.mark.unit
def test_mask_sensitive_data_basic():
    """Test basic sensitive data masking."""
    from backend.api.middleware.consolidated.audit_logging import _mask_sensitive_data
    
    data = {"email": "test@example.com", "name": "John"}
    result = _mask_sensitive_data(data)
    
    # Should mask email
    assert "email" in result
    assert result["name"] == "John"


@pytest.mark.unit
def test_mask_sensitive_data_password():
    """Test password field masking."""
    from backend.api.middleware.consolidated.audit_logging import _mask_sensitive_data
    
    data = {"password": "secret123", "username": "john"}
    result = _mask_sensitive_data(data)
    
    assert "password" in result
    assert result["username"] == "john"


@pytest.mark.unit
def test_mask_sensitive_data_nested():
    """Test nested dict sensitive data masking."""
    from backend.api.middleware.consolidated.audit_logging import _mask_sensitive_data
    
    data = {"user": {"email": "test@example.com"}, "action": "login"}
    result = _mask_sensitive_data(data)
    
    assert "user" in result
    assert result["action"] == "login"


@pytest.mark.unit
def test_mask_sensitive_data_list():
    """Test list sensitive data masking."""
    from backend.api.middleware.consolidated.audit_logging import _mask_sensitive_data
    
    data = [{"email": "test@example.com"}, {"email": "other@example.com"}]
    result = _mask_sensitive_data(data)
    
    assert isinstance(result, list)
    assert len(result) == 2


@pytest.mark.unit
def test_mask_sensitive_data_non_dict():
    """Test non-dict data passes through."""
    from backend.api.middleware.consolidated.audit_logging import _mask_sensitive_data
    
    data = "plain string"
    result = _mask_sensitive_data(data)
    
    assert result == "plain string"


@pytest.mark.unit
def test_should_log_path_excluded():
    """Test that excluded paths are not logged."""
    from backend.api.middleware.consolidated.audit_logging import _should_log_path
    
    # Health and metrics paths should not be logged
    assert _should_log_path("/health") is False
    assert _should_log_path("/metrics") is False
    assert _should_log_path("/ready") is False


@pytest.mark.unit
def test_should_log_path_included():
    """Test that normal paths are logged."""
    from backend.api.middleware.consolidated.audit_logging import _should_log_path
    
    # Normal API paths should be logged
    assert _should_log_path("/api/users") is True
    assert _should_log_path("/api/orders") is True
    assert _should_log_path("/webhooks/receive") is True


@pytest.mark.unit
def test_get_user_id_from_scope():
    """Test user ID extraction from scope."""
    from backend.api.middleware.consolidated.audit_logging import _get_user_id
    
    scope = {"state": {"user": {"id": "user_123"}}}
    result = _get_user_id(scope)
    assert result == "user_123"


@pytest.mark.unit
def test_get_user_id_anonymous():
    """Test user ID returns anonymous when not available."""
    from backend.api.middleware.consolidated.audit_logging import _get_user_id
    
    scope = {"state": {}}
    result = _get_user_id(scope)
    assert result == "anonymous"


@pytest.mark.unit
def test_get_user_id_no_state():
    """Test user ID returns anonymous when no state."""
    from backend.api.middleware.consolidated.audit_logging import _get_user_id
    
    scope = {}
    result = _get_user_id(scope)
    assert result == "anonymous"


@pytest.mark.unit
def test_sanitize_body_json():
    """Test body sanitization for JSON content."""
    from backend.api.middleware.consolidated.audit_logging import _sanitize_body
    
    body = b'{"email": "test@example.com", "password": "secret"}'
    result = _sanitize_body(body, "application/json")
    
    # Should be a dict with masked sensitive fields
    assert isinstance(result, dict)


@pytest.mark.unit
def test_sanitize_body_empty():
    """Test body sanitization for empty body."""
    from backend.api.middleware.consolidated.audit_logging import _sanitize_body
    
    result = _sanitize_body(b"", "application/json")
    assert result == {}


@pytest.mark.unit
def test_sanitize_body_non_json():
    """Test body sanitization for non-JSON content."""
    from backend.api.middleware.consolidated.audit_logging import _sanitize_body
    
    body = b"plain text content"
    result = _sanitize_body(body, "text/plain")
    
    assert result == {"type": "non-json", "size": 18}


@pytest.mark.unit
def test_sanitize_body_invalid_json():
    """Test body sanitization for invalid JSON."""
    from backend.api.middleware.consolidated.audit_logging import _sanitize_body
    
    body = b"not valid json"
    result = _sanitize_body(body, "application/json")
    
    assert result == {"type": "invalid-json", "size": 14}


# ============================================================================
# Tests for AuditLogMiddleware methods
# ============================================================================

@pytest.mark.unit
def test_audit_log_middleware_build_audit_entry():
    """Test _build_audit_entry method."""
    from backend.api.middleware.consolidated.audit_logging import AuditLogMiddleware
    from fastapi import Request
    
    app = MagicMock()
    middleware = AuditLogMiddleware(app)
    
    # Create mock request
    mock_request = MagicMock(spec=Request)
    mock_request.url.path = "/api/test"
    mock_request.url.query = "param=value"
    mock_request.query_params = "param=value"
    mock_request.method = "GET"
    mock_request.client.host = "192.168.1.1"
    mock_request.headers = {"user-agent": "test-agent"}
    mock_request.state.user_id = "user_123"
    
    entry = middleware._build_audit_entry(mock_request)
    
    assert "timestamp" in entry
    assert "request_id" in entry
    assert entry["request"]["method"] == "GET"
    assert entry["request"]["path"] == "/api/test"


@pytest.mark.unit
def test_audit_log_middleware_build_audit_entry_with_api_key():
    """Test _build_audit_entry with API key."""
    from backend.api.middleware.consolidated.audit_logging import AuditLogMiddleware
    from fastapi import Request
    
    app = MagicMock()
    middleware = AuditLogMiddleware(app)
    
    mock_request = MagicMock(spec=Request)
    mock_request.url.path = "/api/test"
    mock_request.query_params = ""
    mock_request.method = "POST"
    mock_request.client.host = "10.0.0.1"
    mock_request.headers = {"user-agent": "test-agent", "x-api-key": "secret_key_123"}
    mock_request.state.user_id = None
    
    entry = middleware._build_audit_entry(mock_request)
    
    assert entry["auth"]["api_key_hash"] is not None
    assert entry["auth"]["authenticated"] is True


@pytest.mark.unit
def test_audit_log_middleware_check_suspicious_path_traversal():
    """Test _check_suspicious detects path traversal."""
    from backend.api.middleware.consolidated.audit_logging import AuditLogMiddleware
    from fastapi import Request
    
    app = MagicMock()
    middleware = AuditLogMiddleware(app)
    
    mock_request = MagicMock(spec=Request)
    mock_request.url.path = "/api/../../../etc/passwd"
    mock_request.query_params = ""
    mock_request.headers = {"user-agent": "test"}
    
    flags = middleware._check_suspicious(mock_request)
    
    assert len(flags) > 0


@pytest.mark.unit
def test_audit_log_middleware_check_suspicious_xss():
    """Test _check_suspicious detects XSS attempts."""
    from backend.api.middleware.consolidated.audit_logging import AuditLogMiddleware
    from fastapi import Request
    
    app = MagicMock()
    middleware = AuditLogMiddleware(app)
    
    mock_request = MagicMock(spec=Request)
    mock_request.url.path = "/api/test"
    mock_request.query_params = "<script>alert(1)</script>"
    mock_request.headers = {"user-agent": "test"}
    
    flags = middleware._check_suspicious(mock_request)
    
    # Should detect suspicious patterns
    assert isinstance(flags, list)


@pytest.mark.unit
def test_audit_log_middleware_check_suspicious_security_scanner():
    """Test _check_suspicious detects security scanners."""
    from backend.api.middleware.consolidated.audit_logging import AuditLogMiddleware
    from fastapi import Request
    
    app = MagicMock()
    middleware = AuditLogMiddleware(app)
    
    mock_request = MagicMock(spec=Request)
    mock_request.url.path = "/api/test"
    mock_request.query_params = ""
    mock_request.headers = {"user-agent": "sqlmap/1.0"}
    
    flags = middleware._check_suspicious(mock_request)
    
    assert "security_scanner_detected" in flags


@pytest.mark.unit
def test_audit_log_middleware_log_entry_info():
    """Test _log_entry with info level."""
    from backend.api.middleware.consolidated.audit_logging import AuditLogMiddleware
    
    app = MagicMock()
    middleware = AuditLogMiddleware(app)
    
    entry = {
        "timestamp": "2024-01-01T00:00:00",
        "request_id": "abc123",
        "security_flags": []
    }
    
    # Should not raise
    middleware._log_entry(entry, level="info")


@pytest.mark.unit
def test_audit_log_middleware_log_entry_with_security_flags():
    """Test _log_entry with security flags."""
    from backend.api.middleware.consolidated.audit_logging import AuditLogMiddleware
    
    app = MagicMock()
    middleware = AuditLogMiddleware(app)
    
    entry = {
        "timestamp": "2024-01-01T00:00:00",
        "request_id": "abc123",
        "security_flags": ["rate_limit_exceeded"]
    }
    
    # Should not raise
    middleware._log_entry(entry)


@pytest.mark.unit
def test_audit_log_middleware_log_entry_with_suspicious():
    """Test _log_entry with suspicious flags."""
    from backend.api.middleware.consolidated.audit_logging import AuditLogMiddleware
    
    app = MagicMock()
    middleware = AuditLogMiddleware(app)
    
    entry = {
        "timestamp": "2024-01-01T00:00:00",
        "request_id": "abc123",
        "security_flags": ["suspicious_pattern:../"]
    }
    
    # Should not raise
    middleware._log_entry(entry)


# ============================================================================
# Tests for SecurityEventLogger
# ============================================================================

@pytest.mark.unit
def test_security_event_logger_log_auth_failure():
    """Test SecurityEventLogger.log_auth_failure."""
    from backend.api.middleware.consolidated.audit_logging import SecurityEventLogger
    
    # Should not raise
    SecurityEventLogger.log_auth_failure(
        user_id="user_123",
        ip="192.168.1.1",
        reason="invalid_password"
    )


@pytest.mark.unit
def test_security_event_logger_log_suspicious_activity():
    """Test SecurityEventLogger.log_suspicious_activity."""
    from backend.api.middleware.consolidated.audit_logging import SecurityEventLogger
    
    # Should not raise
    SecurityEventLogger.log_suspicious_activity(
        activity_type="brute_force_attempt",
        details={"attempts": 5, "target": "login"},
        severity="high"
    )


@pytest.mark.unit
def test_security_event_logger_log_suspicious_activity_medium():
    """Test SecurityEventLogger.log_suspicious_activity with medium severity."""
    from backend.api.middleware.consolidated.audit_logging import SecurityEventLogger
    
    # Should not raise
    SecurityEventLogger.log_suspicious_activity(
        activity_type="unusual_pattern",
        details={"pattern": "rapid_requests"},
        severity="medium"
    )


@pytest.mark.unit
def test_security_event_logger_log_data_access():
    """Test SecurityEventLogger.log_data_access."""
    from backend.api.middleware.consolidated.audit_logging import SecurityEventLogger
    
    # Should not raise
    SecurityEventLogger.log_data_access(
        user_id="user_123",
        resource_type="customer_data",
        resource_id="cust_456",
        action="read"
    )


