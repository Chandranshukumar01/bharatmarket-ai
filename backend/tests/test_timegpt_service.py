import pytest
import unittest.mock as mock
from datetime import datetime
from backend.services.timegpt_service import TimeGPTClient, get_timegpt_client

@pytest.fixture
def client():
    # Mock settings to control flow
    with mock.patch("backend.services.timegpt_service.get_settings") as mock_settings:
        ms = mock.Mock()
        ms.timegpt_api_key = "test_key"
        ms.timegpt_rate_limit_calls = 10
        ms.timegpt_cache_ttl_hours = 24
        ms.timegpt_fallback_enabled = True
        ms.enable_timegpt = True
        mock_settings.return_value = ms
        yield TimeGPTClient()

def test_cache_key_generation(client):
    key1 = client._get_cache_key(50000.0, 7)
    key2 = client._get_cache_key(50000.0, 7)
    key3 = client._get_cache_key(50000.1, 7)
    assert key1 == key2
    assert key1 != key3

def test_rate_limit_check(client):
    client.rate_limit_calls = 2
    assert client._check_rate_limit() is True
    client._increment_call_count()
    assert client._check_rate_limit() is True
    client._increment_call_count()
    assert client._check_rate_limit() is False

@pytest.mark.asyncio
async def test_forecast_cache_hit(client):
    cache_key = client._get_cache_key(50000.0, 7)
    result_data = {"expected_uplift_percent": 20.0}
    client._cache_result(cache_key, result_data)
    
    res = await client.forecast(historical_avg_daily_sales=50000.0, horizon_days=7)
    assert res["cached"] is True
    assert res["expected_uplift_percent"] == 20.0

@pytest.mark.asyncio
async def test_forecast_fallback_when_disabled(client):
    client.settings.enable_timegpt = False
    with mock.patch.object(client, "_fallback_forecast", new_callable=mock.AsyncMock) as mock_fallback:
        mock_fallback.return_value = {"model": "fallback"}
        res = await client.forecast(historical_avg_daily_sales=50000.0)
        assert res["model"] == "fallback"
        mock_fallback.assert_called_once()

@pytest.mark.asyncio
async def test_heuristic_fallback(client):
    # Mock sys.modules to prevent ImportError for prophet
    import sys
    with mock.patch.dict(sys.modules, {"prophet": None}):
        res = await client._fallback_forecast(50000.0, 7)
        assert res["model_used"] == "heuristic_fallback"
        assert "expected_uplift_percent" in res

@pytest.mark.asyncio
async def test_forecast_with_calibration_smoke(client):
    """Smoke test for calibration logic."""
    with mock.patch.object(client, "forecast", new_callable=mock.AsyncMock) as mock_base:
        mock_base.return_value = {"forecast_mean": 60000.0, "model_used": "test"}
        
        with mock.patch("backend.services.indian_market_calibration.IndianMarketCalendar.calibrate_forecast") as mock_cal, \
             mock.patch("backend.services.indian_market_calibration.IndianMarketCalendar.identify_key_factors") as mock_factors, \
             mock.patch("backend.services.forecast_accuracy_tracker.get_forecast_tracker") as mock_tracker:
            
            mock_cal.return_value = ([65000.0]*7, [{"total_multiplier": 1.1}])
            mock_factors.return_value = ["diwali"]
            mock_tracker_instance = mock.Mock()
            mock_tracker_instance.record_prediction = mock.AsyncMock(return_value=1)
            mock_tracker.return_value = mock_tracker_instance
            
            res = await client.forecast_with_calibration("mumbai", "jewelry", horizon_days=7)
            assert res["city"] == "mumbai"
            assert res["calibration_applied"] is True
            assert "diwali" in res["key_factors"]
