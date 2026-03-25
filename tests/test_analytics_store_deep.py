"""Deep tests for remaining coverage gaps in analytics_store.py."""

import pytest  # type: ignore
import json
from unittest.mock import patch, MagicMock
from backend.services.analytics_store import (  # type: ignore
    record_prediction,
    get_city_analytics,
    get_business_analytics,
    get_cultural_safety_trend,
    get_cached_dashboard_charts,
    invalidate_dashboard_cache,
    get_dashboard_charts,
    delete_user_analytics,
    _STORE,
)

def test_record_prediction_redis_exception():
    """Cover lines 148-149."""
    initial_count = _STORE.total_predictions
    with patch("backend.services.analytics_store._get_redis") as mock_redis:
        mock_client = MagicMock()
        mock_client.pipeline.side_effect = Exception("Redis crash")
        mock_redis.return_value = mock_client
        
        record_prediction(
            city="Jaipur", 
            business_type="Retail", 
            predicted_uplift=10.0, 
            confidence=0.9
        )
        assert _STORE.total_predictions == initial_count + 1

def test_get_city_analytics_redis_exception():
    """Cover lines 289-290."""
    with patch("backend.services.analytics_store._get_redis") as mock_redis:
        mock_client = MagicMock()
        mock_client.hgetall.side_effect = Exception("Redis crash")
        mock_redis.return_value = mock_client
        
        _STORE.city_campaign_counts["test_city"] = 5
        res = get_city_analytics("test_city")
        assert res["total_campaigns"] == 5

def test_get_business_analytics_redis_exception():
    """Cover lines 316-317."""
    with patch("backend.services.analytics_store._get_redis") as mock_redis:
        mock_client = MagicMock()
        mock_client.hgetall.side_effect = Exception("Redis crash")
        mock_redis.return_value = mock_client
        
        _STORE.business_campaign_counts["retail"] = 10
        res = get_business_analytics("retail")
        assert res["total_campaigns"] == 10

def test_get_cultural_safety_trend_value_error_and_exception():
    """Cover lines 352-353, 371-373."""
    with patch("backend.services.analytics_store._get_redis") as mock_redis:
        mock_client = MagicMock()
        # Mock ValueError (Line 352-353)
        mock_client.zrevrange.return_value = [
            (b"2026-10-30:invalid_float", 123456789)
        ]
        mock_redis.return_value = mock_client
        res = get_cultural_safety_trend(days=7)
        assert res == [] # Since ValueError happens, entry is skipped, no trend data pushed if list is empty, returns [-days:] => []

        # Mock Exception (Line 371-373)
        mock_client.zrevrange.side_effect = Exception("Redis crash")
        res2 = get_cultural_safety_trend(days=7)
        assert res2 == []

def test_get_cached_dashboard_charts_exception():
    """Cover lines 446-448."""
    with patch("backend.services.analytics_store._get_redis") as mock_redis:
        with patch("backend.services.analytics_store.get_dashboard_charts") as mock_get_dash:
            mock_client = MagicMock()
            mock_client.get.side_effect = Exception("Cache get error")
            mock_redis.return_value = mock_client
            mock_get_dash.return_value = {"status": "ok"}
            
            res = get_cached_dashboard_charts()
            assert res == {"status": "ok"}

def test_invalidate_dashboard_cache_exception():
    """Cover lines 459-463."""
    with patch("backend.services.analytics_store._get_redis") as mock_redis:
        mock_client = MagicMock()
        mock_client.delete.side_effect = Exception("Cache delete error")
        mock_redis.return_value = mock_client
        
        try:
            invalidate_dashboard_cache()
            assert True # Expected to pass gracefully
        except Exception:
            pytest.fail("Should have caught exception gracefully")

def test_get_dashboard_charts_client_pass_condition():
    """Cover line 509: if client and not city_data: pass"""
    with patch("backend.services.analytics_store._get_redis") as mock_redis:
        mock_client = MagicMock()
        mock_redis.return_value = mock_client
        
        # We need city_data to be empty inside the try block
        # the try block iterates `for city in known_cities: ...`
        with patch("backend.services.config_loader.load_cities", return_value={}):
            # load_cities returns {}, so known_cities is empty
            # city_data will be []
            # Then if client and not city_data: pass
            res = get_dashboard_charts()
            assert "business_roi" in res

@pytest.mark.asyncio
async def test_delete_user_analytics():
    """Cover line 587"""
    res = await delete_user_analytics("user123")
    assert res is True

@pytest.mark.asyncio
async def test_get_user_analytics():
    """Cover line 582"""
    from backend.services.analytics_store import get_user_analytics  # type: ignore
    res = await get_user_analytics("user123")
    assert res is None

def test_record_campaign_redis_success():
    """Cover lines 73-106."""
    from backend.services.analytics_store import record_campaign  # type: ignore
    with patch("backend.services.analytics_store._get_redis") as mock_redis:
        mock_client = MagicMock()
        mock_pipe = MagicMock()
        mock_client.pipeline.return_value = mock_pipe
        mock_redis.return_value = mock_client
        
        record_campaign(
            city="Mumbai", 
            business_type="Fashion", 
            cultural_score=0.95, 
            expected_roi=15.0
        )
        assert mock_pipe.execute.called
        assert mock_pipe.hincrby.called
        assert mock_pipe.zadd.called

def test_record_prediction_redis_success():
    """Cover lines 139-147."""
    with patch("backend.services.analytics_store._get_redis") as mock_redis:
        mock_client = MagicMock()
        mock_pipe = MagicMock()
        mock_client.pipeline.return_value = mock_pipe
        mock_redis.return_value = mock_client
        
        record_prediction(
            city="Delhi", 
            business_type="Food", 
            predicted_uplift=20.0, 
            confidence=0.88
        )
        assert mock_pipe.execute.called

def test_get_overview_metrics_redis_success():
    """Cover lines 166-188 and 30-42 (decode_hash)."""
    from backend.services.analytics_store import get_overview_metrics  # type: ignore
    with patch("backend.services.analytics_store._get_redis") as mock_redis:
        mock_client = MagicMock()
        # Mock hgetall to return byte strings for robust decoding coverage
        mock_client.hgetall.return_value = {
            b"total_predictions": b"100",
            b"total_campaigns": b"50",
            b"sum_cultural_score": b"45.0",
            b"sum_prediction_confidence": b"90.0",
            "invalid_float": "not_a_number" # Line 41-42 ValueError/TypeError
        }
        mock_redis.return_value = mock_client
        
        res = get_overview_metrics()
        assert res["totalPredictions"] == 100
        assert res["totalCampaigns"] == 50
        assert res["avg_cultural_safety_score"] == 0.9  # 45.0 / 50
        assert res["avg_prediction_accuracy"] == 0.9    # 90.0 / 100

def test_get_model_performance_redis_success():
    """Cover lines 211-257."""
    from backend.services.analytics_store import get_model_performance  # type: ignore
    with patch("backend.services.analytics_store._get_redis") as mock_redis:
        mock_client = MagicMock()
        mock_client.hgetall.return_value = {
            b"total_predictions": b"200",
            b"total_campaigns": b"100",
            b"sum_prediction_confidence": b"180.0",
            b"sum_cultural_score": b"95.0",
        }
        mock_redis.return_value = mock_client
        
        res = get_model_performance()
        assert res["festival_prediction"]["accuracy"] == 0.9
        assert res["cultural_safety"]["accuracy"] == 0.95

def test_get_city_analytics_redis_success():
    """Cover lines 281-283."""
    with patch("backend.services.analytics_store._get_redis") as mock_redis:
        mock_client = MagicMock()
        mock_client.hgetall.return_value = {
            b"count": b"10",
            b"sum_roi": b"150.0"
        }
        mock_redis.return_value = mock_client
        
        res = get_city_analytics("Mumbai")
        assert res["total_campaigns"] == 10
        assert res["avg_roi"] == 15.0

def test_get_business_analytics_redis_success():
    """Cover lines 309-311."""
    with patch("backend.services.analytics_store._get_redis") as mock_redis:
        mock_client = MagicMock()
        mock_client.hgetall.return_value = {
            b"count": b"20",
            b"sum_roi": b"400.0"
        }
        mock_redis.return_value = mock_client
        
        res = get_business_analytics("Retail")
        assert res["total_campaigns"] == 20
        assert res["avg_roi"] == 20.0

def test_get_cultural_safety_trend_redis_success():
    """Cover lines 349-351, 357-359."""
    with patch("backend.services.analytics_store._get_redis") as mock_redis:
        mock_client = MagicMock()
        # Mock successful zrevrange return value
        mock_client.zrevrange.return_value = [
            (b"2026-10-30:0.95", 123456789),
            (b"2026-10-30:0.85", 123456790),
        ]
        mock_redis.return_value = mock_client
        
        res = get_cultural_safety_trend(days=7)
        assert len(res) == 1
        assert res[0]["date"] == "2026-10-30"
        assert res[0]["score"] == 90.0 # (0.95 + 0.85) / 2 * 100
        assert res[0]["count"] == 2

def test_get_daily_campaign_counts_redis_success():
    """Cover lines 410-412."""
    from backend.services.analytics_store import get_daily_campaign_counts  # type: ignore
    with patch("backend.services.analytics_store._get_redis") as mock_redis:
        mock_client = MagicMock()
        mock_client.hgetall.return_value = {
            b"campaign_count": b"42"
        }
        mock_redis.return_value = mock_client
        
        res = get_daily_campaign_counts(days=2)
        assert len(res) == 2
        assert res[0]["count"] == 42
        assert res[1]["count"] == 42

def test_get_cached_dashboard_charts_redis_miss_and_set():
    """Cover lines 436-444 (cache miss leading to setex)."""
    with patch("backend.services.analytics_store._get_redis") as mock_redis:
        with patch("backend.services.analytics_store.get_dashboard_charts") as mock_get_dash:
            mock_client = MagicMock()
            mock_client.get.return_value = None # Cache miss
            mock_redis.return_value = mock_client
            mock_get_dash.return_value = {"fresh": "data"}
            
            res = get_cached_dashboard_charts(cache_duration=300)
            assert res == {"fresh": "data"}
            assert mock_client.setex.called

def test_get_dashboard_charts_redis_success():
    """Cover lines 488-497, 509, 524-531."""
    with patch("backend.services.analytics_store._get_redis") as mock_redis:
        with patch("backend.services.analytics_store.get_cultural_safety_trend", return_value=[]):
            with patch("backend.services.analytics_store.get_daily_campaign_counts", return_value=[]):
                with patch("backend.services.config_loader.load_cities", return_value={"jaipur": {}}):
                    from config.settings import Settings  # type: ignore
                    mock_settings = Settings()
                    mock_settings.target_business_types = ["retail"]
                    
                    with patch("config.settings.get_settings", return_value=mock_settings):
                        mock_client = MagicMock()
                        # When querying city or business, return standard data
                        mock_client.hgetall.return_value = {
                            b"count": b"5",
                            b"sum_roi": b"50.0"
                        }
                        mock_redis.return_value = mock_client
                        
                        res = get_dashboard_charts()
                        
                        assert len(res["city_distribution"]) == 1
                        assert res["city_distribution"][0]["name"] == "Jaipur"
                        assert res["city_distribution"][0]["value"] == 5
                        
                        assert len(res["business_roi"]) == 1
                        assert res["business_roi"][0]["roi"] == 10.0

def test_record_campaign_redis_exception():
    """Cover lines 105-106."""
    from backend.services.analytics_store import record_campaign  # type: ignore
    with patch("backend.services.analytics_store._get_redis") as mock_redis:
        mock_client = MagicMock()
        mock_client.pipeline.side_effect = Exception("Redis crash")
        mock_redis.return_value = mock_client
        
        record_campaign(
            city="Jaipur", 
            business_type="Retail", 
            cultural_score=0.9, 
            expected_roi=10.0
        )
        # Should gracefully handle and not raise

def test_get_overview_metrics_redis_exception():
    """Cover lines 187-188."""
    from backend.services.analytics_store import get_overview_metrics  # type: ignore
    with patch("backend.services.analytics_store._get_redis") as mock_redis:
        mock_client = MagicMock()
        mock_client.hgetall.side_effect = Exception("Redis crash")
        mock_redis.return_value = mock_client
        
        get_overview_metrics()

def test_get_model_performance_redis_exception():
    """Cover lines 243-257."""
    from backend.services.analytics_store import get_model_performance  # type: ignore
    with patch("backend.services.analytics_store._get_redis") as mock_redis:
        mock_client = MagicMock()
        mock_client.hgetall.side_effect = Exception("Redis crash")
        mock_redis.return_value = mock_client
        
        res = get_model_performance()
        assert "festival_prediction" in res

def test_get_daily_campaign_counts_redis_exception():
    """Cover lines 410-412."""
    from backend.services.analytics_store import get_daily_campaign_counts  # type: ignore
    with patch("backend.services.analytics_store._get_redis") as mock_redis:
        mock_client = MagicMock()
        mock_client.hgetall.side_effect = Exception("Redis crash")
        mock_redis.return_value = mock_client
        
        res = get_daily_campaign_counts()
        assert res == []

def test_get_cached_dashboard_charts_redis_hit():
    """Cover line 437 (cache hit)."""
    from backend.services.analytics_store import get_cached_dashboard_charts  # type: ignore
    with patch("backend.services.analytics_store._get_redis") as mock_redis:
        mock_client = MagicMock()
        import json
        mock_client.get.return_value = json.dumps({"cached": "data"})
        mock_redis.return_value = mock_client
        
        res = get_cached_dashboard_charts()
        assert res == {"cached": "data"}

def test_get_dashboard_charts_redis_exceptions():
    """Cover lines 494-497, 509, 528-531."""
    from backend.services.analytics_store import get_dashboard_charts  # type: ignore
    with patch("backend.services.analytics_store._get_redis") as mock_redis:
        with patch("backend.services.config_loader.load_cities", return_value={"jaipur": {}}):
            from config.settings import Settings  # type: ignore
            mock_settings = Settings()
            mock_settings.target_business_types = ["retail"]
            with patch("config.settings.get_settings", return_value=mock_settings):
                mock_client = MagicMock()
                # Mock hgetall to always raise Exception to hit the exception blocks
                mock_client.hgetall.side_effect = Exception("Redis crash")
                mock_redis.return_value = mock_client
                
                res = get_dashboard_charts()
                # Should fallback to memory gracefully
                assert "city_distribution" in res

