"""Tests for TimeGPT Forecasting Service.

Tests cover:
- Successful async forecast with caching
- API failure fallback to Prophet/heuristics
- Rate limit handling (1000 calls/month)
- Cache TTL expiration
- Feature flag behavior
"""

import pytest
import time
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch, Mock
from typing import Any, Dict, List


# Skip all tests if optional dependencies not available
pytestmark = pytest.mark.skipif(
    not pytest.importorskip("pandas", reason="pandas not installed") or
    not pytest.importorskip("prophet", reason="prophet not installed"),
    reason="TimeGPT tests require pandas and prophet"
)


class TestTimeGPTClient:
    """Test TimeGPT client with caching and fallback."""

    @pytest.fixture
    def mock_settings(self):
        """Mock settings for testing."""
        with patch("backend.services.timegpt_service.get_settings") as mock:
            settings = MagicMock()
            settings.timegpt_api_key = "test-api-key"
            settings.timegpt_model = "timegpt-1"
            settings.enable_timegpt = True
            settings.timegpt_rate_limit_calls = 1000
            settings.timegpt_cache_ttl_hours = 24
            settings.timegpt_fallback_enabled = True
            mock.return_value = settings
            yield settings

    @pytest.fixture
    def sample_series(self) -> List[Dict[str, Any]]:
        """Sample historical time series data."""
        return [
            {"ds": "2026-01-01", "y": 100.0},
            {"ds": "2026-01-02", "y": 110.0},
            {"ds": "2026-01-03", "y": 105.0},
            {"ds": "2026-01-04", "y": 120.0},
            {"ds": "2026-01-05", "y": 115.0},
        ]

    @pytest.mark.asyncio
    async def test_successful_forecast_with_cache(self, mock_settings, sample_series):
        """Test successful forecast and cache hit on second call."""
        from backend.services.timegpt_service import TimeGPTClient

        client = TimeGPTClient()
        
        # Mock the TimeGPT API call
        mock_forecast_df = MagicMock()
        mock_forecast_df.columns = ["unique_id", "ds", "TimeGPT"]
        mock_forecast_df.__getitem__ = MagicMock(return_value=MagicMock(mean=lambda: 150.0))

        with patch("nixtla.NixtlaClient") as mock_nixtla:
            mock_instance = MagicMock()
            mock_instance.forecast.return_value = mock_forecast_df
            mock_nixtla.return_value = mock_instance

            # First call - should hit API
            result1 = await client.forecast(
                historical_avg_daily_sales=100.0,
                horizon_days=7,
                historical_series=sample_series,
            )

            assert result1 is not None
            assert "expected_uplift_percent" in result1
            assert result1.get("model_used") == "timegpt"
            assert result1.get("cached") is None  # Not from cache

            # Second call with same params - should hit cache
            result2 = await client.forecast(
                historical_avg_daily_sales=100.0,
                horizon_days=7,
                historical_series=sample_series,
            )

            assert result2 is not None
            assert result2.get("cached") is True
            # API should only be called once
            assert mock_instance.forecast.call_count == 1

    @pytest.mark.asyncio
    async def test_api_failure_fallback_to_prophet(self, mock_settings, sample_series):
        """Test Prophet fallback when TimeGPT API fails."""
        from backend.services.timegpt_service import TimeGPTClient

        client = TimeGPTClient()

        # Mock API failure
        with patch("nixtla.NixtlaClient") as mock_nixtla:
            mock_nixtla.side_effect = Exception("API Error")

            result = await client.forecast(
                historical_avg_daily_sales=100.0,
                horizon_days=7,
                historical_series=sample_series,
            )

            assert result is not None
            assert result.get("model_used") in ["prophet_fallback", "heuristic_fallback"]
            assert "expected_uplift_percent" in result
            assert "confidence" in result

    @pytest.mark.asyncio
    async def test_rate_limit_fallback(self, mock_settings, sample_series):
        """Test fallback when rate limit exceeded."""
        from backend.services.timegpt_service import TimeGPTClient

        client = TimeGPTClient()
        client._calls_this_month = 1000  # At limit
        client._last_reset = datetime.now()

        # Mock API (should not be called)
        with patch("nixtla.NixtlaClient") as mock_nixtla:
            result = await client.forecast(
                historical_avg_daily_sales=100.0,
                horizon_days=7,
                historical_series=sample_series,
            )

            assert result is not None
            # API should not be called due to rate limit
            mock_nixtla.assert_not_called()
            assert result.get("model_used") in ["prophet_fallback", "heuristic_fallback"]

    @pytest.mark.asyncio
    async def test_feature_flag_disabled(self, mock_settings, sample_series):
        """Test fallback when TimeGPT feature flag is disabled."""
        from backend.services.timegpt_service import TimeGPTClient

        mock_settings.enable_timegpt = False
        client = TimeGPTClient()

        # Mock API (should not be called)
        with patch("nixtla.NixtlaClient") as mock_nixtla:
            result = await client.forecast(
                historical_avg_daily_sales=100.0,
                horizon_days=7,
                historical_series=sample_series,
            )

            assert result is not None
            # API should not be called due to feature flag
            mock_nixtla.assert_not_called()
            assert result.get("model_used") in ["prophet_fallback", "heuristic_fallback"]

    @pytest.mark.asyncio
    async def test_cache_ttl_expiration(self, mock_settings, sample_series):
        """Test cache entry expires after TTL."""
        from backend.services.timegpt_service import TimeGPTClient

        mock_settings.timegpt_cache_ttl_hours = 0.001  # 3.6 seconds for testing
        client = TimeGPTClient()

        # Mock the TimeGPT API
        mock_forecast_df = MagicMock()
        mock_forecast_df.columns = ["unique_id", "ds", "TimeGPT"]
        mock_forecast_df.__getitem__ = MagicMock(return_value=MagicMock(mean=lambda: 150.0))

        with patch("nixtla.NixtlaClient") as mock_nixtla:
            mock_instance = MagicMock()
            mock_instance.forecast.return_value = mock_forecast_df
            mock_nixtla.return_value = mock_instance

            # First call
            await client.forecast(
                historical_avg_daily_sales=100.0,
                horizon_days=7,
                historical_series=sample_series,
            )

            # Wait for cache to expire
            time.sleep(4)

            # Second call - should hit API again (cache expired)
            await client.forecast(
                historical_avg_daily_sales=100.0,
                horizon_days=7,
                historical_series=sample_series,
            )

            # API should be called twice (cache expired)
            assert mock_instance.forecast.call_count == 2

    @pytest.mark.asyncio
    async def test_no_api_key_fallback(self, mock_settings, sample_series):
        """Test fallback when API key not configured."""
        from backend.services.timegpt_service import TimeGPTClient

        mock_settings.timegpt_api_key = ""
        client = TimeGPTClient()

        # Mock API (should not be called)
        with patch("nixtla.NixtlaClient") as mock_nixtla:
            result = await client.forecast(
                historical_avg_daily_sales=100.0,
                horizon_days=7,
                historical_series=sample_series,
            )

            assert result is not None
            mock_nixtla.assert_not_called()
            assert result.get("model_used") in ["prophet_fallback", "heuristic_fallback"]

    @pytest.mark.asyncio
    async def test_invalid_sales_value(self, mock_settings):
        """Test handling of invalid historical sales value."""
        from backend.services.timegpt_service import TimeGPTClient

        client = TimeGPTClient()

        result = await client.forecast(
            historical_avg_daily_sales=0.0,  # Invalid
            horizon_days=7,
            historical_series=[],
        )

        assert result is None

    @pytest.mark.asyncio
    async def test_synthetic_series_generation(self, mock_settings):
        """Test synthetic series generation when no historical data provided."""
        from backend.services.timegpt_service import TimeGPTClient

        client = TimeGPTClient()

        series = client._build_synthetic_series(avg_daily_sales=100.0, days=30)

        assert series is not None
        assert len(series) == 30
        assert "ds" in series[0]
        assert "y" in series[0]


class TestForecastUpliftLegacy:
    """Test legacy forecast_uplift wrapper function."""

    @pytest.fixture
    def mock_settings(self):
        """Mock settings for testing."""
        with patch("backend.services.timegpt_service.get_settings") as mock:
            settings = MagicMock()
            settings.timegpt_api_key = "test-api-key"
            settings.timegpt_model = "timegpt-1"
            settings.enable_timegpt = True
            settings.timegpt_rate_limit_calls = 1000
            settings.timegpt_cache_ttl_hours = 24
            settings.timegpt_fallback_enabled = True
            mock.return_value = settings
            yield settings

    @pytest.mark.asyncio
    async def test_legacy_wrapper_returns_result(self, mock_settings):
        """Test legacy forecast_uplift wrapper function."""
        from backend.services.timegpt_service import forecast_uplift

        # Mock Prophet fallback (since nixtla may not be installed)
        with patch("prophet.Prophet") as mock_prophet:
            mock_model = MagicMock()
            mock_future = MagicMock()
            mock_forecast = MagicMock()
            mock_forecast.tail.return_value = MagicMock(
                __getitem__=MagicMock(return_value=MagicMock(mean=lambda: 125.0))
            )
            mock_model.make_future_dataframe.return_value = mock_future
            mock_model.predict.return_value = mock_forecast
            mock_prophet.return_value = mock_model

            result = await forecast_uplift(
                historical_avg_daily_sales=100.0,
                horizon_days=7,
                historical_series=None,
            )

            assert result is not None
            assert "expected_uplift_percent" in result


class TestRateLimitTracking:
    """Test rate limit counter behavior."""

    @pytest.fixture
    def mock_settings(self):
        """Mock settings for testing."""
        with patch("backend.services.timegpt_service.get_settings") as mock:
            settings = MagicMock()
            settings.timegpt_api_key = "test-api-key"
            settings.timegpt_model = "timegpt-1"
            settings.enable_timegpt = True
            settings.timegpt_rate_limit_calls = 5  # Low limit for testing
            settings.timegpt_cache_ttl_hours = 24
            settings.timegpt_fallback_enabled = True
            mock.return_value = settings
            yield settings

    @pytest.mark.asyncio
    async def test_rate_limit_counter_increments(self, mock_settings):
        """Test that API calls increment the counter."""
        from backend.services.timegpt_service import TimeGPTClient

        client = TimeGPTClient()
        assert client._calls_this_month == 0

        mock_forecast_df = MagicMock()
        mock_forecast_df.columns = ["unique_id", "ds", "TimeGPT"]
        mock_forecast_df.__getitem__ = MagicMock(return_value=MagicMock(mean=lambda: 150.0))

        with patch("nixtla.NixtlaClient") as mock_nixtla:
            mock_instance = MagicMock()
            mock_instance.forecast.return_value = mock_forecast_df
            mock_nixtla.return_value = mock_instance

            # Make 3 calls
            for i in range(3):
                await client.forecast(
                    historical_avg_daily_sales=100.0 + i,  # Different params to avoid cache
                    horizon_days=7,
                    historical_series=None,
                )

            assert client._calls_this_month == 3

    @pytest.mark.asyncio
    async def test_rate_limit_monthly_reset(self, mock_settings):
        """Test that counter resets on month change."""
        from backend.services.timegpt_service import TimeGPTClient

        client = TimeGPTClient()
        client._calls_this_month = 100
        # Set last reset to previous month
        client._last_reset = datetime.now() - timedelta(days=35)

        # Check rate limit should trigger reset
        assert client._check_rate_limit() is True
        assert client._calls_this_month == 0
