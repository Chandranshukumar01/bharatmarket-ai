"""Extended TimeGPT Service Tests for improving coverage."""

import pytest
from unittest.mock import patch, MagicMock, AsyncMock
from datetime import datetime, timedelta


class TestTimeGPTClientExtended:
    """Extended tests for TimeGPT client coverage."""

    @pytest.mark.asyncio
    async def test_timegpt_client_with_cache_hit(self):
        """Test cache hit returns cached result immediately."""
        from backend.services.timegpt_service import TimeGPTClient

        client = TimeGPTClient()
        cache_key = client._get_cache_key(
            historical_avg_daily_sales=1000.0,
            horizon_days=7,
        )
        cached_result = {
            "forecast_mean": 1428.57,
            "lower_bound": 1200.0,
            "upper_bound": 1657.14,
            "confidence": 0.85,
        }
        client._cache_result(cache_key, cached_result)

        with patch(
            "backend.services.cache_manager.intelligent_cache.get",
            new_callable=AsyncMock,
        ) as mock_icache:
            mock_icache.return_value = None
            result = await client.forecast(
                historical_avg_daily_sales=1000.0,
                horizon_days=7,
            )
        assert result is not None
        assert result["forecast_mean"] == 1428.57
        assert result.get("cached") is True

    @pytest.mark.asyncio
    async def test_timegpt_rate_limiting(self):
        """Test rate limiting prevents excessive API calls."""
        from backend.services.timegpt_service import TimeGPTClient

        client = TimeGPTClient()
        # Rate limit check should return True when under limit
        assert client._check_rate_limit() is True

        # Simulate hitting the limit
        client.calls_this_month = client.rate_limit_calls
        assert client._check_rate_limit() is False

    @pytest.mark.asyncio
    async def test_timegpt_cache_key_consistency(self):
        """Test cache key generation is consistent."""
        from backend.services.timegpt_service import TimeGPTClient

        client = TimeGPTClient()

        # Same inputs should produce same key
        key1 = client._get_cache_key(historical_avg_daily_sales=1000.0, horizon_days=7)
        key2 = client._get_cache_key(historical_avg_daily_sales=1000.0, horizon_days=7)
        assert key1 == key2

        # Different inputs should produce different keys
        key3 = client._get_cache_key(historical_avg_daily_sales=1000.0, horizon_days=14)
        assert key1 != key3

    @pytest.mark.asyncio
    async def test_timegpt_with_historical_series(self):
        """Test forecast with historical data series."""
        from backend.services.timegpt_service import TimeGPTClient

        client = TimeGPTClient()

        # Create mock historical data
        historical = [
            {
                "ds": (datetime.now() - timedelta(days=i)).isoformat(),
                "y": 1000.0 + i * 10,
            }
            for i in range(30, 0, -1)
        ]

        with patch.object(
            client, "_call_timegpt_api", new_callable=AsyncMock
        ) as mock_api:
            mock_api.return_value = {
                "expected_uplift_percent": 15.0,
                "forecast_mean": 1500.0,
            }

            with patch("backend.services.timegpt_service.Prophet", MagicMock()), patch(
                "backend.services.timegpt_service.pd", MagicMock()
            ):
                result = await client.forecast(
                    historical_avg_daily_sales=1000.0,
                    horizon_days=7,
                    historical_series=historical,
                )

            assert result is not None


class TestTimeGPTFallbackChains:
    """Tests for TimeGPT fallback chain coverage."""

    @pytest.mark.asyncio
    async def test_fallback_forecast_heuristic(self):
        """Test fallback forecast returns a heuristic result."""
        from backend.services.timegpt_service import TimeGPTClient

        client = TimeGPTClient()
        client.fallback_enabled = True

        # Call _fallback_forecast directly (Prophet mocked to avoid None return)
        with patch("backend.services.timegpt_service.Prophet", MagicMock()), patch(
            "backend.services.timegpt_service.pd", MagicMock()
        ):
            result = await client._fallback_forecast(
                historical_avg_daily_sales=1000.0,
                horizon_days=7,
            )

        assert result is not None
        assert "expected_uplift_percent" in result
        assert "forecast_mean" in result
        assert result["forecast_mean"] > 0
        assert "model_used" in result

    @pytest.mark.asyncio
    async def test_forecast_uses_fallback_when_timegpt_disabled(self):
        """Test that forecast falls back when TimeGPT is disabled."""
        from backend.services.timegpt_service import TimeGPTClient

        client = TimeGPTClient()
        # TimeGPT is disabled by default (no API key in test env)
        client.fallback_enabled = True

        with patch(
            "backend.services.timegpt_service.intelligent_cache.get",
            new_callable=AsyncMock,
            return_value=None,
        ), patch("backend.services.timegpt_service.Prophet", MagicMock()), patch(
            "backend.services.timegpt_service.pd", MagicMock()
        ):
            result = await client.forecast(
                historical_avg_daily_sales=1000.0,
                horizon_days=7,
            )

        # Should return a fallback result
        assert result is not None
        assert "model_used" in result


class TestTimeGPTEdgeCases:
    """Tests for TimeGPT edge cases and error handling."""

    @pytest.mark.asyncio
    async def test_timegpt_with_zero_sales(self):
        """Test forecast with zero historical sales returns None."""
        from backend.services.timegpt_service import TimeGPTClient

        client = TimeGPTClient()

        result = await client.forecast(
            historical_avg_daily_sales=0.0,
            horizon_days=7,
        )

        # Zero sales should return None (guard clause in forecast)
        assert result is None

    @pytest.mark.asyncio
    async def test_timegpt_with_negative_sales(self):
        """Test forecast with negative sales returns None."""
        from backend.services.timegpt_service import TimeGPTClient

        client = TimeGPTClient()

        result = await client.forecast(
            historical_avg_daily_sales=-100.0,
            horizon_days=7,
        )

        assert result is None

    @pytest.mark.asyncio
    async def test_increment_call_count(self):
        """Test call count increments properly."""
        from backend.services.timegpt_service import TimeGPTClient

        client = TimeGPTClient()
        initial = client.calls_this_month
        client._increment_call_count()
        assert client.calls_this_month == initial + 1


class TestTimeGPTUtilityFunctions:
    """Tests for TimeGPT utility functions."""

    def test_get_timegpt_client_singleton(self):
        """Test get_timegpt_client returns singleton."""
        from backend.services.timegpt_service import get_timegpt_client

        client1 = get_timegpt_client()
        client2 = get_timegpt_client()
        assert client1 is client2

    @pytest.mark.asyncio
    async def test_forecast_uplift_wrapper(self):
        """Test forecast_uplift convenience function."""
        from backend.services.timegpt_service import forecast_uplift

        # forecast_uplift is a thin wrapper, should work with fallback
        result = await forecast_uplift(
            historical_avg_daily_sales=1000.0,
            horizon_days=7,
        )

        assert result is not None

    def test_build_synthetic_series(self):
        """Test synthetic series generation."""
        from backend.services.timegpt_service import TimeGPTClient

        client = TimeGPTClient()
        series = client._build_synthetic_series(avg_daily_sales=1000.0, days=10)

        if series is not None:  # pandas might not be available
            assert len(series) == 10
            assert "ds" in series.columns and "y" in series.columns
