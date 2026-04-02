"""Tests for auth dependency injection layer.

Uses: @security-audit, @deep-thinker
Tests that FastAPI dependencies fail fast when auth is missing.
"""
import pytest
from unittest.mock import MagicMock
from fastapi import HTTPException, Request


def test_get_current_user_raises_401_when_no_user_id():
    """Dependency layer fails fast when no user_id in request state.
    
    SECURITY: This is the final guard - even if middleware somehow
    allows request through without auth, the dependency must reject it.
    """
    from backend.api.dependencies import get_current_user
    
    # Create mock request with no user_id in state
    mock_request = MagicMock(spec=Request)
    mock_request.state = MagicMock()
    mock_request.state.user_id = None
    
    with pytest.raises(HTTPException) as exc_info:
        get_current_user(mock_request)
    
    assert exc_info.value.status_code == 401
    assert "authentication" in str(exc_info.value.detail).lower() or \
           "user_id" in str(exc_info.value.detail).lower()


def test_get_current_user_returns_user_id_when_present():
    """Dependency works correctly when user_id is present."""
    from backend.api.dependencies import get_current_user
    
    mock_request = MagicMock(spec=Request)
    mock_request.state = MagicMock()
    mock_request.state.user_id = "user_12345"
    
    result = get_current_user(mock_request)
    
    assert result == "user_12345"


def test_get_current_user_allows_test_bypass_in_dev_mode(monkeypatch):
    """Test bypass works in development with TEST_MODE enabled."""
    from backend.api.dependencies import get_current_user
    
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("TEST_MODE", "true")
    
    mock_request = MagicMock(spec=Request)
    mock_request.state = MagicMock()
    mock_request.state.user_id = None  # No auth
    
    # In dev + test mode, should return mock user
    result = get_current_user(mock_request)
    
    assert result == "mock_user_123"


def test_get_current_user_blocks_bypass_in_production(monkeypatch):
    """Test bypass BLOCKED in production environment.
    
    SECURITY: Even with TEST_MODE=true, production env should reject.
    """
    from backend.api.dependencies import get_current_user
    
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("TEST_MODE", "true")
    
    mock_request = MagicMock(spec=Request)
    mock_request.state = MagicMock()
    mock_request.state.user_id = None
    
    with pytest.raises(HTTPException) as exc_info:
        get_current_user(mock_request)
    
    assert exc_info.value.status_code == 401


def test_get_current_business_raises_error_when_missing_in_production(monkeypatch):
    """Business context dependency requires business_id in production."""
    from backend.api.dependencies import get_current_business
    
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("TEST_MODE", "false")
    
    mock_request = MagicMock(spec=Request)
    mock_request.state = MagicMock()
    mock_request.state.business_id = None
    mock_request.headers = {}  # No x-business-id header
    
    with pytest.raises(HTTPException) as exc_info:
        get_current_business(mock_request)
    
    assert exc_info.value.status_code == 400


def test_get_current_business_returns_default_in_development(monkeypatch):
    """Business context dependency returns default UUID in development."""
    from backend.api.dependencies import get_current_business
    import uuid
    
    monkeypatch.setenv("APP_ENV", "development")
    
    mock_request = MagicMock(spec=Request)
    mock_request.state = MagicMock()
    mock_request.state.business_id = None
    mock_request.headers = {}  # No x-business-id header
    
    result = get_current_business(mock_request)
    
    assert isinstance(result, uuid.UUID)
    assert str(result) == "00000000-0000-0000-0000-000000000001"


def test_get_current_business_extracts_from_state():
    """Business ID extracted from request state when available."""
    from backend.api.dependencies import get_current_business
    import uuid
    
    mock_request = MagicMock(spec=Request)
    mock_request.state = MagicMock()
    mock_request.state.business_id = "550e8400-e29b-41d4-a716-446655440000"
    
    result = get_current_business(mock_request)
    
    assert isinstance(result, uuid.UUID)
    assert str(result) == "550e8400-e29b-41d4-a716-446655440000"


def test_get_current_business_extracts_from_header():
    """Business ID extracted from x-business-id header."""
    from backend.api.dependencies import get_current_business
    import uuid
    
    mock_request = MagicMock(spec=Request)
    mock_request.state = MagicMock()
    mock_request.state.business_id = None
    mock_request.headers = {"x-business-id": "550e8400-e29b-41d4-a716-446655440000"}
    
    result = get_current_business(mock_request)
    
    assert isinstance(result, uuid.UUID)
    assert str(result) == "550e8400-e29b-41d4-a716-446655440000"


def test_get_current_business_invalid_format_raises_error():
    """Invalid business ID format returns 400."""
    from backend.api.dependencies import get_current_business
    
    mock_request = MagicMock(spec=Request)
    mock_request.state = MagicMock()
    mock_request.state.business_id = None
    mock_request.headers = {"x-business-id": "not-a-uuid"}
    
    with pytest.raises(HTTPException) as exc_info:
        get_current_business(mock_request)
    
    assert exc_info.value.status_code == 400
    assert "invalid" in str(exc_info.value.detail).lower()
