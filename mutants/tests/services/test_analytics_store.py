"""Unit tests for Analytics Store."""

import pytest
import pytest_asyncio
import json
from unittest.mock import patch, MagicMock
from backend.services.analytics_store import (
    record_campaign,
    record_prediction,
    get_overview_metrics,
    get_model_performance,
    get_city_analytics,
    get_business_analytics,
    get_cultural_safety_trend,
    get_daily_campaign_counts,
    get_cached_dashboard_charts,
    get_dashboard_charts,
    _decode_hash,
    _tenant_actors,
)


@pytest_asyncio.fixture(autouse=True)
async def reset_store():
    """Reset the per-tenant actors before each test."""
    # Clear all actors and stop their worker tasks
    for actor in list(_tenant_actors.values()):
        await actor.stop()
    _tenant_actors.clear()
    yield
    # Cleanup after test
    for actor in list(_tenant_actors.values()):
        await actor.stop()
    _tenant_actors.clear()


def test_decode_hash():
    """Test Redis hash decoding logic."""
    raw = {b"key1": b"1.5", b"key2": b"invalid"}
    decoded = _decode_hash(raw)
    assert decoded["key1"] == 1.5
    assert decoded["key2"] == 0.0
    assert _decode_hash(None) == {}


@pytest.mark.asyncio
@patch("backend.services.analytics_store._get_redis")
async def test_record_campaign_memory_fallback(mock_get_redis):
    """Test campaign recording with memory fallback using actor model."""
    mock_get_redis.return_value = None

    await record_campaign(
        tenant_id="default",
        city="Mumbai",
        business_type="Retail",
        cultural_score=0.95,
        expected_roi=2.5,
    )

    # Verify via actor
    from backend.services.analytics_store import _get_tenant_actor

    actor = await _get_tenant_actor("default")
    assert actor.store.total_campaigns == 1
    assert actor.store.cumulative_cultural_score == 0.95
    assert actor.store.city_campaign_counts["mumbai"] == 1
    assert actor.store.business_campaign_counts["retail"] == 1


@pytest.mark.asyncio
@patch("backend.services.analytics_store._get_redis")
async def test_record_campaign_redis(mock_get_redis):
    """Test campaign recording with Redis."""
    mock_client = MagicMock()
    mock_pipe = MagicMock()
    mock_client.pipeline.return_value = mock_pipe
    mock_get_redis.return_value = mock_client

    await record_campaign(
        tenant_id="default",
        city="Mumbai",
        business_type="Retail",
        cultural_score=0.8,
        expected_roi=1.5,
    )

    # Verify pipeline calls with tenant-scoped keys
    mock_pipe.hincrby.assert_called()
    mock_pipe.execute.assert_called_once()


@pytest.mark.asyncio
@patch("backend.services.analytics_store._get_redis")
async def test_get_overview_metrics_memory(mock_get_redis):
    """Test overview metrics from actor store."""
    mock_get_redis.return_value = None

    # Seed data via actor
    await record_campaign(
        tenant_id="default",
        city="Mumbai",
        business_type="Retail",
        cultural_score=0.9,
        expected_roi=2.5,
    )
    await record_campaign(
        tenant_id="default",
        city="Delhi",
        business_type="Tech",
        cultural_score=0.9,
        expected_roi=2.5,
    )

    metrics = await get_overview_metrics(tenant_id="default")
    assert metrics["totalCampaigns"] == 2
    assert metrics["avg_cultural_safety_score"] == 0.9


@pytest.mark.asyncio
@patch("backend.services.analytics_store._get_redis")
async def test_get_city_analytics_and_business(mock_get_redis):
    """Test city and business analytics (actor path)."""
    mock_get_redis.return_value = None

    # Seed data via actor
    await record_campaign(
        tenant_id="default",
        city="Delhi",
        business_type="Tech",
        cultural_score=0.9,
        expected_roi=25.0,
    )
    for _ in range(9):
        await record_campaign(
            tenant_id="default",
            city="Delhi",
            business_type="Tech",
            cultural_score=0.9,
            expected_roi=25.0,
        )
    for _ in range(5):
        await record_campaign(
            tenant_id="default",
            city="Mumbai",
            business_type="Retail",
            cultural_score=0.8,
            expected_roi=20.0,
        )

    city_stats = await get_city_analytics(tenant_id="default", city="Delhi")
    assert city_stats["total_campaigns"] == 10
    assert city_stats["avg_roi"] == 25.0

    bus_stats = await get_business_analytics(
        tenant_id="default", business_type="Retail"
    )
    assert bus_stats["total_campaigns"] == 5
    assert bus_stats["avg_roi"] == 20.0


@patch("backend.services.analytics_store._get_redis")
def test_trends_synthetic_fallback(mock_get_redis):
    """Test trend functions fallback to synthetic data."""
    mock_get_redis.return_value = None

    trends = get_cultural_safety_trend(tenant_id="default", days=3)
    assert len(trends) == 3
    assert "score" in trends[0]

    daily = get_daily_campaign_counts(tenant_id="default", days=2)
    assert len(daily) == 2
    assert "count" in daily[0]


@patch("backend.services.analytics_store._get_redis")
def test_cached_dashboard_charts(mock_get_redis):
    """Test dashboard charts caching logic."""
    mock_client = MagicMock()
    mock_get_redis.return_value = mock_client

    # 1. Cache hit
    mock_client.get.return_value = json.dumps({"test": "data"})
    result = get_cached_dashboard_charts(tenant_id="default")
    assert result == {"test": "data"}

    # 2. Cache miss
    mock_client.get.return_value = None
    with patch("backend.services.analytics_store.get_dashboard_charts") as mock_gen:
        mock_gen.return_value = {"fresh": "data"}
        result = get_cached_dashboard_charts(tenant_id="default")
        assert result == {"fresh": "data"}
        mock_client.setex.assert_called_once()


@pytest.mark.asyncio
@patch("backend.services.analytics_store._get_redis")
async def test_record_prediction_redis(mock_get_redis):
    """Test record_prediction with Redis path."""
    mock_client = MagicMock()
    mock_pipe = MagicMock()
    mock_client.pipeline.return_value = mock_pipe
    mock_get_redis.return_value = mock_client

    await record_prediction(
        tenant_id="default",
        city="Pune",
        business_type="SME",
        predicted_uplift=0.1,
        confidence=0.9,
    )
    mock_pipe.hincrby.assert_called()
    mock_pipe.execute.assert_called_once()


@pytest.mark.asyncio
@patch("backend.services.analytics_store._get_redis")
async def test_get_overview_metrics_redis(mock_get_redis):
    """Test overview metrics with Redis path."""
    mock_client = MagicMock()
    mock_get_redis.return_value = mock_client
    mock_client.hgetall.return_value = {
        b"total_predictions": b"10",
        b"total_campaigns": b"5",
        b"sum_cultural_score": b"4.5",
    }

    metrics = await get_overview_metrics(tenant_id="default")
    assert metrics["totalPredictions"] == 10
    assert metrics["totalCampaigns"] == 5
    assert metrics["avg_cultural_safety_score"] == 0.9


@pytest.mark.asyncio
@patch("backend.services.analytics_store._get_redis")
async def test_get_model_performance_redis(mock_get_redis):
    """Test model performance with Redis path."""
    mock_client = MagicMock()
    mock_get_redis.return_value = mock_client
    mock_client.hgetall.return_value = {
        b"total_predictions": b"10",
        b"sum_prediction_confidence": b"9.0",
        b"total_campaigns": b"5",
        b"sum_cultural_score": b"4.0",
    }

    perf = await get_model_performance(tenant_id="default")
    assert perf["festival_prediction"]["accuracy"] == 0.9
    assert perf["cultural_safety"]["accuracy"] == 0.8


@pytest.mark.asyncio
@patch("backend.services.analytics_store._get_redis")
async def test_get_city_business_analytics_redis(mock_get_redis):
    """Test city/business analytics with Redis path."""
    mock_client = MagicMock()
    mock_get_redis.return_value = mock_client
    # Mock returns dict with city/business key and _roi suffix for ROI
    mock_client.hgetall.return_value = {b"mumbai": b"2", b"mumbai_roi": b"6.0"}

    city_stats = await get_city_analytics(tenant_id="default", city="Mumbai")
    assert city_stats["total_campaigns"] == 2
    assert city_stats["avg_roi"] == 3.0

    mock_client.hgetall.return_value = {b"retail": b"2", b"retail_roi": b"6.0"}
    bus_stats = await get_business_analytics(
        tenant_id="default", business_type="Retail"
    )
    assert bus_stats["total_campaigns"] == 2
    assert bus_stats["avg_roi"] == 3.0


@patch("backend.services.analytics_store._get_redis")
def test_trends_redis_path(mock_get_redis):
    """Test trend functions with Redis data."""
    mock_client = MagicMock()
    mock_get_redis.return_value = mock_client

    # Cultural trend
    mock_client.zrevrange.return_value = [(b"2026-03-15:0.9", 1234567890)]
    trends = get_cultural_safety_trend(tenant_id="default")
    assert len(trends) == 1
    assert trends[0]["score"] == 90.0

    # Daily counts
    mock_client.hgetall.return_value = {b"campaign_count": b"5"}
    daily = get_daily_campaign_counts(tenant_id="default", days=1)
    assert daily[0]["count"] == 5


@patch("backend.services.analytics_store.get_cultural_safety_trend")
@patch("backend.services.analytics_store.get_daily_campaign_counts")
@patch("backend.services.analytics_store._get_redis")
@pytest.mark.asyncio
async def test_get_dashboard_charts_orchestration(
    mock_get_redis, mock_daily, mock_cultural
):
    """Test dashboard charts orchestration."""
    mock_get_redis.return_value = None  # Use memory path for city/business
    mock_cultural.return_value = []
    mock_daily.return_value = []

    # Record a campaign through the proper async API to populate actor store
    await record_campaign(
        tenant_id="default",
        city="Mumbai",
        business_type="Retail",
        cultural_score=0.9,
        expected_roi=2.0,
    )

    charts = await get_dashboard_charts(tenant_id="default")
    assert "cultural_safety_trend" in charts
    assert len(charts["city_distribution"]) > 0
    assert charts["city_distribution"][0]["name"] == "Mumbai"
    assert len(charts["business_roi"]) > 0
    assert charts["business_roi"][0]["roi"] == 2.0


@patch("backend.services.analytics_store.get_cultural_safety_trend")
@patch("backend.services.analytics_store.get_daily_campaign_counts")
@patch("backend.services.analytics_store._get_redis")
@pytest.mark.asyncio
async def test_dashboard_distribution_redis(mock_get_redis, mock_daily, mock_cultural):
    """Test dashboard distributions via Redis path."""
    mock_cultural.return_value = []
    mock_daily.return_value = []
    mock_client = MagicMock()
    mock_get_redis.return_value = mock_client

    # Mock cities and settings
    with patch("backend.services.config_loader.load_cities") as mock_cities, patch(
        "config.settings.get_settings"
    ) as mock_settings:
        mock_cities.return_value = {"Mumbai": {}}
        mock_set_obj = MagicMock()
        mock_set_obj.target_business_types = ["Retail"]
        mock_settings.return_value = mock_set_obj

        # side_effect: city counts with city_key and city_key_roi format
        def mock_hgetall(key):
            key_str = key.decode() if isinstance(key, bytes) else str(key)
            if "city" in key_str.lower():
                return {b"mumbai": b"10", b"mumbai_roi": b"30.0"}
            elif "business" in key_str.lower():
                return {b"retail": b"5", b"retail_roi": b"15.0"}
            return {}

        mock_client.hgetall.side_effect = mock_hgetall

        charts = await get_dashboard_charts(tenant_id="default")

        assert charts["city_distribution"][0]["name"] == "Mumbai"
        assert charts["city_distribution"][0]["value"] == 10
        assert charts["business_roi"][0]["roi"] == 3.0


@pytest.mark.asyncio
@patch("backend.services.analytics_store.get_redis_client")
async def test_redis_error_handling(mock_redis_client):
    """Test explicit Redis exceptions for coverage."""
    mock_client = MagicMock()
    mock_redis_client.return_value = mock_client

    # record_campaign Redis Exception - falls back to actor
    mock_client.pipeline.side_effect = Exception("Pipeline Fail")
    await record_campaign(
        tenant_id="default",
        city="a",
        business_type="b",
        cultural_score=0.5,
        expected_roi=1.0,
    )
    from backend.services.analytics_store import _get_tenant_actor

    actor = await _get_tenant_actor("default")
    assert actor.store.total_campaigns == 1

    # get_overview_metrics Redis Exception
    mock_client.hgetall.side_effect = Exception("HGETALL Fail")
    metrics = await get_overview_metrics(tenant_id="default")
    assert metrics["totalCampaigns"] == 1


@pytest.mark.asyncio
async def test_get_model_performance_exception():
    """Test get_model_performance error path."""
    with patch("backend.services.analytics_store._get_redis") as mock_get:
        mock_client = MagicMock()
        mock_get.return_value = mock_client
        mock_client.hgetall.side_effect = Exception("HGETALL Fail")

        # Should fallback to actor store
        perf = await get_model_performance(tenant_id="default")
        assert "festival_prediction" in perf


def test_get_ab_testing_results():
    """Verify A/B testing structure."""
    from backend.services.analytics_store import get_ab_testing_results

    res = get_ab_testing_results(tenant_id="default")
    assert res["active_tests"] == 1
    assert len(res["experiments"]) == 1
