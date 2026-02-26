"""Extended TimeGPT Service Tests for improving coverage."""

import pytest
from unittest.mock import patch, MagicMock, AsyncMock
import numpy as np
from datetime import datetime, timedelta

from backend.services.timegpt_service import (
    TimeGPTClient,
    get_timegpt_client,
    forecast_uplift,
)


class TestTimeGPTClientExtended:
    """Extended tests for TimeGPT client coverage."""

    @pytest.mark.asyncio
    async def test_timegpt_client_with_cache_hit(self):
        """Test cache hit returns cached result immediately."""
        client = TimeGPTClient()
        cache_key = client._build_cache_key(1000.0, 7)
        cached_result = {
            "mean_forecast": 1428.57,
            "lower_bound": 1200.0,
            "upper_bound": 1657.14,
            "confidence": 0.85
        }
        client._set_cache(cache_key, cached_result)

        result = await client.forecast(1000.0, 7)
        assert result is not None
        assert result["mean_forecast"] == 1428.57

    @pytest.mark.asyncio
    async def test_timegpt_rate_limiting(self):
        """Test rate limiting prevents excessive API calls."""
        client = TimeGPTClient()
        # Simulate many rapid calls
        for _ in range(5):
            await client._check_rate_limit()

        # Should still allow calls within burst limit
        assert client._call_count <= client.daily_call_limit

    @pytest.mark.asyncio
    async def test_timegpt_cache_key_consistency(self):
        """Test cache key generation is consistent."""
        client = TimeGPTClient()

        # Same inputs should produce same key
        key1 = client._build_cache_key(1000.0, 7)
        key2 = client._build_cache_key(1000.0, 7)
        assert key1 == key2

        # Different inputs should produce different keys
        key3 = client._build_cache_key(1000.0, 14)
        assert key1 != key3

    @pytest.mark.asyncio
    async def test_timegpt_with_historical_series(self):
        """Test forecast with historical data series."""
        client = TimeGPTClient()

        # Create mock historical data
        historical = [
            {"date": (datetime.now() - timedelta(days=i)).isoformat(), "sales": 1000.0 + i * 10}
            for i in range(30, 0, -1)
        ]

        with patch.object(client, '_call_timegpt_api', new_callable=AsyncMock) as mock_api:
            mock_api.return_value = {
                "mean_forecast": 1500.0,
                "lower_bound": 1300.0,
                "upper_bound": 1700.0,
                "confidence": 0.85
            }

            result = await client.forecast(
                historical_avg_daily_sales=1000.0,
                horizon_days=7,
                historical_series=historical
            )

            assert result is not None
            mock_api.assert_called_once()


class TestTimeGPTFallbackChains:
    """Tests for TimeGPT fallback chain coverage."""

    @pytest.mark.asyncio
    async def test_timegpt_to_prophet_fallback(self):
        """Test fallback to Prophet when TimeGPT fails."""
        client = TimeGPTClient()

        with patch.object(client, '_call_timegpt_api', side_effect=Exception("API Error")):
            with patch.object(client, '_prophet_forecast', new_callable=AsyncMock) as mock_prophet:
                mock_prophet.return_value = {
                    "mean_forecast": 1400.0,
                    "lower_bound": 1200.0,
                    "upper_bound": 1600.0,
                    "confidence": 0.75
                }

                result = await client.forecast(1000.0, 7)

                assert result is not None
                assert result["model_used"] == "prophet"
                mock_prophet.assert_called_once()

    @pytest.mark.asyncio
    async def test_timegpt_to_heuristic_fallback(self):
        """Test fallback to heuristic when both TimeGPT and Prophet fail."""
        client = TimeGPTClient()

        with patch.object(client, '_call_timegpt_api', side_effect=Exception("API Error")):
            with patch.object(client, '_prophet_forecast', side_effect=Exception("Prophet Error")):
                result = await client.forecast(1000.0, 7)

                assert result is not None
                assert result["model_used"] == "heuristic"
                # Heuristic should return reasonable values
                assert result["mean_forecast"] > 0

    @pytest.mark.asyncio
    async def test_prophet_forecast_calculation(self):
        """Test Prophet forecast calculation logic."""
        client = TimeGPTClient()

        result = await client._prophet_forecast(
            historical_avg_daily_sales=1000.0,
            horizon_days=7,
            historical_series=None
        )

        assert result is not None
        assert "mean_forecast" in result
        assert "lower_bound" in result
        assert "upper_bound" in result


class TestTimeGPTEdgeCases:
    """Tests for TimeGPT edge cases and error handling."""

    @pytest.mark.asyncio
    async def test_timegpt_with_zero_sales(self):
        """Test forecast with zero historical sales."""
        client = TimeGPTClient()

        result = await client.forecast(0.0, 7)

        assert result is not None
        assert result["mean_forecast"] >= 0

    @pytest.mark.asyncio
    async def test_timegpt_with_negative_horizon(self):
        """Test forecast with invalid negative horizon."""
        client = TimeGPTClient()

        with pytest.raises(ValueError):
            await client.forecast(1000.0, -1)

    @pytest.mark.asyncio
    async def test_timegpt_with_very_large_horizon(self):
        """Test forecast with very large horizon (365 days)."""
        client = TimeGPTClient()

        result = await client.forecast(1000.0, 365)

        assert result is not None
        # Forecast should be reasonable even for large horizons
        assert result["mean_forecast"] > 0


class TestTimeGPTUtilityFunctions:
    """Tests for TimeGPT utility functions."""

    def test_get_timegpt_client_singleton(self):
        """Test get_timegpt_client returns singleton."""
        client1 = get_timegpt_client()
        client2 = get_timegpt_client()
        assert client1 is client2

    @pytest.mark.asyncio
    async def test_forecast_uplift_wrapper(self):
        """Test forecast_uplift convenience function."""
        with patch('backend.services.timegpt_service.get_timegpt_client') as mock_get_client:
            mock_client = MagicMock()
            mock_client.forecast = AsyncMock(return_value={
                "mean_forecast": 1500.0,
                "confidence": 0.85
            })
            mock_get_client.return_value = mock_client

            result = await forecast_uplift(
                historical_avg_daily_sales=1000.0,
                horizon_days=7
            )

            assert result is not None
            assert result["mean_forecast"] == 1500.0
