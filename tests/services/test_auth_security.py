"""Unit tests for Auth Security."""

import pytest
from datetime import timedelta
from unittest.mock import MagicMock

from fastapi import Request

from backend.services.auth_security import (
    AuthSecurity,
    RBAC,
    SessionSecurity,
    pwd_context,
)


# --- AuthSecurity Tests ---

@pytest.fixture
def auth():
    return AuthSecurity(secret_key="test-secret")


def test_password_hashing(auth):
    """Test password hashing and verification."""
    password = "SuperSecretPassword123!"
    hashed = auth.hash_password(password)
    
    assert hashed != password
    assert auth.verify_password(password, hashed)
    assert not auth.verify_password("WrongPassword", hashed)


def test_create_verify_access_token(auth):
    """Test JWT access token creation and decoding."""
    data = {"sub": "testuser"}
    token = auth.create_access_token(data)
    
    payload = auth.verify_token(token)
    assert payload is not None
    assert payload["sub"] == "testuser"
    assert payload["type"] == "access"
    assert "exp" in payload


def test_create_verify_access_token_with_delta(auth):
    """Test JWT access token with explicit expiry."""
    data = {"sub": "testuser"}
    delta = timedelta(minutes=30)
    token = auth.create_access_token(data, expires_delta=delta)
    
    payload = auth.verify_token(token)
    assert payload is not None


def test_create_verify_refresh_token(auth):
    """Test JWT refresh token creation and decoding."""
    data = {"sub": "testuser"}
    token = auth.create_refresh_token(data)
    
    payload = auth.verify_token(token)
    assert payload is not None
    assert payload["sub"] == "testuser"
    assert payload["type"] == "refresh"
    assert "exp" in payload


def test_verify_invalid_token(auth):
    """Test token verification with bad token."""
    assert auth.verify_token("invalid.token.string") is None


# --- RBAC Tests ---

def test_rbac_has_permission():
    """Test role-based permission checks."""
    assert RBAC.has_permission("admin", "anything")
    assert RBAC.has_permission("user", "campaign:read")
    assert not RBAC.has_permission("user", "missing:perm")
    assert not RBAC.has_permission("invalid_role", "campaign:read")


@pytest.mark.asyncio
async def test_rbac_require_permission_decorator():
    """Test the RBAC decorator logic."""
    from fastapi import HTTPException
    
    @RBAC.require_permission("campaign:read")
    async def dummy_endpoint(request: Request):
        return "success"
    
    # Mock a request with valid role
    mock_request_user = Request(scope={"type": "http"})
    mock_request_user.state.user_role = "user"
    
    result = await dummy_endpoint(request=mock_request_user)
    assert result == "success"
    
    # Mock a request with invalid role (viewer doesn't have campaign:create)
    @RBAC.require_permission("campaign:create")
    async def dummy_endpoint_forbidden(request: Request):
        return "success"
    
    mock_request_viewer = Request(scope={"type": "http"})
    mock_request_viewer.state.user_role = "viewer"
    
    with pytest.raises(HTTPException) as exc_info:
        await dummy_endpoint_forbidden(request=mock_request_viewer)
    
    assert exc_info.value.status_code == 403


@pytest.mark.asyncio
async def test_rbac_require_permission_no_request():
    """Test decorator when no request is passed."""
    from fastapi import HTTPException
    
    @RBAC.require_permission("campaign:read")
    async def dummy_endpoint():
        return "success"
        
    with pytest.raises(HTTPException) as exc_info:
        await dummy_endpoint()
        
    assert exc_info.value.status_code == 403
    assert "no request context" in str(exc_info.value.detail)


# --- SessionSecurity Tests ---

@pytest.fixture
def session_manager():
    return SessionSecurity()


def test_create_and_validate_session(session_manager):
    """Test basic session lifecycle."""
    session_id = session_manager.create_session(
        user_id="user456",
        ip_address="192.168.1.1",
        user_agent="Mozilla 5.0",
        max_age=3600
    )
    
    assert session_id in session_manager.active_sessions
    
    # Valid validation
    is_valid = session_manager.validate_session(session_id, "192.168.1.1", "Mozilla 5.0")
    assert is_valid
    
    # IP mismatch (logs warning but keeps going in current implementation)
    is_valid_diff_ip = session_manager.validate_session(session_id, "10.0.0.1", "Mozilla 5.0")
    assert is_valid_diff_ip


def test_validate_invalid_session(session_manager):
    """Test validating non-existent session."""
    assert not session_manager.validate_session("fake-id", "1.1.1.1", "UA")


def test_validate_expired_session(session_manager):
    """Test validating expired session."""
    session_manager.create_session("u1", "1.1", "UA", max_age=-10) # Expired 10 secs ago
    session_id = list(session_manager.active_sessions.keys())[0]
    
    is_valid = session_manager.validate_session(session_id, "1.1", "UA")
    assert not is_valid
    assert session_id not in session_manager.active_sessions # Should be cleaned up


def test_revoke_session(session_manager):
    """Test single session revocation."""
    sid = session_manager.create_session("u1", "ip", "ua")
    assert sid in session_manager.active_sessions
    
    session_manager.revoke_session(sid)
    assert sid not in session_manager.active_sessions
    
    # Revoking non-existent shouldn't crash
    session_manager.revoke_session("missing")


def test_revoke_all_user_sessions(session_manager):
    """Test mass session revocation for user."""
    s1 = session_manager.create_session("u1", "ip1", "ua1")
    s2 = session_manager.create_session("u1", "ip2", "ua2")
    s3 = session_manager.create_session("u2", "ip3", "ua3")
    
    assert len(session_manager.active_sessions) == 3
    
    session_manager.revoke_all_user_sessions("u1")
    
    assert s1 not in session_manager.active_sessions
    assert s2 not in session_manager.active_sessions
    assert s3 in session_manager.active_sessions
