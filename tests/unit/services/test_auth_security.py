import pytest
from datetime import timedelta
import time
from fastapi import HTTPException, Request

from apps.backend.services.auth_security import (
    AuthSecurity,
    RBAC,
    SessionSecurity,
    TokenRevocationError
)

pytestmark = pytest.mark.unit

def test_auth_security_jwt_creation_and_verification():
    """
    BEHAVIOR_ID: SVC_128
    BEHAVIOR: BEHAVIOR_ID: SVC_072
    """
    auth = AuthSecurity("super-secret-key-that-is-long-enough")
    
    # Test Access Token
    token = auth.create_access_token({"sub": "user_123"}, timedelta(minutes=15))
    payload = auth.verify_token(token)
    assert payload is not None
    assert payload["sub"] == "user_123"
    assert payload["type"] == "access"
    assert "qbind" in payload
    
    # Test Refresh Token
    r_token = auth.create_refresh_token({"sub": "user_123"})
    r_payload = auth.verify_token(r_token)
    assert r_payload is not None
    assert r_payload["sub"] == "user_123"
    assert r_payload["type"] == "refresh"

def test_auth_security_invalid_token():
    """
    BEHAVIOR_ID: SVC_129
    BEHAVIOR: BEHAVIOR_ID: SVC_073
    """
    auth = AuthSecurity("secret")
    assert auth.verify_token("invalid.token.here") is None

def test_auth_security_password_hashing():
    """
    BEHAVIOR_ID: SVC_130
    BEHAVIOR: BEHAVIOR_ID: SVC_074
    """
    auth = AuthSecurity("secret")
    hashed = auth.hash_password("my_secure_password")
    assert auth.verify_password("my_secure_password", hashed) is True
    assert auth.verify_password("wrong_password", hashed) is False

def test_rbac_has_permission():
    """
    BEHAVIOR_ID: SVC_131
    BEHAVIOR: BEHAVIOR_ID: SVC_075
    """
    assert RBAC.has_permission("admin", "anything:at:all") is True
    assert RBAC.has_permission("user", "campaign:create") is True
    assert RBAC.has_permission("user", "system:destroy") is False
    assert RBAC.has_permission("viewer", "campaign:read") is True
    assert RBAC.has_permission("viewer", "campaign:create") is False
    assert RBAC.has_permission("unknown_role", "campaign:read") is False

@pytest.mark.asyncio
async def test_rbac_require_permission_decorator_success():
    """
    BEHAVIOR_ID: SVC_079
    BEHAVIOR: Decorator allows access when user has required permission
    """
    @RBAC.require_permission("campaign:read")
    async def dummy_endpoint(request: Request):
        return "success"
        
    # Mock request with valid state
    request = Request(scope={"type": "http"})
    request.state.user_role = "user"
    
    result = await dummy_endpoint(request=request)
    assert result == "success"

@pytest.mark.asyncio
async def test_rbac_require_permission_decorator_failure():
    """
    BEHAVIOR_ID: SVC_080
    BEHAVIOR: Decorator raises 403 when user lacks required permission
    """
    @RBAC.require_permission("campaign:create")
    async def dummy_endpoint(request: Request):
        return "success"
        
    # Mock request with viewer role (not allowed to create)
    request = Request(scope={"type": "http"})
    request.state.user_role = "viewer"
    
    with pytest.raises(HTTPException) as exc:
        await dummy_endpoint(request=request)
    assert exc.value.status_code == 403

def test_session_security_lifecycle():
    """
    BEHAVIOR_ID: SVC_132
    BEHAVIOR: BEHAVIOR_ID: SVC_076
    """
    sec = SessionSecurity()
    
    # Create
    sid = sec.create_session("user_1", "127.0.0.1", "curl/7.68.0", max_age=3600)
    assert sid in sec.active_sessions
    
    # Validate
    assert sec.validate_session(sid, "127.0.0.1", "curl/7.68.0") is True
    assert sec.validate_session("wrong_sid", "127.0.0.1", "curl/7.68.0") is False
    
    # Revoke
    sec.revoke_session(sid)
    assert sid not in sec.active_sessions

def test_session_security_revoke_all():
    """
    BEHAVIOR_ID: SVC_133
    BEHAVIOR: BEHAVIOR_ID: SVC_077
    """
    sec = SessionSecurity()
    s1 = sec.create_session("user_1", "127.0.0.1", "agent")
    s2 = sec.create_session("user_1", "192.168.1.1", "agent2")
    s3 = sec.create_session("user_2", "127.0.0.1", "agent")
    
    sec.revoke_all_user_sessions("user_1")
    assert s1 not in sec.active_sessions
    assert s2 not in sec.active_sessions
    assert s3 in sec.active_sessions

def test_session_security_blacklist():
    """
    BEHAVIOR_ID: SVC_134
    BEHAVIOR: BEHAVIOR_ID: SVC_078
    """
    sec = SessionSecurity()
    sec.blacklist_token("bad_token")
    assert sec.is_token_blacklisted("bad_token") is True
    assert sec.is_token_blacklisted("good_token") is False
    sec.clear_blacklist()
    assert sec.is_token_blacklisted("bad_token") is False
