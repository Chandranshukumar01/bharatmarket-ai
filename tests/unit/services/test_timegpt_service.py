"""Tests for TimeGPT Forecast Service - Industrial-grade coverage.

Based on actual implementation in apps/backend/domain/prediction/timegpt.py.
"""

import pytest
from unittest.mock import patch, AsyncMock
from datetime import datetime
from apps.backend.domain.prediction.timegpt import TimeGPTService, ForecastCacheEntry


@pytest.fixture
def service():
    with patch("backend.domain.prediction.timegpt.get_settings") as mock_settings:
        mock_settings.return_value.timegpt_api_key = "test-key"
        mock_settings.return_value.timegpt_rate_limit_calls = 100
        mock_settings.return_value.timegpt_cache_ttl_hours = 24
        mock_settings.return_value.timegpt_fallback_enabled = True
        mock_settings.return_value.enable_timegpt = True
        mock_settings.return_value.timegpt_model = "timegpt-1"
        yield TimeGPTService()


@pytest.mark.unit
class TestTimeGPTService:
    """Tests for TimeGPTService implementation."""

    def test_initialization_timegpt_service(self, service):
        """Test TimeGPT service initialization."""
        assert service.api_key == "test-key"
        assert service.rate_limit_calls == 100
        assert service.cache_ttl_hours == 24

    def test_get_cache_key(self, service):
        """Test generating deterministic cache keys."""
        avg_sales = 1000.0
        horizon = 7
        series = [{"ds": "2023-01-01", "y": 100}]

        key1 = service._get_cache_key(avg_sales, horizon, series)
        key2 = service._get_cache_key(avg_sales, horizon, series)

        assert key1 == key2
        assert len(key1) == 32  # MD5 hash

    def test_rate_limit_check(self, service):
        """Test rate limiting logic."""
        service.rate_limit_calls = 2
        service.calls_this_month = 1
        assert service._check_rate_limit() is True

        service.calls_this_month = 2
        assert service._check_rate_limit() is False

        # Test reset
        service._last_reset = datetime(2020, 1, 1)  # Old month
        assert service._check_rate_limit() is True
        assert service.calls_this_month == 0

    @pytest.mark.asyncio
    async def test_forecast_cache_hit(self, service):
        """Test forecast with in-memory cache hit."""
        cache_key = service._get_cache_key(100.0, 7)
        service._cache[cache_key] = ForecastCacheEntry(
            result={"forecast_mean": 120.0},
            timestamp=datetime.now().timestamp(),
            params_hash=cache_key,
        )

        # Patch Tier cache to avoid Redis hits
        with patch(
            "backend.core.cache.manager.intelligent_cache.get", return_value=None
        ):
            result = await service.forecast(
                historical_avg_daily_sales=100.0, horizon_days=7
            )

            assert result["forecast_mean"] == 120.0
            assert result["cached"] is True
            assert result["cache_tier"] == "memory"

    @pytest.mark.asyncio
    @patch(
        "backend.domain.prediction.timegpt.TimeGPTService._call_timegpt_api",
        new_callable=AsyncMock,
    )
    @patch("backend.core.cache.manager.intelligent_cache.get", new_callable=AsyncMock)
    @patch("backend.core.cache.manager.intelligent_cache.set", new_callable=AsyncMock)
    async def test_forecast_api_call(self, mock_set, mock_get, mock_call, service):
        """Test forecast with actual API call (simulated)."""
        mock_get.return_value = None
        mock_call.return_value = {
            "expected_uplift_percent": 20.0,
            "forecast_mean": 120.0,
        }

        result = await service.forecast(
            historical_avg_daily_sales=100.0, horizon_days=7
        )

        assert result["forecast_mean"] == 120.0
        assert result["model_used"] == "timegpt"
        mock_call.assert_called_once()
        mock_set.assert_called_once()

    @pytest.mark.asyncio
    @patch(
        "backend.domain.prediction.timegpt.TimeGPTService._fallback_forecast",
        new_callable=AsyncMock,
    )
    async def test_forecast_fallback_when_disabled(self, mock_fallback, service):
        """Test fallback when TimeGPT is disabled in settings."""
        service.settings.enable_timegpt = False
        mock_fallback.return_value = {
            "forecast_mean": 110.0,
            "model_used": "heuristic_fallback",
        }

        # Patch Tier cache to avoid Redis hits
        with patch(
            "backend.core.cache.manager.intelligent_cache.get", return_value=None
        ):
            result = await service.forecast(historical_avg_daily_sales=100.0)

            assert result["model_used"] == "heuristic_fallback"
            mock_fallback.assert_called_once()

    @pytest.mark.asyncio
    async def test_forecast_with_calibration(self, service):
        """Test calibrated forecast (high-level check)."""
        # Mock base forecast
        base_result = {"forecast_mean": 1000.0, "model_used": "timegpt"}

        with patch.object(service, "forecast", return_value=base_result), patch(
            "backend.domain.prediction.market_calibration.IndianMarketCalendar.calibrate_forecast"
        ) as mock_cal, patch(
            "backend.domain.prediction.market_calibration.IndianMarketCalendar.identify_key_factors"
        ) as mock_factors, patch(
            "backend.domain.prediction.forecast_tracker.get_forecast_tracker"
        ) as mock_tracker:
            mock_cal.return_value = ([1100.0] * 30, [{"total_multiplier": 1.1}])
            mock_factors.return_value = ["Diwali"]
            mock_tracker_instance = AsyncMock()
            mock_tracker.return_value = mock_tracker_instance
            mock_tracker_instance.record_prediction.return_value = "pred_123"

            result = await service.forecast_with_calibration(
                city="Mumbai",
                business_type="jewelry",
                historical_avg_daily_sales=1000.0,
            )

            assert result["city"] == "Mumbai"
            assert result["prediction_id"] == "pred_123"
            assert result["uplift_percent"] == 10.0
            assert "Diwali" in result["key_factors"]

    @pytest.mark.asyncio
    async def test_fallback_heuristic(self, service):
        """Test heuristic fallback logic."""
        service.fallback_enabled = True

        # Force fallback by making API fail or setting enabled=False
        result = await service._fallback_forecast(
            historical_avg_daily_sales=100.0, horizon_days=7
        )

        assert result["model_used"] == "heuristic_fallback"
        assert result["forecast_mean"] > 100.0
        assert 15.0 <= result["expected_uplift_percent"] <= 25.0
