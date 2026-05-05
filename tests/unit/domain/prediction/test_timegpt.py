"""Risk-based comprehensive tests for TimeGPT Service.

Risk Score: 0.84 (Time series forecasting)
Focus: Caching, rate limiting, resilience patterns
"""

import pytest
from unittest.mock import patch, AsyncMock, MagicMock
from datetime import datetime, UTC, timedelta
import time
from apps.backend.infrastructure.prediction.timegpt import (
    TimeGPTService,
    ForecastCacheEntry,
)

@pytest.fixture(autouse=True)
def mock_timegpt_deps():
    with patch("apps.backend.domain.prediction.timegpt.intelligent_cache") as mock_cache:
        mock_cache.get = AsyncMock(return_value=None)
        mock_cache.set = AsyncMock()
        yield mock_cache


# ============================================================================
# A. FORECAST CACHING (CRITICAL)
# ============================================================================

class TestForecastCaching:
    """CRITICAL: Forecasts must be cached to avoid redundant API calls."""

    @pytest.mark.asyncio
    async def test_returns_cached_result_when_available(self):
        """
        BEHAVIOR_ID: TGPT_001
        BEHAVIOR: Must return cached result if available
        """
        service = TimeGPTService()
        
        # Prime cache
        cached_result = {"expected_uplift_percent": 20.0}
        params_hash = service._get_cache_key(1000.0, 7)
        service._cache[params_hash] = ForecastCacheEntry(
            result=cached_result,
            timestamp=time.time(),
            params_hash=params_hash
        )
        
        result = await service.forecast(historical_avg_daily_sales=1000.0, horizon_days=7)
        
        assert result["expected_uplift_percent"] == 20.0
        assert result.get("cached") is True

    @pytest.mark.asyncio
    async def test_fetches_from_api_when_not_cached(self):
        """
        BEHAVIOR_ID: TGPT_002
        BEHAVIOR: Must fetch from API when cache miss
        """
        service = TimeGPTService()
        
        with patch.object(service, '_call_timegpt_api', new_callable=AsyncMock) as mock_api:
            mock_api.return_value = {"expected_uplift_percent": 20.0, "forecast_mean": 1200.0}
            
            result = await service.forecast(historical_avg_daily_sales=1000.0, horizon_days=7)
            
            mock_api.assert_called_once()
            assert result["expected_uplift_percent"] == 20.0

    @pytest.mark.asyncio
    async def test_caches_new_results(self):
        """
        BEHAVIOR_ID: TGPT_003
        BEHAVIOR: Must cache results from API calls
        """
        service = TimeGPTService()
        
        with patch.object(service, '_call_timegpt_api', new_callable=AsyncMock) as mock_api:
            mock_api.return_value = {"expected_uplift_percent": 20.0, "forecast_mean": 1200.0}
            
            await service.forecast(historical_avg_daily_sales=1000.0, horizon_days=7)
            
            params_hash = service._get_cache_key(1000.0, 7)
            assert params_hash in service._cache


# ============================================================================
# B. RATE LIMITING
# ============================================================================

class TestRateLimiting:
    """CRITICAL: Rate limiting must prevent API quota exhaustion."""

    @pytest.mark.asyncio
    async def test_respects_rate_limit(self):
        """
        BEHAVIOR_ID: TGPT_004
        BEHAVIOR: Must not exceed rate limit
        """
        service = TimeGPTService()
        service.rate_limit_calls = 5
        service.calls_this_month = 5
        
        with patch.object(service, '_fallback_forecast', new_callable=AsyncMock) as mock_fallback:
            mock_fallback.return_value = {"expected_uplift_percent": 15.0, "model_used": "fallback"}
            
            result = await service.forecast(historical_avg_daily_sales=1000.0, horizon_days=7)
            
            # Should use fallback because rate limit reached
            assert result["model_used"] == "fallback"
            mock_fallback.assert_called_once()


# ============================================================================
# C. RESILIENCE PATTERNS
# ============================================================================

class TestResilience:
    """CRITICAL: Service must be resilient to failures."""

    @pytest.mark.asyncio
    async def test_falls_back_on_api_failure(self):
        """
        BEHAVIOR_ID: TGPT_005
        BEHAVIOR: Must fall back to heuristic forecast on API failure
        """
        service = TimeGPTService()
        
        with patch.object(service, '_call_timegpt_api', side_effect=Exception("API Down")):
            with patch.object(service, '_fallback_forecast', new_callable=AsyncMock) as mock_fallback:
                mock_fallback.return_value = {"expected_uplift_percent": 10.0, "model_used": "fallback"}
                
                result = await service.forecast(historical_avg_daily_sales=1000.0, horizon_days=7)
                
                assert result["model_used"] == "fallback"
                mock_fallback.assert_called_once()


# ============================================================================
# D. FALLBACK FORECASTS
# ============================================================================

class TestFallbackForecasts:
    """HIGH: Fallback must provide reasonable estimates."""

    @pytest.mark.asyncio
    async def test_fallback_returns_reasonable_values(self):
        """
        BEHAVIOR_ID: TGPT_006
        BEHAVIOR: Fallback forecast must be reasonable
        """
        service = TimeGPTService()
        
        result = await service._fallback_forecast(1000.0, 7)

        assert result is not None
        assert "expected_uplift_percent" in result
        assert "forecast_mean" in result


# ============================================================================
# E. CONTRACT TESTS
# ============================================================================

class TestContractCompliance:
    """API contract stability."""

    @pytest.mark.asyncio
    async def test_forecast_returns_dict(self):
        """
        BEHAVIOR_ID: TGPT_007
        BEHAVIOR: forecast must return dictionary
        """
        service = TimeGPTService()
        
        with patch.object(service, '_call_timegpt_api', new_callable=AsyncMock) as mock_api:
            mock_api.return_value = {"expected_uplift_percent": 0.0}
            
            result = await service.forecast(historical_avg_daily_sales=1000.0, horizon_days=7)

        assert isinstance(result, dict)

    def test_get_cache_key_returns_string(self):
        """
        BEHAVIOR_ID: TGPT_008
        BEHAVIOR: _get_cache_key must return string
        """
        service = TimeGPTService()
        
        hash_result = service._get_cache_key(1000.0, 7)
        assert isinstance(hash_result, str)
        assert len(hash_result) > 0
