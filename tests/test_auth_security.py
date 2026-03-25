import pytest
import asyncio
import secrets
from datetime import timedelta
from fastapi import Request, HTTPException
from backend.services.auth_security import AuthSecurity, RBAC, SessionSecurity

# ── AuthSecurity Tests ────────────────────────────────────────────────────────

def test_jwt_lifecycle():
    """Verify token creation, encoding, and decoding."""
    auth = AuthSecurity(secret_key=f"test-secret-{secrets.token_hex(16)}")
    data = {"sub": "user_123", "role": "admin"}
    
    token = auth.create_access_token(data, expires_delta=timedelta(minutes=5))
    payload = auth.verify_token(token)
    
    assert payload["sub"] == "user_123"
    assert payload["role"] == "admin"
    assert payload["type"] == "access"
    assert "exp" in payload
    assert "iat" in payload

def test_verify_token_failure():
    """Verify invalid tokens return None."""
    auth = AuthSecurity(secret_key=f"test-secret-{secrets.token_hex(16)}")
    assert auth.verify_token("invalid-token") is None

# ── RBAC Tests ──────────────────────────────────────────────────────────────

def test_rbac_permission_check():
    """Verify role-based permission logic."""
    assert RBAC.has_permission("admin", "any:thing") is True
    assert RBAC.has_permission("user", "campaign:create") is True
    assert RBAC.has_permission("user", "admin:all") is False
    assert RBAC.has_permission("viewer", "campaign:read") is True
    assert RBAC.has_permission("viewer", "campaign:create") is False

@pytest.mark.asyncio
async def test_rbac_decorator_enforcement():
    """Verify require_permission decorator raises 403 correctly."""
    
    @RBAC.require_permission("campaign:create")
    async def sensitive_func(request: Request):
        return "success"

    # Mock Request with correct role
    mock_request_user = type('MockRequest', (), {'state': type('State', (), {'user_role': 'user'})()})()
    assert await sensitive_func(request=mock_request_user) == "success"

    # Mock Request with incorrect role
    mock_request_viewer = type('MockRequest', (), {'state': type('State', (), {'user_role': 'viewer'})()})()
    with pytest.raises(HTTPException) as exc:
        await sensitive_func(request=mock_request_viewer)
    assert exc.value.status_code == 403

# ── SessionSecurity Tests ─────────────────────────────────────────────────────

def test_session_lifecycle():
    """Verify session creation, validation, and revocation."""
    sec = SessionSecurity()
    user_id = "user_1"
    ip = "127.0.0.1"
    ua = "test-agent"
    
    session_id = sec.create_session(user_id, ip, ua)
    assert session_id in sec.active_sessions
    
    # Valid session
    assert sec.validate_session(session_id, ip, ua) is True
    
    # Revoke
    sec.revoke_session(session_id)
    assert session_id not in sec.active_sessions
    assert sec.validate_session(session_id, ip, ua) is False

def test_revoke_all_user_sessions():
    """Verify all user sessions can be cleared at once."""
    sec = SessionSecurity()
    sec.create_session("u1", "ip", "ua")
    sec.create_session("u1", "ip2", "ua2")
    sec.create_session("u2", "ip", "ua")
    
    assert len(sec.active_sessions) == 3
    sec.revoke_all_user_sessions("u1")
    assert len(sec.active_sessions) == 1
    assert "u2" in [s["user_id"] for s in sec.active_sessions.values()]
