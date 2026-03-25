"""Deep behavioral tests for TimeGPT Service.

Coverage Goal: 90%+ for timegpt_service.py
"""

import pytest
import asyncio
from datetime import datetime, timedelta
from unittest.mock import patch, MagicMock, AsyncMock
from typing import Dict, Any, List

from backend.services.timegpt_service import (
    TimeGPTClient,
    ForecastCacheEntry,
    get_timegpt_client,
    forecast_uplift,
)


# =============================================================================
# Test TimeGPTClient Initialization
# =============================================================================

def test_timegpt_client_init():
    """Test TimeGPTClient initialization (Lines 62-77)."""
    with patch("backend.services.timegpt_service.get_settings") as mock_settings:
        mock_settings.return_value.timegpt_api_key = "test_key"
        mock_settings.return_value.timegpt_rate_limit_calls = 1000
        mock_settings.return_value.timegpt_cache_ttl_hours = 24
        mock_settings.return_value.timegpt_fallback_enabled = True
        
        client = TimeGPTClient()
        
        assert client.api_key == "test_key"
        assert client.rate_limit_calls == 1000
        assert client.cache_ttl_hours == 24
        assert client.fallback_enabled is True
        assert client._cache == {}
        assert client.calls_this_month == 0


# =============================================================================
# Test _get_cache_key
# =============================================================================

def test_get_cache_key_basic():
    """Test _get_cache_key with basic params (Lines 79-98)."""
    with patch("backend.services.timegpt_service.get_settings") as mock_settings:
        mock_settings.return_value.timegpt_api_key = "test_key"
        client = TimeGPTClient()
        
        key1 = client._get_cache_key(1000.0, 7, None)
        key2 = client._get_cache_key(1000.0, 7, None)
        
        # Same params should give same key
        assert key1 == key2
        assert len(key1) == 32  # MD5 hash length


def test_get_cache_key_with_series():
    """Test _get_cache_key with historical series (Lines 89-95)."""
    with patch("backend.services.timegpt_service.get_settings") as mock_settings:
        mock_settings.return_value.timegpt_api_key = "test_key"
        client = TimeGPTClient()
        
        series = [
            {"ds": "2024-01-01", "y": 100},
            {"ds": "2024-01-02", "y": 200}
        ]
        
        key = client._get_cache_key(1000.0, 7, series)
        
        assert len(key) == 32


# =============================================================================
# Test _get_cached_result and _cache_result
# =============================================================================

def test_get_cached_result_miss():
    """Test _get_cached_result when not in cache (Lines 100-103)."""
    with patch("backend.services.timegpt_service.get_settings") as mock_settings:
        mock_settings.return_value.timegpt_api_key = "test_key"
        mock_settings.return_value.timegpt_cache_ttl_hours = 1
        client = TimeGPTClient()
        
        result = client._get_cached_result("nonexistent_key")
        
        assert result is None


def test_cache_and_get_result():
    """Test _cache_result and _get_cached_result (Lines 100-122)."""
    with patch("backend.services.timegpt_service.get_settings") as mock_settings:
        mock_settings.return_value.timegpt_api_key = "test_key"
        mock_settings.return_value.timegpt_cache_ttl_hours = 1
        client = TimeGPTClient()
        
        test_result = {"expected_uplift_percent": 20.0, "forecast_mean": 1200.0}
        
        client._cache_result("test_key", test_result)
        
        # Should retrieve from cache
        cached = client._get_cached_result("test_key")
        assert cached == test_result


def test_get_cached_result_expired():
    """Test _get_cached_result when entry expired (Lines 106-110)."""
    with patch("backend.services.timegpt_service.get_settings") as mock_settings:
        mock_settings.return_value.timegpt_api_key = "test_key"
        mock_settings.return_value.timegpt_cache_ttl_hours = 0  # Immediate expiry
        client = TimeGPTClient()
        
        test_result = {"expected_uplift_percent": 20.0}
        
        client._cache_result("expired_key", test_result)
        
        # Should be expired immediately
        cached = client._get_cached_result("expired_key")
        assert cached is None


# =============================================================================
# Test _check_rate_limit
# =============================================================================

def test_check_rate_limit_under_limit():
    """Test _check_rate_limit when under limit (Lines 124-136)."""
    with patch("backend.services.timegpt_service.get_settings") as mock_settings:
        mock_settings.return_value.timegpt_api_key = "test_key"
        mock_settings.return_value.timegpt_rate_limit_calls = 100
        client = TimeGPTClient()
        
        client.calls_this_month = 50
        
        assert client._check_rate_limit() is True


def test_check_rate_limit_at_limit():
    """Test _check_rate_limit when at limit (Lines 131-135)."""
    with patch("backend.services.timegpt_service.get_settings") as mock_settings:
        mock_settings.return_value.timegpt_api_key = "test_key"
        mock_settings.return_value.timegpt_rate_limit_calls = 100
        client = TimeGPTClient()
        
        client.calls_this_month = 100
        
        with patch("backend.services.timegpt_service.logger") as mock_logger:
            result = client._check_rate_limit()
            assert result is False


def test_check_rate_limit_month_reset():
    """Test _check_rate_limit resets monthly (Lines 127-129)."""
    with patch("backend.services.timegpt_service.get_settings") as mock_settings:
        mock_settings.return_value.timegpt_api_key = "test_key"
        client = TimeGPTClient()
        
        # Set to last month
        client._last_reset = datetime.now() - timedelta(days=35)
        client.calls_this_month = 1000
        
        # Should reset and allow more calls
        assert client._check_rate_limit() is True
        assert client.calls_this_month == 0


# =============================================================================
# Test _increment_call_count
# =============================================================================

def test_increment_call_count():
    """Test _increment_call_count (Lines 138-143)."""
    with patch("backend.services.timegpt_service.get_settings") as mock_settings:
        mock_settings.return_value.timegpt_api_key = "test_key"
        client = TimeGPTClient()
        
        client.calls_this_month = 0
        
        with patch("backend.services.timegpt_service.logger"):
            client._increment_call_count()
            
            assert client.calls_this_month == 1


# =============================================================================
# Test _build_synthetic_series
# =============================================================================

@patch("backend.services.timegpt_service.pd", None)
def test_build_synthetic_series_no_pandas():
    """Test _build_synthetic_series when pandas not available (Lines 149-151)."""
    with patch("backend.services.timegpt_service.get_settings") as mock_settings:
        mock_settings.return_value.timegpt_api_key = "test_key"
        client = TimeGPTClient()
        
        with patch("backend.services.timegpt_service.logger"):
            result = client._build_synthetic_series(1000.0, 30)
            
            assert result is None


# =============================================================================
# Test _fallback_forecast
# =============================================================================

@pytest.mark.asyncio
async def test_fallback_forecast_disabled():
    """Test _fallback_forecast when disabled (Lines 184-185)."""
    with patch("backend.services.timegpt_service.get_settings") as mock_settings:
        mock_settings.return_value.timegpt_api_key = "test_key"
        mock_settings.return_value.timegpt_fallback_enabled = False
        client = TimeGPTClient()
        
        result = await client._fallback_forecast(1000.0, 7)
        
        assert result is None


@pytest.mark.asyncio
async def test_fallback_forecast_no_prophet():
    """Test _fallback_forecast when Prophet not available (Lines 187-189)."""
    with patch("backend.services.timegpt_service.get_settings") as mock_settings:
        mock_settings.return_value.timegpt_api_key = "test_key"
        mock_settings.return_value.timegpt_fallback_enabled = True
        client = TimeGPTClient()
        
        with patch("backend.services.timegpt_service.Prophet", None):
            with patch("backend.services.timegpt_service.pd", None):
                with patch("backend.services.timegpt_service.logger"):
                    result = await client._fallback_forecast(1000.0, 7)
                    
                    assert result is not None
                    assert result["model_used"] == "heuristic_fallback"


@pytest.mark.asyncio
async def test_fallback_forecast_heuristic():
    """Test _fallback_forecast heuristic fallback (Lines 233-245)."""
    with patch("backend.services.timegpt_service.get_settings") as mock_settings:
        mock_settings.return_value.timegpt_api_key = "test_key"
        mock_settings.return_value.timegpt_fallback_enabled = True
        client = TimeGPTClient()
        
        with patch("backend.services.timegpt_service.Prophet", None):
            with patch("backend.services.timegpt_service.pd", None):
                with patch("backend.services.timegpt_service.logger"):
                    result = await client._fallback_forecast(1000.0, 7)
                    
                    assert result is not None
                    assert result["model_used"] == "heuristic_fallback"
                    assert result["confidence"] == 0.55


# =============================================================================
# Test forecast - Edge Cases
# =============================================================================

@pytest.mark.asyncio
async def test_forecast_invalid_input():
    """Test forecast with invalid input (Lines 255-257)."""
    with patch("backend.services.timegpt_service.get_settings") as mock_settings:
        mock_settings.return_value.timegpt_api_key = "test_key"
        client = TimeGPTClient()
        
        with patch("backend.services.timegpt_service.logger"):
            result = await client.forecast(historical_avg_daily_sales=0)
            
            assert result is None


@pytest.mark.asyncio
async def test_forecast_timegpt_disabled():
    """Test forecast when TimeGPT disabled (Lines 274-282)."""
    with patch("backend.services.timegpt_service.get_settings") as mock_settings:
        mock_settings.return_value.timegpt_api_key = "test_key"
        mock_settings.return_value.enable_timegpt = False
        client = TimeGPTClient()
        
        with patch.object(client, '_fallback_forecast', new_callable=AsyncMock) as mock_fallback:
            with patch("backend.services.timegpt_service.intelligent_cache.get", new_callable=AsyncMock, return_value=None):
                mock_fallback.return_value = {"expected_uplift_percent": 20.0}
                
                result = await client.forecast(historical_avg_daily_sales=1000.0, horizon_days=7)
                
                assert result is not None
                mock_fallback.assert_called_once()


@pytest.mark.asyncio
async def test_forecast_no_api_key():
    """Test forecast when no API key (Lines 284-292)."""
    with patch("backend.services.timegpt_service.get_settings") as mock_settings:
        mock_settings.return_value.timegpt_api_key = None
        mock_settings.return_value.enable_timegpt = True
        client = TimeGPTClient()
        
        with patch.object(client, '_fallback_forecast', new_callable=AsyncMock) as mock_fallback:
            with patch("backend.services.timegpt_service.intelligent_cache.get", new_callable=AsyncMock, return_value=None):
                mock_fallback.return_value = {"expected_uplift_percent": 20.0}
                
                result = await client.forecast(historical_avg_daily_sales=1000.0, horizon_days=7)
                
                assert result is not None
                mock_fallback.assert_called_once()


@pytest.mark.asyncio
async def test_forecast_rate_limit_exceeded():
    """Test forecast when rate limit exceeded (Lines 294-302)."""
    with patch("backend.services.timegpt_service.get_settings") as mock_settings:
        mock_settings.return_value.timegpt_api_key = "test_key"
        mock_settings.return_value.timegpt_rate_limit_calls = 100
        mock_settings.return_value.enable_timegpt = True
        client = TimeGPTClient()
        
        client.calls_this_month = 100  # At limit
        
        with patch.object(client, '_fallback_forecast', new_callable=AsyncMock) as mock_fallback:
            with patch("backend.services.timegpt_service.intelligent_cache.get", new_callable=AsyncMock, return_value=None):
                mock_fallback.return_value = {"expected_uplift_percent": 20.0}
                
                result = await client.forecast(historical_avg_daily_sales=1000.0, horizon_days=7)
                
                assert result is not None
                mock_fallback.assert_called_once()


# =============================================================================
# Test forecast_with_calibration - Edge Cases
# =============================================================================

@pytest.mark.asyncio
async def test_forecast_with_calibration_no_base_result():
    """Test forecast_with_calibration when base forecast fails (Lines 421-423)."""
    with patch("backend.services.timegpt_service.get_settings") as mock_settings:
        mock_settings.return_value.timegpt_api_key = "test_key"
        client = TimeGPTClient()
        
        with patch.object(client, 'forecast', new_callable=AsyncMock, return_value=None):
            with patch("backend.services.timegpt_service.logger"):
                result = await client.forecast_with_calibration(
                    city="Mumbai",
                    business_type="Retail"
                )
                
                assert result is None


# =============================================================================
# Test Global Functions
# =============================================================================

def test_get_timegpt_client_singleton():
    """Test get_timegpt_client returns singleton (Lines 505-510)."""
    with patch("backend.services.timegpt_service.get_settings") as mock_settings:
        mock_settings.return_value.timegpt_api_key = "test_key"
        
        with patch("backend.services.timegpt_service._timegpt_client", None):
            client1 = get_timegpt_client()
            client2 = get_timegpt_client()
            
            assert client1 is client2


@pytest.mark.asyncio
async def test_forecast_uplift():
    """Test forecast_uplift wrapper (Lines 514-527)."""
    with patch("backend.services.timegpt_service.get_settings") as mock_settings:
        mock_settings.return_value.timegpt_api_key = "test_key"
        
        with patch("backend.services.timegpt_service._timegpt_client", None):
            with patch.object(TimeGPTClient, 'forecast', new_callable=AsyncMock) as mock_forecast:
                mock_forecast.return_value = {"expected_uplift_percent": 20.0}
                
                result = await forecast_uplift(
                    historical_avg_daily_sales=1000.0,
                    horizon_days=7
                )
                
                assert result is not None
                mock_forecast.assert_called_once()
