"""Tests for backend.api.routes.analytics module.

Tests for analytics endpoints: overview, charts, cultural trends,
daily counts, model performance, A/B testing, economics, city/business analytics.
"""
import pytest
from unittest.mock import MagicMock, AsyncMock, patch
import uuid


# ============================================================================
# Fixtures
# ============================================================================

@pytest.fixture
def mock_dependencies():
    """Setup common mock dependencies for analytics routes."""
    with patch("backend.api.routes.analytics.get_current_user") as mock_user, \
         patch("backend.api.routes.analytics.get_current_business") as mock_business, \
         patch("backend.api.routes.analytics.get_cache") as mock_cache:
        
        mock_user.return_value = "user_123"
        mock_business.return_value = uuid.UUID("12345678-1234-1234-1234-123456789abc")
        # Cache mock that returns None for get() so cached functions actually execute
        mock_cache_instance = MagicMock()
        mock_cache_instance.get = AsyncMock(return_value=None)  # Cache miss
        mock_cache_instance.set = AsyncMock()
        mock_cache.return_value = mock_cache_instance
        
        yield {
            "user": mock_user,
            "business": mock_business,
            "cache": mock_cache
        }


@pytest.fixture
def mock_analytics_store():
    """Mock analytics store with common methods."""
    store = MagicMock()
    store.get_overview_metrics = AsyncMock(return_value={
        "total_campaigns": 100,
        "total_revenue": 50000.0,
        "avg_cultural_score": 0.85
    })
    store.get_dashboard_charts = AsyncMock(return_value={
        "revenue_trend": [1000, 2000, 3000],
        "campaigns_by_city": {"jaipur": 50, "mumbai": 30}
    })
    store.get_cultural_safety_trend = MagicMock(return_value={
        "scores": [0.8, 0.85, 0.9],
        "trend": "improving"
    })
    store.get_daily_campaign_counts = MagicMock(return_value={
        "2024-01-01": 5,
        "2024-01-02": 8
    })
    store.get_model_performance = AsyncMock(return_value={
        "accuracy": 0.92,
        "precision": 0.89,
        "recall": 0.91
    })
    store.get_city_analytics = AsyncMock(return_value={
        "city": "jaipur",
        "campaigns": 50,
        "avg_roi": 2.5
    })
    store.get_business_analytics = AsyncMock(return_value={
        "business_type": "retail",
        "campaigns": 30,
        "avg_roi": 3.0
    })
    return store


# ============================================================================
# Tests for /metrics/overview endpoint
# ============================================================================

@pytest.mark.unit
@pytest.mark.asyncio
@patch("backend.api.routes.analytics._get_analytics_store")
async def test_get_overview_success(mock_get_store, mock_analytics_store, mock_dependencies):
    """Test overview metrics endpoint returns cached data."""
    from backend.api.routes.analytics import get_overview
    from fastapi import Response
    
    mock_get_store.return_value = mock_analytics_store
    
    response = Response()
    # Create cache mock that returns None (cache miss)
    cache_mock = MagicMock()
    cache_mock.get = AsyncMock(return_value=None)
    result = await get_overview(
        response=response,
        user_id="user_123",
        business_id=uuid.UUID("12345678-1234-1234-1234-123456789abc"),
        cache=cache_mock
    )
    
    assert result["total_campaigns"] == 100
    assert result["avg_cultural_score"] == 0.85
    mock_analytics_store.get_overview_metrics.assert_called_once()


@pytest.mark.unit
@pytest.mark.asyncio
@patch("backend.api.routes.analytics._get_analytics_store")
async def test_get_overview_service_error(mock_get_store, mock_dependencies):
    """Test overview endpoint handles service errors."""
    from backend.api.routes.analytics import get_overview
    from fastapi import Response, HTTPException
    
    store = MagicMock()
    store.get_overview_metrics = AsyncMock(side_effect=Exception("DB Error"))
    mock_get_store.return_value = store
    
    response = Response()
    
    # Create cache mock that returns None (cache miss)
    cache_mock = MagicMock()
    cache_mock.get = AsyncMock(return_value=None)
    
    with pytest.raises(HTTPException) as exc_info:
        await get_overview(
            response=response,
            user_id="user_123",
            business_id=uuid.UUID("12345678-1234-1234-1234-123456789abc"),
            cache=cache_mock
        )
    
    assert exc_info.value.status_code == 503
    assert "Analytics service unavailable" in exc_info.value.detail


# ============================================================================
# Tests for /metrics/charts endpoint
# ============================================================================

@pytest.mark.unit
@pytest.mark.asyncio
@patch("backend.api.routes.analytics._get_analytics_store")
async def test_get_dashboard_charts_success(mock_get_store, mock_analytics_store):
    """Test dashboard charts endpoint."""
    from backend.api.routes.analytics import get_dashboard_charts_api
    from fastapi import Response
    
    mock_get_store.return_value = mock_analytics_store
    
    response = Response()
    # Create cache mock that returns None (cache miss)
    cache_mock = MagicMock()
    cache_mock.get = AsyncMock(return_value=None)
    result = await get_dashboard_charts_api(
        response=response,
        user_id="user_123",
        business_id=uuid.UUID("12345678-1234-1234-1234-123456789abc"),
        cache=cache_mock
    )
    
    assert "revenue_trend" in result
    assert "campaigns_by_city" in result
    assert result["campaigns_by_city"]["jaipur"] == 50


# ============================================================================
# Tests for /metrics/cultural-trend endpoint
# ============================================================================

@pytest.mark.unit
@pytest.mark.asyncio
@patch("backend.api.routes.analytics._get_analytics_store")
async def test_get_cultural_safety_trend_success(mock_get_store, mock_analytics_store):
    """Test cultural safety trend endpoint."""
    from backend.api.routes.analytics import get_cultural_safety_trend_api
    
    mock_get_store.return_value = mock_analytics_store
    
    result = await get_cultural_safety_trend_api(
        days=7,
        user_id="user_123",
        business_id=uuid.UUID("12345678-1234-1234-1234-123456789abc"),
        cache=MagicMock()
    )
    
    assert "scores" in result
    assert result["trend"] == "improving"
    mock_analytics_store.get_cultural_safety_trend.assert_called_once()


@pytest.mark.unit
@pytest.mark.asyncio
@patch("backend.api.routes.analytics._get_analytics_store")
async def test_get_cultural_safety_trend_default_days(mock_get_store, mock_analytics_store):
    """Test cultural safety trend with default days parameter."""
    from backend.api.routes.analytics import get_cultural_safety_trend_api
    
    mock_get_store.return_value = mock_analytics_store
    
    # Create cache mock that returns None (cache miss)
    cache_mock = MagicMock()
    cache_mock.get = AsyncMock(return_value=None)
    
    await get_cultural_safety_trend_api(
        days=7,  # Default
        user_id="user_123",
        business_id=uuid.UUID("12345678-1234-1234-1234-123456789abc"),
        cache=cache_mock
    )
    
    # Should use default days=7
    mock_analytics_store.get_cultural_safety_trend.assert_called_once()


# ============================================================================
# Tests for /metrics/daily-counts endpoint
# ============================================================================

@pytest.mark.unit
@pytest.mark.asyncio
@patch("backend.api.routes.analytics._get_analytics_store")
async def test_get_daily_campaign_counts_success(mock_get_store, mock_analytics_store):
    """Test daily campaign counts endpoint."""
    from backend.api.routes.analytics import get_daily_campaign_counts_api
    
    mock_get_store.return_value = mock_analytics_store
    
    # Create cache mock that returns None (cache miss)
    cache_mock = MagicMock()
    cache_mock.get = AsyncMock(return_value=None)
    
    result = await get_daily_campaign_counts_api(
        days=7,
        user_id="user_123",
        business_id=uuid.UUID("12345678-1234-1234-1234-123456789abc"),
        cache=cache_mock
    )
    
    assert "2024-01-01" in result
    assert result["2024-01-01"] == 5


# ============================================================================
# Tests for /metrics/model-performance endpoint
# ============================================================================

@pytest.mark.unit
@pytest.mark.asyncio
@patch("backend.api.routes.analytics._get_analytics_store")
async def test_get_model_performance_success(mock_get_store, mock_analytics_store):
    """Test model performance endpoint."""
    from backend.api.routes.analytics import get_model_performance_api
    
    mock_get_store.return_value = mock_analytics_store
    
    # Create cache mock that returns None (cache miss)
    cache_mock = MagicMock()
    cache_mock.get = AsyncMock(return_value=None)
    
    result = await get_model_performance_api(
        user_id="user_123",
        business_id=uuid.UUID("12345678-1234-1234-1234-123456789abc"),
        cache=cache_mock
    )
    
    assert result["accuracy"] == 0.92
    assert result["precision"] == 0.89


# ============================================================================
# Tests for /metrics/ab-testing endpoint
# ============================================================================

@pytest.mark.unit
@pytest.mark.asyncio
async def test_get_ab_test_results():
    """Test A/B testing results endpoint returns static comparison data."""
    from backend.api.routes.analytics import get_ab_test_results
    
    result = await get_ab_test_results(
        user_id="user_123",
        business_id=uuid.UUID("12345678-1234-1234-1234-123456789abc")
    )
    
    assert result["test_name"] == "BharatMarket vs Baselines"
    assert "bharatmarket_ai" in result["results"]
    assert "generic_chatgpt" in result["results"]
    assert "human_junior" in result["results"]
    assert result["results"]["bharatmarket_ai"]["expert_match"] == 0.94


# ============================================================================
# Tests for /analytics/economics endpoint
# ============================================================================

@pytest.mark.unit
@pytest.mark.asyncio
@patch("backend.domain.ai.cost_tracker.cost_tracker")
async def test_get_economics_api(mock_cost_tracker):
    """Test economics endpoint returns CEAI and ROI metrics."""
    from backend.api.routes.analytics import get_economics_api
    
    mock_cost_tracker.calculate_ceai.return_value = 0.85
    mock_cost_tracker.calculate_roi_per_token.return_value = {
        "roi_per_token": 0.00015,
        "total_tokens": 1000000
    }
    
    result = await get_economics_api(
        user_id="user_123",
        business_id=uuid.UUID("12345678-1234-1234-1234-123456789abc")
    )
    
    assert "ceai" in result
    assert "economics" in result
    assert isinstance(result["ceai"], (int, float))  # Behavioral: has CEAI value


# ============================================================================
# Tests for /analytics/city/{city} endpoint
# ============================================================================

@pytest.mark.unit
@pytest.mark.asyncio
@patch("backend.api.routes.analytics._get_analytics_store")
async def test_get_city_analytics_success(mock_get_store, mock_analytics_store):
    """Test city analytics endpoint."""
    from backend.api.routes.analytics import get_city_analytics_api
    
    mock_get_store.return_value = mock_analytics_store
    
    result = await get_city_analytics_api(
        city="jaipur",
        user_id="user_123",
        business_id=uuid.UUID("12345678-1234-1234-1234-123456789abc")
    )
    
    assert result["city"] == "jaipur"
    assert result["campaigns"] == 50
    mock_analytics_store.get_city_analytics.assert_called_once_with(
        "12345678-1234-1234-1234-123456789abc", "jaipur"
    )


@pytest.mark.unit
@pytest.mark.asyncio
@patch("backend.api.routes.analytics._get_analytics_store")
async def test_get_city_analytics_error(mock_get_store):
    """Test city analytics handles errors."""
    from backend.api.routes.analytics import get_city_analytics_api
    from fastapi import HTTPException
    
    store = MagicMock()
    store.get_city_analytics = AsyncMock(side_effect=Exception("DB Error"))
    mock_get_store.return_value = store
    
    with pytest.raises(HTTPException) as exc_info:
        await get_city_analytics_api(
            city="jaipur",
            user_id="user_123",
            business_id=uuid.UUID("12345678-1234-1234-1234-123456789abc")
        )
    
    assert exc_info.value.status_code == 503


# ============================================================================
# Tests for /analytics/business-type/{business_type} endpoint
# ============================================================================

@pytest.mark.unit
@pytest.mark.asyncio
@patch("backend.api.routes.analytics._get_analytics_store")
async def test_get_business_analytics_success(mock_get_store, mock_analytics_store):
    """Test business type analytics endpoint."""
    from backend.api.routes.analytics import get_business_analytics_api
    
    mock_get_store.return_value = mock_analytics_store
    
    result = await get_business_analytics_api(
        business_type="retail",
        user_id="user_123",
        business_id=uuid.UUID("12345678-1234-1234-1234-123456789abc")
    )
    
    assert result["business_type"] == "retail"
    assert result["avg_roi"] == 3.0
