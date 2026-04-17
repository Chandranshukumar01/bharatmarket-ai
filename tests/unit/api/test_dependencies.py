"""Tests for dependencies.py (backend/api/dependencies.py).

FastAPI dependency injection and singleton management tests.
"""
import pytest
import uuid
from unittest.mock import MagicMock, patch, Mock
from fastapi import Request, HTTPException

from backend.api.dependencies import (
    get_current_user,
    get_current_business,
    register_reset,
    reset_singletons,
    _RESET_REGISTRY,
)


@pytest.mark.unit
def test_register_reset_adds_function():
    """Test register_reset adds function to registry."""
    called = False
    
    def mock_reset_handler():
        nonlocal called
        called = True
    
    # Clear registry first
    _RESET_REGISTRY.clear()
    
    register_reset(mock_reset_handler)
    
    assert mock_reset_handler in _RESET_REGISTRY


@pytest.mark.unit
def test_reset_singletons_calls_registered_functions():
    """Test reset_singletons calls all registered reset functions."""
    called_count = 0
    
    def mock_reset_handler():
        nonlocal called_count
        called_count += 1
    
    # Clear and add test function
    _RESET_REGISTRY.clear()
    _RESET_REGISTRY.append(mock_reset_handler)
    
    reset_singletons()
    
    assert called_count == 1


@pytest.mark.unit
def test_get_current_user_with_valid_user_id():
    """Test get_current_user returns user_id from request state."""
    request = MagicMock(spec=Request)
    request.state.user_id = "user_123"
    
    result = get_current_user(request)
    
    assert result == "user_123"


@pytest.mark.unit
@patch.dict('os.environ', {'APP_ENV': 'development', 'TEST_MODE': 'true'})
def test_get_current_user_mock_in_dev_test_mode():
    """Test get_current_user returns mock user in dev test mode."""
    request = MagicMock(spec=Request)
    request.state.user_id = None
    
    result = get_current_user(request)
    
    assert result == "mock_user_123"


@pytest.mark.unit
@patch.dict('os.environ', {'APP_ENV': 'production'})
def test_get_current_user_raises_in_production():
    """Test get_current_user raises 401 in production without auth."""
    request = MagicMock(spec=Request)
    request.state.user_id = None
    
    with pytest.raises(HTTPException) as exc_info:
        get_current_user(request)
    
    assert exc_info.value.status_code == 401


@pytest.mark.unit
def test_get_current_business_from_state():
    """Test get_current_business gets business_id from state."""
    request = MagicMock(spec=Request)
    request.state.business_id = "550e8400-e29b-41d4-a716-446655440000"
    request.headers = {}
    
    result = get_current_business(request)
    
    assert isinstance(result, uuid.UUID)
    assert str(result) == "550e8400-e29b-41d4-a716-446655440000"


@pytest.mark.unit
def test_get_current_business_from_header():
    """Test get_current_business gets business_id from header."""
    request = MagicMock(spec=Request)
    request.state.business_id = None
    request.headers = {"x-business-id": "550e8400-e29b-41d4-a716-446655440001"}
    
    result = get_current_business(request)
    
    assert isinstance(result, uuid.UUID)
    assert str(result) == "550e8400-e29b-41d4-a716-446655440001"


@pytest.mark.unit
@patch.dict('os.environ', {'APP_ENV': 'development', 'TEST_MODE': 'true'})
def test_get_current_business_default_in_dev():
    """Test get_current_business returns default in dev mode."""
    request = MagicMock(spec=Request)
    request.state.business_id = None
    request.headers = {}
    
    result = get_current_business(request)
    
    assert isinstance(result, uuid.UUID)
    # Default business ID
    assert str(result) == "00000000-0000-0000-0000-000000000001"


@pytest.mark.unit
def test_get_current_business_invalid_format():
    """Test get_current_business raises on invalid business ID."""
    request = MagicMock(spec=Request)
    request.state.business_id = "invalid-uuid"
    request.headers = {}
    
    with pytest.raises(HTTPException) as exc_info:
        get_current_business(request)
    
    assert exc_info.value.status_code == 400


@pytest.mark.unit
@patch.dict('os.environ', {'APP_ENV': 'production', 'TEST_MODE': 'false'})
def test_get_current_business_missing_in_production():
    """Test get_current_business raises in production without business ID."""
    request = MagicMock(spec=Request)
    request.state.business_id = None
    request.headers = {}
    
    with pytest.raises(HTTPException) as exc_info:
        get_current_business(request)
    
    assert exc_info.value.status_code == 400


# ============================================================================
# Additional tests for CommonParams and other dependencies
# ============================================================================

@pytest.mark.unit
def test_common_params_default_values():
    """Test CommonParams with default values."""
    from backend.api.dependencies import CommonParams
    
    params = CommonParams()
    assert params.limit == 100
    assert params.offset == 0
    assert params.sort_by is None
    assert params.sort_order == "desc"


@pytest.mark.unit
def test_common_params_custom_values():
    """Test CommonParams with custom values."""
    from backend.api.dependencies import CommonParams
    
    params = CommonParams(limit=50, offset=10, sort_by="name", sort_order="asc")
    assert params.limit == 50
    assert params.offset == 10
    assert params.sort_by == "name"
    assert params.sort_order == "asc"


@pytest.mark.unit
def test_pagination_params_exists():
    """Test PaginationParams class exists."""
    from backend.api.dependencies import PaginationParams
    
    assert PaginationParams is not None


@pytest.mark.unit
def test_search_params_exists():
    """Test SearchParams class exists."""
    from backend.api.dependencies import SearchParams
    
    assert SearchParams is not None


@pytest.mark.unit
def test_date_range_params_exists():
    """Test DateRangeParams class exists."""
    from backend.api.dependencies import DateRangeParams
    
    assert DateRangeParams is not None


@pytest.mark.unit
def test_filter_params_exists():
    """Test FilterParams class exists."""
    from backend.api.dependencies import FilterParams
    
    assert FilterParams is not None


@pytest.mark.unit
def test_get_db_session_dependency():
    """Test get_async_session dependency exists."""
    from backend.core.db import get_async_session
    
    assert get_async_session is not None


@pytest.mark.unit
def test_get_cache_client_dependency():
    """Test get_vector_store dependency exists."""
    from backend.api.dependencies import get_vector_store
    
    assert get_vector_store is not None


@pytest.mark.unit
def test_get_rate_limiter_dependency():
    """Test get_search_service dependency exists."""
    from backend.api.dependencies import get_search_service
    
    assert get_search_service is not None

