"""
Unit Tests: TimeGPT Service - Core ML Reliability

CRITICAL DOMAIN: TimeGPT (Core ML)
Test coverage follows business risk, not code volume.

BEHAVIORS COVERED:
- timegpt/forecast
- timegpt/seasonal_adjustment
- timegpt/trend_detection
- timegpt/confidence_intervals
"""

import pytest
from unittest.mock import MagicMock, AsyncMock, patch
from uuid import uuid4
from datetime import datetime, timedelta
import numpy as np


class TestTimeGPTServiceUnit:
    """Pure unit tests for TimeGPT service with mocked API."""

    @pytest.fixture
    def mock_timegpt_api(self):
        """Create mocked TimeGPT API client."""
        return AsyncMock()

    @pytest.fixture
    def sample_time_series(self):
        """Sample time series data for forecasting."""
        dates = [datetime(2026, 1, 1) + timedelta(days=i) for i in range(30)]
        values = list(np.random.randn(30) * 100 + 500)
        return dates, values

    # ==========================================================================
    # FORECAST TESTS
    # ==========================================================================

    @pytest.mark.asyncio
    async def test_forecast_success(self, mock_timegpt_api, sample_time_series):
        """BEHAVIOR_ID: INT_061
        BEHAVIOR: Generate forecast from time series data."""
        dates, values = sample_time_series
        horizon = 7  # 7 days forecast
        
        mock_forecast = {
            "forecast": [510, 520, 505, 515, 525, 530, 528],
            "confidence_intervals": {"lower": [...], "upper": [...]}
        }
        mock_timegpt_api.predict.return_value = mock_forecast

        from apps.backend.services.timegpt_service import TimeGPTService
        service = TimeGPTService()
        
        with patch.object(service, '_get_client', return_value=mock_timegpt_api):
            result = await service.forecast(dates, values, horizon)
            assert len(result["forecast"]) == horizon
            assert "confidence_intervals" in result

    @pytest.mark.asyncio
    async def test_forecast_insufficient_data(self, mock_timegpt_api):
        """BEHAVIOR_ID: INT_062
        BEHAVIOR: Reject forecast with insufficient historical data."""
        dates = [datetime(2026, 1, 1) + timedelta(days=i) for i in range(5)]
        values = [100, 101, 102, 103, 104]
        
        from apps.backend.services.timegpt_service import TimeGPTService
        service = TimeGPTService()
        
        with pytest.raises(ValueError, match="Insufficient historical data"):
            await service.forecast(dates, values, horizon=7)

    @pytest.mark.asyncio
    async def test_forecast_api_timeout(self, mock_timegpt_api, sample_time_series):
        """BEHAVIOR_ID: INT_063
        BEHAVIOR: Handle API timeout gracefully."""
        dates, values = sample_time_series

        from apps.backend.services.timegpt_service import TimeGPTService
        service = TimeGPTService()

        # Patch the domain layer's _call_timegpt_api to raise TimeoutError
        with patch.object(service._core, '_call_timegpt_api', side_effect=TimeoutError("API timeout")):
            with pytest.raises(TimeoutError, match="API timeout"):
                await service.forecast(dates, values, horizon=7)

    # ==========================================================================
    # SEASONAL ADJUSTMENT TESTS
    # ==========================================================================

    @pytest.mark.asyncio
    async def test_seasonal_adjustment_success(self, mock_timegpt_api):
        """BEHAVIOR_ID: INT_064
        BEHAVIOR: Apply seasonal adjustment to forecast."""
        forecast = [500, 520, 510, 530]
        seasonality = "monthly"
        
        mock_adjusted = [505, 515, 508, 525]
        mock_timegpt_api.adjust_for_seasonality.return_value = mock_adjusted

        from apps.backend.services.timegpt_service import TimeGPTService
        service = TimeGPTService()
        
        with patch.object(service, '_get_client', return_value=mock_timegpt_api):
            result = await service.apply_seasonal_adjustment(forecast, seasonality)
            assert len(result) == len(forecast)

    @pytest.mark.asyncio
    async def test_detect_seasonality_pattern(self, mock_timegpt_api):
        """BEHAVIOR_ID: INT_065
        BEHAVIOR: Detect seasonality pattern in time series."""
        # Create data with weekly seasonality
        values = [100, 110, 120, 130, 140, 150, 160] * 4  # 4 weeks
        
        mock_timegpt_api.detect_seasonality.return_value = {
            "pattern": "weekly",
            "strength": 0.85,
            "period": 7
        }

        from apps.backend.services.timegpt_service import TimeGPTService
        service = TimeGPTService()
        
        with patch.object(service, '_get_client', return_value=mock_timegpt_api):
            result = await service.detect_seasonality(values)
            assert result["pattern"] == "weekly"
            assert result["strength"] > 0.5

    # ==========================================================================
    # TREND DETECTION TESTS
    # ==========================================================================

    @pytest.mark.asyncio
    async def test_trend_detection_upward(self, mock_timegpt_api):
        """BEHAVIOR_ID: INT_066
        BEHAVIOR: Detect upward trend in time series."""
        values = list(range(100, 200, 2))  # Steady upward trend
        
        mock_timegpt_api.detect_trend.return_value = {
            "direction": "upward",
            "slope": 2.0,
            "confidence": 0.95
        }

        from apps.backend.services.timegpt_service import TimeGPTService
        service = TimeGPTService()
        
        with patch.object(service, '_get_client', return_value=mock_timegpt_api):
            result = await service.detect_trend(values)
            assert result["direction"] == "upward"
            assert result["confidence"] > 0.9

    @pytest.mark.asyncio
    async def test_trend_detection_downward(self, mock_timegpt_api):
        """BEHAVIOR_ID: INT_067
        BEHAVIOR: Detect downward trend in time series."""
        values = list(range(200, 100, -2))  # Steady downward trend
        
        mock_timegpt_api.detect_trend.return_value = {
            "direction": "downward",
            "slope": -2.0,
            "confidence": 0.92
        }

        from apps.backend.services.timegpt_service import TimeGPTService
        service = TimeGPTService()
        
        with patch.object(service, '_get_client', return_value=mock_timegpt_api):
            result = await service.detect_trend(values)
            assert result["direction"] == "downward"

    # ==========================================================================
    # CONFIDENCE INTERVAL TESTS
    # ==========================================================================

    @pytest.mark.asyncio
    async def test_calculate_confidence_intervals(self, mock_timegpt_api):
        """BEHAVIOR_ID: INT_068
        BEHAVIOR: Calculate confidence intervals for forecast."""
        forecast = [100, 105, 110, 115, 120]
        confidence_level = 0.95
        
        mock_intervals = {
            "lower": [90, 95, 100, 105, 110],
            "upper": [110, 115, 120, 125, 130],
            "level": 0.95
        }
        mock_timegpt_api.calculate_confidence_intervals.return_value = mock_intervals

        from apps.backend.services.timegpt_service import TimeGPTService
        service = TimeGPTService()
        
        with patch.object(service, '_get_client', return_value=mock_timegpt_api):
            result = await service.calculate_confidence_intervals(forecast, confidence_level)
            assert "lower" in result
            assert "upper" in result
            assert len(result["lower"]) == len(forecast)
            assert len(result["upper"]) == len(forecast)

    @pytest.mark.asyncio
    async def test_forecast_with_outlier_detection(self, mock_timegpt_api, sample_time_series):
        """BEHAVIOR_ID: INT_069
        BEHAVIOR: Detect and handle outliers in historical data."""
        dates, values = sample_time_series
        # Inject an outlier
        values[15] = 9999  # Clear outlier
        
        mock_timegpt_api.predict.return_value = {
            "forecast": [500, 505, 510, 515, 520],
            "outliers_detected": [15],
            "outliers_removed": True
        }

        from apps.backend.services.timegpt_service import TimeGPTService
        service = TimeGPTService()
        
        with patch.object(service, '_get_client', return_value=mock_timegpt_api):
            with patch.object(service, '_remove_outliers', return_value=(dates, [v if i != 15 else None for i, v in enumerate(values)])):
                result = await service.forecast(dates, values, horizon=5, remove_outliers=True)
                assert "outliers_detected" in result or any(v is None for v in values)
