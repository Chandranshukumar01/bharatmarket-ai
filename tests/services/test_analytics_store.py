"""Unit tests for Analytics Store."""

import pytest
import json
import asyncio
from unittest.mock import patch, MagicMock, AsyncMock
from datetime import datetime
from backend.services.analytics_store import (
    record_campaign, record_prediction, get_overview_metrics,
    get_model_performance, get_city_analytics, get_business_analytics,
    get_cultural_safety_trend, get_daily_campaign_counts,
    get_cached_dashboard_charts, invalidate_dashboard_cache,
    get_dashboard_charts, _decode_hash, _STORE
)

@pytest.fixture(autouse=True)
def reset_store():
    """Reset the global memory store before each test."""
    _STORE.total_predictions = 0
    _STORE.total_campaigns = 0
    _STORE.cumulative_cultural_score = 0.0
    _STORE.cumulative_expected_roi = 0.0
    _STORE.cumulative_prediction_confidence = 0.0
    _STORE.cumulative_predicted_uplift = 0.0
    _STORE.city_campaign_counts.clear()
    _STORE.city_roi_sum.clear()
    _STORE.business_campaign_counts.clear()
    _STORE.business_roi_sum.clear()

def test_decode_hash():
    """Test Redis hash decoding logic."""
    raw = {b"key1": b"1.5", b"key2": b"invalid"}
    decoded = _decode_hash(raw)
    assert decoded["key1"] == 1.5
    assert decoded["key2"] == 0.0
    assert _decode_hash(None) == {}

@patch("backend.services.analytics_store._get_redis")
def test_record_campaign_memory_fallback(mock_get_redis):
    """Test campaign recording with memory fallback."""
    mock_get_redis.return_value = None
    
    record_campaign(
        city="Mumbai", 
        business_type="Retail", 
        cultural_score=0.95, 
        expected_roi=2.5
    )
    
    assert _STORE.total_campaigns == 1
    assert _STORE.cumulative_cultural_score == 0.95
    assert _STORE.city_campaign_counts["mumbai"] == 1
    assert _STORE.business_campaign_counts["retail"] == 1

@patch("backend.services.analytics_store._get_redis")
def test_record_campaign_redis(mock_get_redis):
    """Test campaign recording with Redis."""
    mock_client = MagicMock()
    mock_pipe = MagicMock()
    mock_client.pipeline.return_value = mock_pipe
    mock_get_redis.return_value = mock_client
    
    record_campaign(
        city="Mumbai", 
        business_type="Retail", 
        cultural_score=0.8, 
        expected_roi=1.5
    )
    
    mock_pipe.hincrby.assert_any_call("analytics:totals", "total_campaigns", 1)
    mock_pipe.execute.assert_called_once()
    # Ensure memory store was NOT updated (return after redis success)
    assert _STORE.total_campaigns == 0

@patch("backend.services.analytics_store._get_redis")
def test_get_overview_metrics_memory(mock_get_redis):
    """Test overview metrics from memory store."""
    mock_get_redis.return_value = None
    
    _STORE.total_campaigns = 2
    _STORE.total_predictions = 1
    _STORE.cumulative_cultural_score = 1.8 # avg 0.9
    _STORE.cumulative_prediction_confidence = 0.85
    
    metrics = get_overview_metrics()
    assert metrics["totalCampaigns"] == 2
    assert metrics["avg_cultural_safety_score"] == 0.9
    assert metrics["avg_prediction_accuracy"] == 0.85

@patch("backend.services.analytics_store._get_redis")
def test_get_city_analytics_and_business(mock_get_redis):
    """Test city and business analytics (memory path)."""
    mock_get_redis.return_value = None
    
    _STORE.city_campaign_counts["delhi"] = 10
    _STORE.city_roi_sum["delhi"] = 25.0 # avg 2.5
    
    _STORE.business_campaign_counts["tech"] = 5
    _STORE.business_roi_sum["tech"] = 20.0 # avg 4.0
    
    city_stats = get_city_analytics("Delhi")
    assert city_stats["total_campaigns"] == 10
    assert city_stats["avg_roi"] == 2.5
    
    bus_stats = get_business_analytics("tech")
    assert bus_stats["total_campaigns"] == 5
    assert bus_stats["avg_roi"] == 4.0

@patch("backend.services.analytics_store._get_redis")
def test_trends_synthetic_fallback(mock_get_redis):
    """Test trend functions fallback to synthetic data."""
    mock_get_redis.return_value = None
    
    trends = get_cultural_safety_trend(days=3)
    assert len(trends) == 3
    assert "score" in trends[0]
    
    daily = get_daily_campaign_counts(days=2)
    assert len(daily) == 2
    assert "count" in daily[0]

@patch("backend.services.analytics_store._get_redis")
def test_cached_dashboard_charts(mock_get_redis):
    """Test dashboard charts caching logic."""
    mock_client = MagicMock()
    mock_get_redis.return_value = mock_client
    
    # 1. Cache hit
    mock_client.get.return_value = json.dumps({"test": "data"})
    result = get_cached_dashboard_charts()
    assert result == {"test": "data"}
    
    # 2. Cache miss
    mock_client.get.return_value = None
    with patch("backend.services.analytics_store.get_dashboard_charts") as mock_gen:
        mock_gen.return_value = {"fresh": "data"}
        result = get_cached_dashboard_charts()
        assert result == {"fresh": "data"}
        mock_client.setex.assert_called_once()

@patch("backend.services.analytics_store._get_redis")
def test_record_prediction_redis(mock_get_redis):
    """Test record_prediction with Redis path."""
    mock_client = MagicMock()
    mock_pipe = MagicMock()
    mock_client.pipeline.return_value = mock_pipe
    mock_get_redis.return_value = mock_client
    
    record_prediction(city="Pune", business_type="SME", predicted_uplift=0.1, confidence=0.9)
    mock_pipe.hincrby.assert_called()
    mock_pipe.execute.assert_called_once()
    assert _STORE.total_predictions == 0

@patch("backend.services.analytics_store._get_redis")
def test_get_overview_metrics_redis(mock_get_redis):
    """Test overview metrics with Redis path."""
    mock_client = MagicMock()
    mock_get_redis.return_value = mock_client
    mock_client.hgetall.return_value = {
        b"total_predictions": b"10",
        b"total_campaigns": b"5",
        b"sum_cultural_score": b"4.5"
    }
    
    metrics = get_overview_metrics()
    assert metrics["totalPredictions"] == 10
    assert metrics["totalCampaigns"] == 5
    assert metrics["avg_cultural_safety_score"] == 0.9

@patch("backend.services.analytics_store._get_redis")
def test_get_model_performance_redis(mock_get_redis):
    """Test model performance with Redis path."""
    mock_client = MagicMock()
    mock_get_redis.return_value = mock_client
    mock_client.hgetall.return_value = {
        b"total_predictions": b"10",
        b"sum_prediction_confidence": b"9.0",
        b"total_campaigns": b"5",
        b"sum_cultural_score": b"4.0"
    }
    
    perf = get_model_performance()
    assert perf["festival_prediction"]["accuracy"] == 0.9
    assert perf["cultural_safety"]["accuracy"] == 0.8

@patch("backend.services.analytics_store._get_redis")
def test_get_city_business_analytics_redis(mock_get_redis):
    """Test city/business analytics with Redis path."""
    mock_client = MagicMock()
    mock_get_redis.return_value = mock_client
    mock_client.hgetall.return_value = {b"count": b"2", b"sum_roi": b"6.0"}
    
    city_stats = get_city_analytics("Mumbai")
    assert city_stats["total_campaigns"] == 2
    assert city_stats["avg_roi"] == 3.0
    
    bus_stats = get_business_analytics("Retail")
    assert bus_stats["total_campaigns"] == 2
    assert bus_stats["avg_roi"] == 3.0

@patch("backend.services.analytics_store._get_redis")
def test_trends_redis_path(mock_get_redis):
    """Test trend functions with Redis data."""
    mock_client = MagicMock()
    mock_get_redis.return_value = mock_client
    
    # Cultural trend
    mock_client.zrevrange.return_value = [(b"2026-03-15:0.9", 1234567890)]
    trends = get_cultural_safety_trend()
    assert len(trends) == 1
    assert trends[0]["score"] == 90.0
    
    # Daily counts
    mock_client.hgetall.return_value = {b"campaign_count": b"5"}
    daily = get_daily_campaign_counts(days=1)
    assert daily[0]["count"] == 5

@patch("backend.services.analytics_store.get_cultural_safety_trend")
@patch("backend.services.analytics_store.get_daily_campaign_counts")
@patch("backend.services.analytics_store._get_redis")
def test_get_dashboard_charts_orchestration(mock_get_redis, mock_daily, mock_cultural):
    """Test dashboard charts orchestration."""
    mock_get_redis.return_value = None # Use memory path for city/business
    mock_cultural.return_value = []
    mock_daily.return_value = []
    
    _STORE.city_campaign_counts["mumbai"] = 5
    _STORE.business_campaign_counts["retail"] = 3
    _STORE.business_roi_sum["retail"] = 6.0
    
    charts = get_cached_dashboard_charts()
    assert "cultural_safety_trend" in charts
    assert charts["city_distribution"][0]["name"] == "Mumbai"
    assert charts["business_roi"][0]["roi"] == 2.0

@patch("backend.services.analytics_store.get_cultural_safety_trend")
@patch("backend.services.analytics_store.get_daily_campaign_counts")
@patch("backend.services.analytics_store._get_redis")
def test_dashboard_distribution_redis(mock_get_redis, mock_daily, mock_cultural):
    """Test dashboard distributions via Redis path."""
    mock_cultural.return_value = []
    mock_daily.return_value = []
    mock_client = MagicMock()
    mock_get_redis.return_value = mock_client
    
    # Mock cities and settings
    with patch("backend.services.config_loader.load_cities") as mock_cities, \
         patch("config.settings.get_settings") as mock_settings:
        
        mock_cities.return_value = {"Mumbai": {}}
        mock_set_obj = MagicMock()
        mock_set_obj.target_business_types = ["Retail"]
        mock_settings.return_value = mock_set_obj
        
        # side_effect: first for Mumbai, second for Retail
        mock_client.hgetall.side_effect = [
            {b"count": b"10"}, # Mumbai
            {b"count": b"5", b"sum_roi": b"15"} # Retail
        ]
        
        charts = get_dashboard_charts()
        
        assert charts["city_distribution"][0]["name"] == "Mumbai"
        assert charts["business_roi"][0]["roi"] == 3.0

@patch("backend.services.analytics_store.get_redis_client")
def test_redis_error_handling(mock_redis_client):
    """Test explicit Redis exceptions for coverage."""
    mock_client = MagicMock()
    mock_redis_client.return_value = mock_client
    
    # record_campaign Redis Exception
    mock_client.pipeline.side_effect = Exception("Pipeline Fail")
    _STORE.total_campaigns = 0
    record_campaign(city="a", business_type="b", cultural_score=0.5, expected_roi=1.0)
    assert _STORE.total_campaigns == 1
    
    # get_overview_metrics Redis Exception
    mock_client.hgetall.side_effect = Exception("HGETALL Fail")
    _STORE.total_campaigns = 10
    metrics = get_overview_metrics()
    assert metrics["totalCampaigns"] == 10
    
    # dashboard Redis Exception
    with patch("backend.services.config_loader.load_cities", side_effect=Exception("Load fail")):
        charts = get_dashboard_charts()
        assert isinstance(charts, dict)

def test_get_model_performance_exception():
    """Test get_model_performance error path."""
    with patch("backend.services.analytics_store._get_redis") as mock_get:
        mock_client = MagicMock()
        mock_get.return_value = mock_client
        mock_client.hgetall.side_effect = Exception("HGETALL Fail")
        
        # Should fallback to memory store
        perf = get_model_performance()
        assert "festival_prediction" in perf



def test_get_ab_testing_results():

    """Verify A/B testing structure."""
    from backend.services.analytics_store import get_ab_testing_results
    res = get_ab_testing_results()
    assert res["active_tests"] == 1
    assert len(res["experiments"]) == 1

