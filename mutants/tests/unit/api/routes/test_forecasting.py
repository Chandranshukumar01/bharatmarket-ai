"""Tests for forecasting.py (backend/api/routes/forecasting.py).

Forecasting API Routes with Indian Market Calibration tests.
"""
import pytest
from unittest.mock import MagicMock, AsyncMock, patch
from fastapi import HTTPException

from backend.api.routes.forecasting import (
    router,
    CalibratedForecastRequest,
    RecordActualRequest,
    get_calibrated_forecast,
)


@pytest.mark.unit
def test_calibrated_forecast_request_model():
    """Test CalibratedForecastRequest model."""
    request = CalibratedForecastRequest(
        city="mumbai",
        business_type="jewelry",
        metric="sales",
        horizon_days=30,
        historical_avg_daily_sales=50000.0
    )
    
    assert request.city == "mumbai"
    assert request.business_type == "jewelry"
    assert request.metric == "sales"
    assert request.horizon_days == 30


@pytest.mark.unit
def test_calibrated_forecast_request_defaults():
    """Test CalibratedForecastRequest default values."""
    request = CalibratedForecastRequest(
        city="delhi",
        business_type="retail"
    )
    
    assert request.metric == "sales"  # Default
    assert request.horizon_days == 30  # Default
    assert request.historical_avg_daily_sales is None  # Default


@pytest.mark.unit
def test_record_actual_request_model():
    """Test RecordActualRequest model."""
    request = RecordActualRequest(
        prediction_id=123,
        date="2024-01-15",
        actual_value=75000.0
    )
    
    assert request.prediction_id == 123
    assert request.date == "2024-01-15"
    assert request.actual_value == 75000.0


@pytest.mark.unit
@pytest.mark.asyncio
@patch('backend.api.routes.forecasting.get_timegpt_client')
async def test_get_calibrated_forecast_success(mock_get_client):
    """Test successful calibrated forecast."""
    # Setup mocks
    mock_client = AsyncMock()
    mock_client.forecast_with_calibration.return_value = {
        "city": "mumbai",
        "business_type": "jewelry",
        "forecast": {
            "values": [50000, 75000, 100000],
            "dates": ["2024-01-01", "2024-01-02", "2024-01-03"],
            "mean": 75000
        },
        "uplift_percent": 25.0,
        "confidence": 0.92
    }
    mock_get_client.return_value = mock_client
    
    request = CalibratedForecastRequest(
        city="mumbai",
        business_type="jewelry",
        metric="sales",
        horizon_days=7,
        historical_avg_daily_sales=50000.0
    )
    
    result = await get_calibrated_forecast(request)
    
    assert "city" in result
    assert "forecast" in result
    assert result["city"] == "mumbai"


@pytest.mark.unit
@pytest.mark.asyncio
@patch('backend.core.cache.manager.get_redis_client', return_value=None)
@patch('backend.api.routes.forecasting.get_timegpt_client')
async def test_get_calibrated_forecast_error(mock_get_client, mock_redis):
    """Test calibrated forecast with error."""
    # Setup mock client to raise exception when forecast_with_calibration is called
    mock_client = AsyncMock()
    mock_client.forecast_with_calibration.side_effect = Exception("TimeGPT service unavailable")
    mock_get_client.return_value = mock_client
    
    request = CalibratedForecastRequest(
        city="mumbai",
        business_type="jewelry",
        horizon_days=7
    )
    
    with pytest.raises(HTTPException) as exc_info:
        await get_calibrated_forecast(request)
    
    assert exc_info.value.status_code == 500
