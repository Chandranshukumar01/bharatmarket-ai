import pytest
import time
from unittest.mock import MagicMock, patch, AsyncMock
from datetime import datetime
import pandas as pd
from backend.services.timegpt_service import (
    TimeGPTService,
    ForecastCacheEntry,
    get_timegpt_service,
    forecast_uplift,
)
from backend.services.cache_manager import intelligent_cache


@pytest.fixture
def service():
    return TimeGPTService()


@pytest.mark.asyncio
async def test_get_cache_key_with_series(service):
    # lines 93-96
    series = [{"ds": "2023-01-01", "y": 100}, {"ds": "2023-01-02", "y": 110}]
    key = service._get_cache_key(100, 7, series)
    assert key is not None
    assert len(key) == 32


@pytest.mark.asyncio
async def test_cached_result_expiry(service):
    # lines 110-111
    service.cache_ttl_hours = 1
    key = "test_key"
    service._cache[key] = ForecastCacheEntry(
        result={"uplift": 10},
        timestamp=time.time() - 4000,  # Expired
        params_hash=key,
    )
    assert service._get_cached_result(key) is None
    assert key not in service._cache


@pytest.mark.asyncio
async def test_rate_limit_month_reset(service):
    # lines 129-130
    service.calls_this_month = 50
    service._last_reset = datetime(2023, 1, 1)  # Prev month

    with patch("backend.services.timegpt_service.datetime") as mock_dt:
        mock_dt.now.return_value = datetime(2023, 2, 1)
        assert service._check_rate_limit() is True
        assert service.calls_this_month == 0
        assert service._last_reset == datetime(2023, 2, 1)


def test_build_synthetic_series_errors(service):
    # pandas missing (lines 152-178)
    with patch("backend.services.timegpt_service.pd", None):
        assert service._build_synthetic_series(100) is None

    # Invalid historical (line 161)
    bad_series = [{"a": 1}]  # Missing ds/y
    res = service._build_synthetic_series(100, historical_series=bad_series)
    assert isinstance(
        res, pd.DataFrame
    )  # Still generates synthetic since historical was "invalid"

    # Successful generation (lines 165-178)
    res = service._build_synthetic_series(100, days=5)
    assert len(res) == 5
    assert "ds" in res.columns
    assert "y" in res.columns


@pytest.mark.asyncio
async def test_fallback_forecast_logic(service):
    # fallback disabled (line 188)
    service.fallback_enabled = False
    assert await service._fallback_forecast(100, 7) is None

    # Prophet success (lines 192-232)
    service.fallback_enabled = True
    with patch("backend.services.timegpt_service.Prophet") as mock_prophet_cls:
        mock_model = mock_prophet_cls.return_value
        mock_model.predict.return_value = pd.DataFrame({"yhat": [120, 130]})

        res = await service._fallback_forecast(100, 2)
        assert res["model_used"] == "prophet_fallback"
        assert res["forecast_mean"] == 125.0

    # Prophet failure -> Heuristic (line 232-246)
    with patch(
        "backend.services.timegpt_service.Prophet",
        side_effect=Exception("Prophet Fail"),
    ):
        res = await service._fallback_forecast(100, 7)
        assert res["model_used"] == "heuristic_fallback"
        assert 15.0 <= res["expected_uplift_percent"] <= 25.0


@pytest.mark.asyncio
async def test_forecast_api_scenarios(service):
    # Invalid input (lines 257-258)
    assert await service.forecast(historical_avg_daily_sales=0) is None
    service._cache = {}
    await intelligent_cache.invalidate("timegpt")

    # 3-tier cache hit (lines 267-268)
    with patch(
        "backend.services.timegpt_service.intelligent_cache.get",
        AsyncMock(return_value={"res": 1}),
    ):
        res = await service.forecast(historical_avg_daily_sales=100)
        assert res["cache_tier"] == "L1/L2/L3"
    service._cache = {}
    await intelligent_cache.invalidate("timegpt")

    # API Key missing (lines 285-293)
    service.settings.enable_timegpt = True
    service.api_key = None
    with patch.object(
        service, "_fallback_forecast", AsyncMock(return_value={"fb": 1})
    ) as mock_fb:
        res = await service.forecast(historical_avg_daily_sales=100)
        assert res["fb"] == 1
        mock_fb.assert_awaited()
    service._cache = {}
    await intelligent_cache.invalidate("timegpt")

    # Rate limit exceeded (lines 295-303)
    service.api_key = "valid"
    with patch.object(service, "_check_rate_limit", return_value=False):
        with patch.object(
            service, "_fallback_forecast", AsyncMock(return_value={"fb": 2})
        ):
            res = await service.forecast(historical_avg_daily_sales=100)
            assert res["fb"] == 2


@pytest.mark.asyncio
async def test_call_timegpt_api_success(service):
    # lines 342-389
    service.api_key = "test"
    with patch("backend.services.timegpt_service.NixtlaClient") as mock_nixtla:
        mock_client = mock_nixtla.return_value
        # Mock forecast_df with a column other than unique_id/ds
        df = pd.DataFrame(
            {
                "unique_id": ["series_1", "series_1"],
                "ds": pd.to_datetime(["2023-01-01", "2023-01-02"]),
                "TimeGPT": [110.0, 120.0],
            }
        )
        # Note: NixtlaClient.forecast is sync, but we use run_sync in code
        mock_client.forecast.return_value = df

        res = await service._call_timegpt_api(100, 2)
        assert res["forecast_mean"] == 115.0
        assert res["expected_uplift_percent"] == 15.0


@pytest.mark.asyncio
async def test_forecast_with_calibration_failures(service):
    # base fail (lines 433-434)
    with patch.object(service, "forecast", AsyncMock(return_value=None)):
        res = await service.forecast_with_calibration("Mumbai", "Jewelry")
        assert res is None


@pytest.mark.asyncio
async def test_service_helpers(service):
    # get_timegpt_service (lines 532-540)
    mock_container = MagicMock()
    mock_container.get.return_value = "container_service"
    assert get_timegpt_service(mock_container) == "container_service"

    # legacy wrapper (lines 555-556)
    with patch("backend.services.timegpt_service.get_timegpt_service") as mock_get:
        mock_get.return_value.forecast = AsyncMock(return_value={"legacy": True})
        res = await forecast_uplift(historical_avg_daily_sales=100)
        assert res["legacy"] is True
