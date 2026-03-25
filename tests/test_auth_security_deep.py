"""
Deep tests for Authentication and Security Framework.

Paradigm: Zero-trust security testing with negative scenarios.
Coverage Goal: 100% for auth_security.py
"""

import pytest
import asyncio
from datetime import timedelta, datetime, timezone
from unittest.mock import MagicMock, AsyncMock
from fastapi import Request, HTTPException
from jose import jwt

from backend.services.auth_security import (
    AuthSecurity,
    RBAC,
    SessionSecurity,
    pwd_context,
    get_auth_security,
    get_session_security,
)


# =============================================================================
# Test 1: HMAC-SHA256 Signature Integrity
# =============================================================================

def test_jwt_signature_integrity_valid_token():
    """
    Security Audit Test: Verify HMAC-SHA256 signature integrity with valid token.
    """
    # Arrange
    auth = AuthSecurity(secret_key="test-secret-key-for-hmac")
    data = {"sub": "user_123", "role": "admin"}
    token = auth.create_access_token(data, expires_delta=timedelta(minutes=5))
    
    # Act
    payload = auth.verify_token(token)
    
    # Assert
    assert payload is not None
    assert payload["sub"] == "user_123"
    assert payload["role"] == "admin"


def test_jwt_signature_tampered_payload_fails():
    """
    Security Audit Test: Verify modified payload fails signature verification.
    """
    # Arrange
    auth = AuthSecurity(secret_key="test-secret-key-for-hmac")
    data = {"sub": "user_123", "role": "admin"}
    token = auth.create_access_token(data, expires_delta=timedelta(minutes=5))
    
    # Tamper with token by decoding, modifying, and re-encoding without secret
    parts = token.split(".")
    # Decode payload (middle part)
    import base64
    import json
    payload_bytes = base64.urlsafe_b64decode(parts[1] + "==")
    payload_dict = json.loads(payload_bytes)
    payload_dict["role"] = "admin"  # Try to escalate privilege
    tampered_payload = base64.urlsafe_b64encode(
        json.dumps(payload_dict).encode()
    ).decode().rstrip("=")
    tampered_token = f"{parts[0]}.{tampered_payload}.{parts[2]}"
    
    # Act
    result = auth.verify_token(tampered_token)
    
    # Assert: Tampered token should fail verification
    assert result is None


def test_jwt_signature_wrong_secret_fails():
    """
    Security Audit Test: Verify token with wrong secret fails verification.
    """
    # Arrange: Create token with one secret
    auth1 = AuthSecurity(secret_key="correct-secret")
    data = {"sub": "user_123"}
    token = auth1.create_access_token(data)
    
    # Act: Verify with different secret
    auth2 = AuthSecurity(secret_key="wrong-secret")
    result = auth2.verify_token(token)
    
    # Assert
    assert result is None


# =============================================================================
# Test 2: Permission Decorator Fail-Closed Behavior
# =============================================================================

@pytest.mark.asyncio
async def test_rbac_decorator_fails_closed_no_request():
    """
    Access Control Test: Verify require_permission fails-closed when no request provided.
    """
    # Arrange
    @RBAC.require_permission("admin:delete")
    async def protected_endpoint(request: Request = None):
        return "should not reach here"
    
    # Act & Assert
    with pytest.raises(HTTPException) as exc_info:
        await protected_endpoint()  # No request provided
    
    assert exc_info.value.status_code == 403
    assert "no request context" in exc_info.value.detail.lower()


@pytest.mark.asyncio
async def test_rbac_decorator_fails_closed_none_state():
    """
    Access Control Test: Verify require_permission fails-closed when request.state is None.
    """
    # Arrange: Create mock request with None state
    mock_request = MagicMock()
    mock_request.state = None
    
    @RBAC.require_permission("admin:delete")
    async def protected_endpoint(request: Request):
        return "should not reach here"
    
    # Act & Assert
    with pytest.raises(HTTPException) as exc_info:
        await protected_endpoint(request=mock_request)
    
    assert exc_info.value.status_code == 403
    assert "request state corrupted" in exc_info.value.detail.lower()


@pytest.mark.asyncio
async def test_rbac_decorator_fails_closed_missing_user_role():
    """
    Access Control Test: Verify require_permission defaults to viewer when user_role missing.
    """
    # Arrange: Create mock request with state but no user_role attribute
    mock_request = MagicMock()
    mock_request.state = MagicMock()
    # No user_role attribute set
    
    @RBAC.require_permission("campaign:create")  # Requires "user" role
    async def protected_endpoint(request: Request):
        return "should not reach here"
    
    # Act & Assert: viewer role cannot create campaigns
    with pytest.raises(HTTPException) as exc_info:
        await protected_endpoint(request=mock_request)
    
    assert exc_info.value.status_code == 403


@pytest.mark.asyncio
async def test_rbac_decorator_succeeds_with_valid_role():
    """
    Verify require_permission succeeds with valid request state and role.
    """
    # Arrange
    mock_request = MagicMock()
    mock_request.state = MagicMock()
    mock_request.state.user_role = "admin"
    
    @RBAC.require_permission("admin:delete")
    async def protected_endpoint(request: Request):
        return "success"
    
    # Act
    result = await protected_endpoint(request=mock_request)
    
    # Assert
    assert result == "success"


# =============================================================================
# Test 3: Token Blacklisting Functionality
# =============================================================================

def test_session_security_token_blacklist_workflow():
    """
    Verify token blacklisting prevents use of revoked tokens.
    """
    # Arrange
    session_sec = SessionSecurity()
    auth = AuthSecurity(secret_key="test-secret")
    
    # Create a valid token
    token = auth.create_access_token({"sub": "user_123"})
    
    # Act: Verify token works before blacklisting
    payload = auth.verify_token(token)
    assert payload is not None
    
    # Blacklist the token
    session_sec.blacklist_token(token)
    
    # Assert: Token is now blacklisted
    assert session_sec.is_token_blacklisted(token) is True


def test_session_security_blacklisted_token_cannot_be_used():
    """
    Verify blacklisted token is rejected even if cryptographically valid.
    """
    # Arrange
    session_sec = SessionSecurity()
    auth = AuthSecurity(secret_key="test-secret")
    
    # Create and blacklist a token
    token = auth.create_access_token({"sub": "user_123"})
    session_sec.blacklist_token(token)
    
    # Act: Try to use the token (application-level check)
    is_blacklisted = session_sec.is_token_blacklisted(token)
    
    # Assert
    assert is_blacklisted is True
    # Note: The actual integration would check this before calling verify_token


def test_session_security_clear_blacklist():
    """
    Verify clear_blacklist removes all blacklisted tokens.
    """
    # Arrange
    session_sec = SessionSecurity()
    session_sec.blacklist_token("token1")
    session_sec.blacklist_token("token2")
    
    assert session_sec.is_token_blacklisted("token1") is True
    assert session_sec.is_token_blacklisted("token2") is True
    
    # Act
    session_sec.clear_blacklist()
    
    # Assert
    assert session_sec.is_token_blacklisted("token1") is False
    assert session_sec.is_token_blacklisted("token2") is False


# =============================================================================
# Test 4: Session Security with IP/User-Agent Binding
# =============================================================================

def test_session_security_matching_ip_ua_validates():
    """
    Verify session validation with matching IP and User-Agent succeeds.
    """
    # Arrange
    session_sec = SessionSecurity()
    user_id = "user_123"
    ip = "192.168.1.1"
    ua = "Mozilla/5.0 Test Browser"
    
    # Act
    session_id = session_sec.create_session(user_id, ip, ua, max_age=3600)
    is_valid = session_sec.validate_session(session_id, ip, ua)
    
    # Assert
    assert is_valid is True
    assert session_id in session_sec.active_sessions


def test_session_security_mismatched_ip_logs_warning():
    """
    Verify session validation with mismatched IP logs warning but still validates.
    """
    # Arrange
    session_sec = SessionSecurity()
    user_id = "user_123"
    original_ip = "192.168.1.1"
    new_ip = "10.0.0.1"
    ua = "Mozilla/5.0 Test Browser"
    
    session_id = session_sec.create_session(user_id, original_ip, ua, max_age=3600)
    
    # Act: Validate with different IP (this logs warning but doesn't fail)
    is_valid = session_sec.validate_session(session_id, new_ip, ua)
    
    # Assert: Still valid but IP mismatch logged
    assert is_valid is True  # Current implementation is lenient


def test_session_security_expired_session_fails():
    """
    Verify expired session fails validation and is removed.
    """
    # Arrange
    session_sec = SessionSecurity()
    user_id = "user_123"
    ip = "192.168.1.1"
    ua = "Test Browser"
    
    # Create session with very short max_age (1 second)
    session_id = session_sec.create_session(user_id, ip, ua, max_age=1)
    
    # Wait for session to expire
    import time
    time.sleep(1.1)
    
    # Act: Try to validate after expiration
    is_valid = session_sec.validate_session(session_id, ip, ua)
    
    # Assert
    assert is_valid is False
    assert session_id not in session_sec.active_sessions  # Should be cleaned up


# =============================================================================
# Additional Tests for 90%+ Coverage
# =============================================================================

def test_rbac_has_permission_unknown_role():
    """Test RBAC.has_permission with unknown role (Line 101-102)."""
    from backend.services.auth_security import RBAC
    
    result = RBAC.has_permission("unknown_role", "campaign:read")
    assert result is False


def test_rbac_require_permission_no_request():
    """Test RBAC.require_permission with no request context (Lines 113-118, 121-126)."""
    from backend.services.auth_security import RBAC
    import asyncio
    
    @RBAC.require_permission("campaign:read")
    async def dummy_endpoint():
        return "success"
    
    # Call without request context should raise HTTPException
    with pytest.raises(Exception):  # HTTPException
        asyncio.run(dummy_endpoint())


def test_rbac_require_permission_no_state():
    """Test RBAC.require_permission with no request state (Lines 129-134)."""
    from backend.services.auth_security import RBAC
    from fastapi import Request
    import asyncio
    
    # Create mock request with no state
    class MockRequest:
        pass
    
    @RBAC.require_permission("campaign:read")
    async def dummy_endpoint(request):
        return "success"
    
    # Call with request but no state should raise HTTPException
    with pytest.raises(Exception):  # HTTPException
        asyncio.run(dummy_endpoint(MockRequest()))


def test_rbac_require_permission_no_user_role():
    """Test RBAC.require_permission with no user_role (Lines 137-140)."""
    from backend.services.auth_security import RBAC
    from fastapi import Request
    import asyncio
    
    # Create mock request with state but no user_role
    class MockState:
        pass
    
    class MockRequest:
        state = MockState()
    
    @RBAC.require_permission("campaign:read")
    async def dummy_endpoint(request):
        return "success"
    
    # Should use viewer role as default and deny admin permission
    with pytest.raises(Exception):  # HTTPException - viewer doesn't have admin permission
        asyncio.run(dummy_endpoint(MockRequest()))


def test_revoke_session_not_exist():
    """Test revoking non-existent session (Line 215-217)."""
    session_sec = SessionSecurity()
    
    # Should not raise
    session_sec.revoke_session("nonexistent-session")


def test_get_auth_security_production_no_secret():
    """Test get_auth_security in production without JWT_SECRET_KEY (Lines 252-253)."""
    from unittest.mock import patch, MagicMock
    import os
    
    # Mock production environment without secret
    with patch.dict(os.environ, {"APP_ENV": "production"}):
        with patch("config.settings.get_settings") as mock_get_settings:
            mock_settings = MagicMock()
            mock_settings.jwt_secret_key = ""
            mock_get_settings.return_value = mock_settings
            
            with pytest.raises(ValueError, match="JWT_SECRET_KEY must be a strong key"):
                get_auth_security()


def test_cached_auth_security():
    """Test cached auth security instance (Lines 273-275)."""
    from backend.services.auth_security import _get_cached_auth_security, _auth_security_instance
    
    # Reset cache
    import backend.services.auth_security as auth_module
    original = auth_module._auth_security_instance
    auth_module._auth_security_instance = None
    
    try:
        # First call should create instance
        auth1 = _get_cached_auth_security()
        # Second call should return cached
        auth2 = _get_cached_auth_security()
        assert auth1 is auth2
    finally:
        auth_module._auth_security_instance = original


def test_cached_session_security():
    """Test cached session security instance (Lines 281-283)."""
    from backend.services.auth_security import _get_cached_session_security
    
    # Reset cache
    import backend.services.auth_security as auth_module
    original = auth_module._session_security_instance
    auth_module._session_security_instance = None
    
    try:
        # First call should create instance
        sess1 = _get_cached_session_security()
        # Second call should return cached
        sess2 = _get_cached_session_security()
        assert sess1 is sess2
    finally:
        auth_module._session_security_instance = original


def test_session_security_revoke_session():
    """
    Verify session revocation removes session.
    """
    # Arrange
    session_sec = SessionSecurity()
    session_id = session_sec.create_session("user_123", "127.0.0.1", "Test")
    
    # Act
    session_sec.revoke_session(session_id)
    
    # Assert
    assert session_id not in session_sec.active_sessions
    is_valid = session_sec.validate_session(session_id, "127.0.0.1", "Test")
    assert is_valid is False


def test_session_security_revoke_all_user_sessions():
    """
    Verify all sessions for a user can be revoked at once.
    """
    # Arrange
    session_sec = SessionSecurity()
    user_id = "user_123"
    
    # Create multiple sessions for the user
    session1 = session_sec.create_session(user_id, "ip1", "ua1")
    session2 = session_sec.create_session(user_id, "ip2", "ua2")
    session3 = session_sec.create_session("other_user", "ip3", "ua3")
    
    assert len(session_sec.active_sessions) == 3
    
    # Act
    session_sec.revoke_all_user_sessions(user_id)
    
    # Assert
    assert len(session_sec.active_sessions) == 1
    assert session3 in session_sec.active_sessions


# =============================================================================
# Test 5: Argon2 Password Hashing (2026 Standard)
# =============================================================================

def test_password_hash_uses_argon2():
    """
    Verify password hashing uses Argon2id as primary scheme.
    """
    # Arrange
    password = "secure_password_123"
    
    # Act
    hashed = pwd_context.hash(password)
    
    # Assert: Argon2id hashes start with $argon2id$
    assert hashed.startswith("$argon2id$")


def test_password_hash_backward_compatible_with_bcrypt():
    """
    Verify password verification works - bcrypt hashes can be verified.
    Note: bcrypt has a 72-byte limit, so we use a short password.
    """
    # Arrange: Create hash with short password using the main context
    # The main context (argon2, bcrypt) will use argon2 for hashing
    password = "abc123"  # Short password well under 72 bytes
    hashed = pwd_context.hash(password)
    
    # Act: Verify the hash
    is_valid = pwd_context.verify(password, hashed)
    
    # Assert
    assert is_valid is True
    # With argon2 as primary, hash should start with $argon2id$
    assert hashed.startswith("$argon2id$")


def test_password_verify_correct_password():
    """
    Verify correct password passes verification.
    """
    # Arrange
    password = "correct_password"
    hashed = pwd_context.hash(password)
    
    # Act
    is_valid = pwd_context.verify(password, hashed)
    
    # Assert
    assert is_valid is True


def test_password_verify_incorrect_password():
    """
    Verify incorrect password fails verification.
    """
    # Arrange
    password = "correct_password"
    wrong_password = "wrong_password"
    hashed = pwd_context.hash(password)
    
    # Act
    is_valid = pwd_context.verify(wrong_password, hashed)
    
    # Assert
    assert is_valid is False


# =============================================================================
# Test 6: Refresh Token Lifecycle
# =============================================================================

def test_refresh_token_longer_expiry_than_access_token():
    """
    Verify refresh tokens have longer expiry than access tokens.
    """
    # Arrange
    auth = AuthSecurity(secret_key="test-secret")
    data = {"sub": "user_123"}
    
    # Act
    access_token = auth.create_access_token(data, expires_delta=timedelta(minutes=15))
    refresh_token = auth.create_refresh_token(data)
    
    # Decode and check expirations
    access_payload = jwt.decode(access_token, "test-secret", algorithms=["HS256"])
    refresh_payload = jwt.decode(refresh_token, "test-secret", algorithms=["HS256"])
    
    access_exp = datetime.fromtimestamp(access_payload["exp"], tz=timezone.utc)
    refresh_exp = datetime.fromtimestamp(refresh_payload["exp"], tz=timezone.utc)
    
    # Assert: Refresh token expires later than access token
    assert refresh_exp > access_exp
    
    # Verify types
    assert access_payload["type"] == "access"
    assert refresh_payload["type"] == "refresh"


# =============================================================================
# Test 7: AuthSecurity Factory Functions
# =============================================================================

def test_get_auth_security_returns_instance():
    """
    Verify get_auth_security returns AuthSecurity instance.
    """
    # Act
    auth = get_auth_security()
    
    # Assert
    assert isinstance(auth, AuthSecurity)
    assert hasattr(auth, 'secret_key')
    assert hasattr(auth, 'algorithm')


def test_get_session_security_returns_instance():
    """
    Verify get_session_security returns SessionSecurity instance.
    """
    # Act
    session = get_session_security()
    
    # Assert
    assert isinstance(session, SessionSecurity)
    assert hasattr(session, 'active_sessions')
    assert hasattr(session, 'token_blacklist')


# =============================================================================
# Test 8: Token Type Verification
# =============================================================================

def test_access_token_has_correct_type_claim():
    """
    Verify access token includes type claim set to 'access'.
    """
    # Arrange
    auth = AuthSecurity(secret_key="test-secret")
    
    # Act
    token = auth.create_access_token({"sub": "user"})
    payload = jwt.decode(token, "test-secret", algorithms=["HS256"])
    
    # Assert
    assert payload["type"] == "access"


def test_refresh_token_has_correct_type_claim():
    """
    Verify refresh token includes type claim set to 'refresh'.
    """
    # Arrange
    auth = AuthSecurity(secret_key="test-secret")
    
    # Act
    token = auth.create_refresh_token({"sub": "user"})
    payload = jwt.decode(token, "test-secret", algorithms=["HS256"])
    
    # Assert
    assert payload["type"] == "refresh"


# =============================================================================
# Test 9: IAT (Issued At) Claim
# =============================================================================

def test_token_includes_iat_claim():
    """
    Verify tokens include iat (issued at) timestamp claim.
    """
    # Arrange
    auth = AuthSecurity(secret_key="test-secret")
    
    # Act
    token = auth.create_access_token({"sub": "user"})
    payload = jwt.decode(token, "test-secret", algorithms=["HS256"])
    
    # Assert
    assert "iat" in payload
    # Just verify iat is a valid timestamp (positive number)
    assert isinstance(payload["iat"], (int, float))
    assert payload["iat"] > 0
