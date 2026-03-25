"""Targeted coverage for analytics_store.py."""
import pytest
from unittest.mock import MagicMock, patch
from backend.services.analytics_store import (
    record_campaign,
    record_prediction,
    get_overview_metrics,
    get_model_performance,
    get_city_analytics,
    get_business_analytics,
    get_cultural_safety_trend,
    get_daily_campaign_counts,
    get_dashboard_charts,
    invalidate_dashboard_cache,
    delete_user_analytics,
    _decode_hash,
    _STORE
)


class TestAnalyticsStoreCoverage:

    def setup_method(self):
        # Reset memory store before each test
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

    def test_decode_hash_handles_bytes(self):
        raw = {b"count": b"10", b"sum": b"45.5"}
        decoded = _decode_hash(raw)
        assert decoded["count"] == 10.0
        assert decoded["sum"] == 45.5

    def test_decode_hash_handles_invalid_floats(self):
        raw = {"count": "not-a-float"}
        decoded = _decode_hash(raw)
        assert decoded["count"] == 0.0

    def test_record_campaign_memory_fallback(self):
        with patch("backend.services.analytics_store.get_redis_client", return_value=None):
            record_campaign(
                city="Jaipur",
                business_type="Retail",
                cultural_score=0.95,
                expected_roi=4.2
            )
            assert _STORE.total_campaigns == 1
            assert _STORE.city_campaign_counts["jaipur"] == 1
            assert _STORE.business_campaign_counts["retail"] == 1

    def test_record_prediction_memory_fallback(self):
        with patch("backend.services.analytics_store.get_redis_client", return_value=None):
            record_prediction(
                city="Mumbai",
                business_type="Fashion",
                predicted_uplift=15.5,
                confidence=0.88
            )
            assert _STORE.total_predictions == 1
            assert _STORE.cumulative_prediction_confidence == 0.88

    def test_get_overview_metrics_memory(self):
        with patch("backend.services.analytics_store.get_redis_client", return_value=None):
            _STORE.total_campaigns = 2
            _STORE.cumulative_cultural_score = 1.8
            metrics = get_overview_metrics()
            assert metrics["totalCampaigns"] == 2
            assert metrics["avg_cultural_safety_score"] == 0.9

    def test_get_model_performance_memory(self):
        with patch("backend.services.analytics_store.get_redis_client", return_value=None):
            _STORE.total_predictions = 1
            _STORE.cumulative_prediction_confidence = 0.8
            perf = get_model_performance()
            assert perf["festival_prediction"]["accuracy"] == 0.8

    def test_get_city_analytics_memory(self):
        with patch("backend.services.analytics_store.get_redis_client", return_value=None):
            _STORE.city_campaign_counts["delhi"] = 10
            _STORE.city_roi_sum["delhi"] = 50.0
            analytics = get_city_analytics("Delhi")
            assert analytics["total_campaigns"] == 10
            assert analytics["avg_roi"] == 5.0

    def test_get_business_analytics_memory(self):
        with patch("backend.services.analytics_store.get_redis_client", return_value=None):
            _STORE.business_campaign_counts["jewelry"] = 5
            _STORE.business_roi_sum["jewelry"] = 25.0
            analytics = get_business_analytics("Jewelry")
            assert analytics["total_campaigns"] == 5
            assert analytics["avg_roi"] == 5.0

    def test_get_cultural_safety_trend_fallback(self):
        with patch("backend.services.analytics_store.get_redis_client", return_value=None):
            trend = get_cultural_safety_trend(days=3)
            assert len(trend) == 3
            assert "score" in trend[0]

    def test_get_daily_campaign_counts_fallback(self):
        with patch("backend.services.analytics_store.get_redis_client", return_value=None):
            counts = get_daily_campaign_counts(days=5)
            assert len(counts) == 5
            assert "count" in counts[0]

    def test_invalidate_dashboard_cache(self):
        mock_redis = MagicMock()
        with patch("backend.services.analytics_store.get_redis_client", return_value=mock_redis):
            invalidate_dashboard_cache()
            assert mock_redis.delete.called

    @pytest.mark.asyncio
    async def test_delete_user_analytics_redis(self):
        mock_redis = MagicMock()
        with patch("backend.services.analytics_store.get_redis_client", return_value=mock_redis):
            result = await delete_user_analytics("user_123")
            assert result is True
            assert mock_redis.flushdb.called

    def test_get_dashboard_charts_memory(self):
         with patch("backend.services.analytics_store.get_redis_client", return_value=None):
             charts = get_dashboard_charts()
             assert "cultural_safety_trend" in charts
             assert "city_distribution" in charts
