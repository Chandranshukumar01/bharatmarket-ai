"""P0 Critical: TimeGPT forecasting resilience tests.

Failure modes:
- API timeout → forecast unavailable → business decision blocked
- Cache miss storm → API costs explode → budget overrun
- Fallback failure → no forecast at all → system outage
- Invalid time series → parsing error → crash
"""

import pytest
import asyncio
from unittest.mock import patch, MagicMock


@pytest.mark.unit
class TestTimeGPTServiceCritical:
    """Test TimeGPT forecasting resilience."""

    @pytest.mark.unit
    def test_service_initializes_with_api_key(self):
        """P0: Should initialize with API key from settings."""
        from backend.domain.prediction.timegpt import TimeGPTService

        with patch("backend.domain.prediction.timegpt.get_settings") as mock_settings:
            mock_settings.return_value = MagicMock(TIMEGPT_API_KEY="test_key")

            service = TimeGPTService()
            assert service.api_key is not None

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_forecast_uses_cache_when_available(self):
        """P0: Should return cached result to avoid API call.

        Tests caching at line 180-200.
        """
        from backend.domain.prediction.timegpt import TimeGPTService

        service = TimeGPTService()

        # Mock cache hit
        cached_result = {"forecast": [1.0, 2.0, 3.0], "model": "cached"}

        with patch.object(service, "_get_from_cache", return_value=cached_result):
            with patch.object(service, "_call_timegpt_api") as mock_api:
                result = await service.forecast_async([1, 2, 3], horizon=3)

                # API should not be called when cache hit
                mock_api.assert_not_called()
                assert result == cached_result

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_forecast_fallback_on_api_failure(self):
        """P0: Should fallback to Prophet when TimeGPT fails.

        Tests fallback at line 240-280.
        """
        from backend.domain.prediction.timegpt import TimeGPTService

        service = TimeGPTService()

        # Mock API failure
        with patch.object(
            service, "_call_timegpt_api", side_effect=Exception("API Error")
        ):
            with patch.object(service, "_fallback_forecast") as mock_fallback:
                mock_fallback.return_value = {
                    "forecast": [1.0, 2.0],
                    "model": "prophet",
                }

                result = await service.forecast_async([1, 2, 3], horizon=2)

                # Should use fallback
                mock_fallback.assert_called_once()
                assert result["model"] == "prophet"

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_forecast_handles_timeout(self):
        """P0: Should handle API timeout gracefully.

        Tests timeout at line 150-170.
        """
        from backend.domain.prediction.timegpt import TimeGPTService

        service = TimeGPTService()

        # Mock timeout
        with patch.object(
            service, "_call_timegpt_api", side_effect=asyncio.TimeoutError()
        ):
            with patch.object(service, "_fallback_forecast") as mock_fallback:
                mock_fallback.return_value = {"forecast": [1.0], "model": "fallback"}

                result = await service.forecast_async([1, 2, 3], horizon=1)

                assert "forecast" in result

    @pytest.mark.unit
    def test_cache_key_generation_deterministic(self):
        """P1: Same input should generate same cache key.

        Tests line 300-320.
        """
        from backend.domain.prediction.timegpt import generate_cache_key

        data = [1.0, 2.0, 3.0]
        params = {"horizon": 3, "model": "timegpt"}

        key1 = generate_cache_key(data, params)
        key2 = generate_cache_key(data, params)

        assert key1 == key2

    @pytest.mark.unit
    def test_cache_key_different_for_different_params(self):
        """P1: Different params should generate different keys."""
        from backend.domain.prediction.timegpt import generate_cache_key

        data = [1.0, 2.0, 3.0]

        key1 = generate_cache_key(data, {"horizon": 3})
        key2 = generate_cache_key(data, {"horizon": 7})

        assert key1 != key2


@pytest.mark.unit
class TestTimeGPTResiliencePatterns:
    """Test common TimeGPT failure patterns."""

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_handles_rate_limit_error(self):
        """P0: Should handle 429 rate limit with retry."""
        from backend.domain.prediction.timegpt import TimeGPTService

        service = TimeGPTService()

        # Simulate rate limit then success
        call_count = 0

        async def mock_api(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise Exception("429 Rate limit")
            return {"forecast": [1.0, 2.0]}

        with patch.object(service, "_call_timegpt_api", side_effect=mock_api):
            result = await service.forecast_async([1, 2, 3], horizon=2)

            assert call_count == 2  # Retried after rate limit
            assert "forecast" in result

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_handles_invalid_time_series(self):
        """P0: Should handle invalid input gracefully."""
        from backend.domain.prediction.timegpt import TimeGPTService

        service = TimeGPTService()

        # Empty data should not crash
        with patch.object(service, "_fallback_forecast") as mock_fallback:
            mock_fallback.return_value = {"forecast": [], "model": "fallback"}

            result = await service.forecast_async([], horizon=0)

            assert result is not None

    @pytest.mark.unit
    def test_prophet_fallback_when_nixtla_unavailable(self):
        """P1: Should use Prophet when Nixtla not installed.

        Tests line 34-41.
        """
        from backend.domain.prediction.timegpt import TimeGPTService

        # Simulate Nixtla not available
        with patch.dict("sys.modules", {"nixtla": None}):
            service = TimeGPTService()

            # Should still work with Prophet fallback
            assert service is not None
