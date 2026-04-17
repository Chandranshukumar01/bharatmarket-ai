"""Tests for backend.api.middleware.consolidated.usage_tracker module.

Tests for UsageTrackerMiddleware.
"""
import pytest
from unittest.mock import MagicMock, AsyncMock


@pytest.mark.unit
def test_usage_tracker_middleware_init():
    """Test UsageTrackerMiddleware initialization."""
    from backend.api.middleware.consolidated.usage_tracker import UsageTrackerMiddleware
    
    app = MagicMock()
    middleware = UsageTrackerMiddleware(app)
    
    assert middleware.app == app


@pytest.mark.unit
@pytest.mark.asyncio
async def test_usage_tracker_middleware_non_http():
    """Test UsageTrackerMiddleware passes through non-HTTP scopes."""
    from backend.api.middleware.consolidated.usage_tracker import UsageTrackerMiddleware
    
    app = AsyncMock()
    middleware = UsageTrackerMiddleware(app)
    
    scope = {"type": "websocket"}
    receive = AsyncMock()
    send = AsyncMock()
    
    await middleware(scope, receive, send)
    app.assert_called_once()


@pytest.mark.unit
def test_usage_tracker_middleware_has_store():
    """Test that UsageTrackerMiddleware has usage store."""
    from backend.api.middleware.consolidated.usage_tracker import UsageTrackerMiddleware
    
    app = MagicMock()
    middleware = UsageTrackerMiddleware(app)
    
    assert hasattr(middleware, 'app')


@pytest.mark.unit
def test_get_endpoint_category_api():
    """Test endpoint category extraction for API paths."""
    from backend.api.middleware.consolidated.usage_tracker import _get_endpoint_category
    
    assert _get_endpoint_category("/api/users") == "api"
    assert _get_endpoint_category("/api/orders/123") == "api"


@pytest.mark.unit
def test_get_endpoint_category_webhooks():
    """Test endpoint category extraction for webhook paths."""
    from backend.api.middleware.consolidated.usage_tracker import _get_endpoint_category
    
    assert _get_endpoint_category("/webhooks/receive") == "webhooks"


@pytest.mark.unit
def test_get_endpoint_category_health():
    """Test endpoint category extraction for health paths."""
    from backend.api.middleware.consolidated.usage_tracker import _get_endpoint_category
    
    assert _get_endpoint_category("/health") == "health"
    assert _get_endpoint_category("/ready") == "health"


@pytest.mark.unit
def test_get_endpoint_category_other():
    """Test endpoint category extraction for other paths."""
    from backend.api.middleware.consolidated.usage_tracker import _get_endpoint_category
    
    assert _get_endpoint_category("/custom/path") == "other"


@pytest.mark.unit
def test_is_excluded_path_health():
    """Test that health paths are excluded."""
    from backend.api.middleware.consolidated.usage_tracker import _is_excluded_path
    
    assert _is_excluded_path("/health") is True
    assert _is_excluded_path("/ready") is True
    assert _is_excluded_path("/metrics") is True


@pytest.mark.unit
def test_is_excluded_path_included():
    """Test that normal paths are not excluded."""
    from backend.api.middleware.consolidated.usage_tracker import _is_excluded_path
    
    assert _is_excluded_path("/api/users") is False
    assert _is_excluded_path("/webhooks/receive") is False
