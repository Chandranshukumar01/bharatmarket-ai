"""Unit tests for forecasting and TimeGPT integration.

Tests demand forecasting and time series prediction functionality.
"""

import pytest
from datetime import datetime, timedelta
from unittest.mock import Mock, AsyncMock, patch
import pandas as pd
import numpy as np


class TestForecastingService:
    """Test demand forecasting functionality."""
    
    @pytest.fixture
    def sample_historical_data(self):
        """Create sample historical sales data."""
        dates = pd.date_range(start='2024-01-01', periods=365, freq='D')
        
        # Create seasonal pattern
        sales = 100 + 50 * np.sin(2 * np.pi * np.arange(365) / 365.25 * 12)
        sales += np.random.normal(0, 10, 365)  # Add noise
        
        return pd.DataFrame({
            'date': dates,
            'sales': sales,
            'city': ['jaipur'] * 365,
            'business_type': ['jewelry'] * 365
        })
    
    def test_seasonal_decomposition(self, sample_historical_data):
        """Test seasonal decomposition of time series."""
        from backend.services.forecasting import decompose_series
        
        result = decompose_series(
            sample_historical_data['sales'],
            period=30  # Monthly seasonality
        )
        
        assert 'trend' in result
        assert 'seasonal' in result
        assert 'residual' in result
    
    async def test_forecast_demand_with_timegpt(self, sample_historical_data):
        """Test demand forecasting with TimeGPT."""
        from backend.services.timegpt_service import TimeGPTService
        
        service = TimeGPTService(api_key="test_key")
        
        with patch.object(service, '_client') as mock_client:
            mock_response = {
                "forecast": [
                    {"date": "2025-01-01", "value": 150.5},
                    {"date": "2025-01-02", "value": 155.2},
                ]
            }
            mock_client.forecast = AsyncMock(return_value=mock_response)
            
            result = await service.forecast_demand(
                historical_data=sample_historical_data,
                city="jaipur",
                business_type="jewelry",
                festival="diwali_2025",
                days=30
            )
            
            assert "forecast" in result
            assert len(result["forecast"]) == 30
    
    def test_forecast_accuracy_metrics(self):
        """Test forecast accuracy calculation."""
        from backend.services.forecasting import calculate_forecast_accuracy
        
        actual = [100, 120, 110, 130, 125]
        predicted = [105, 118, 112, 128, 126]
        
        metrics = calculate_forecast_accuracy(actual, predicted)
        
        assert 'mae' in metrics  # Mean Absolute Error
        assert 'rmse' in metrics  # Root Mean Square Error
        assert 'mape' in metrics  # Mean Absolute Percentage Error
        
        # MAPE should be reasonable (< 50%)
        assert metrics['mape'] < 50
    
    def test_detect_festival_spikes(self):
        """Test detection of festival-related demand spikes."""
        from backend.services.forecasting import detect_festival_spikes
        
        # Create data with Diwali spike
        dates = pd.date_range('2024-10-01', periods=60, freq='D')
        sales = [100] * 30 + [250] * 5 + [100] * 25  # Spike in middle
        
        data = pd.DataFrame({
            'date': dates,
            'sales': sales
        })
        
        spikes = detect_festival_spikes(data, threshold=1.5)
        
        assert len(spikes) > 0


class TestFestivalImpactCalculation:
    """Test festival impact on demand forecasting."""
    
    def test_calculate_festival_multiplier(self):
        """Test calculation of festival demand multiplier."""
        from backend.services.forecasting import calculate_festival_multiplier
        
        # Diwali should have high multiplier
        diwali_mult = calculate_festival_multiplier(
            festival="diwali",
            business_type="jewelry",
            city="jaipur"
        )
        
        assert diwali_mult > 1.0
        
        # Regular day should have baseline multiplier
        regular_mult = calculate_festival_multiplier(
            festival="none",
            business_type="jewelry",
            city="jaipur"
        )
        
        assert regular_mult == 1.0
    
    def test_festival_calendar_loading(self):
        """Test loading of festival calendar."""
        from backend.services.forecasting import load_festival_calendar
        
        calendar = load_festival_calendar(year=2025)
        
        assert isinstance(calendar, list)
        assert len(calendar) > 0
        
        # Should have major festivals
        festival_names = [f['name'] for f in calendar]
        assert any('diwali' in name.lower() for name in festival_names)


class TestTimeSeriesPreprocessing:
    """Test time series data preprocessing."""
    
    def test_handle_missing_values(self):
        """Test handling of missing values in time series."""
        from backend.services.forecasting import impute_missing_values
        
        data = pd.Series([100, np.nan, 110, np.nan, 120])
        
        filled = impute_missing_values(data, method='linear')
        
        assert filled.isna().sum() == 0
        assert filled.iloc[1] == 105  # Linear interpolation
    
    def test_remove_outliers(self):
        """Test outlier detection and removal."""
        from backend.services.forecasting import remove_outliers
        
        data = pd.Series([100, 105, 110, 500, 115, 108])  # 500 is outlier
        
        cleaned = remove_outliers(data, method='iqr')
        
        assert 500 not in cleaned.values
        assert len(cleaned) == 5


class TestConfidenceIntervals:
    """Test confidence interval calculation for forecasts."""
    
    def test_calculate_confidence_intervals(self):
        """Test confidence interval generation."""
        from backend.services.forecasting import calculate_confidence_intervals
        
        forecast = [100, 110, 120, 130, 140]
        historical_std = 15
        
        intervals = calculate_confidence_intervals(
            forecast,
            confidence=0.95,
            historical_std=historical_std
        )
        
        assert 'lower' in intervals
        assert 'upper' in intervals
        assert 'point_forecast' in intervals
        
        # Upper should be higher than lower
        assert intervals['upper'][0] > intervals['lower'][0]
    
    def test_widening_confidence_over_time(self):
        """Test confidence intervals widen for distant forecasts."""
        from backend.services.forecasting import calculate_confidence_intervals
        
        forecast = [100] * 30
        historical_std = 10
        
        intervals = calculate_confidence_intervals(
            forecast,
            confidence=0.95,
            historical_std=historical_std
        )
        
        # Day 30 should have wider interval than Day 1
        day1_width = intervals['upper'][0] - intervals['lower'][0]
        day30_width = intervals['upper'][29] - intervals['lower'][29]
        
        assert day30_width > day1_width


class TestForecastVisualization:
    """Test forecast visualization data preparation."""
    
    def test_prepare_forecast_chart_data(self):
        """Test preparation of chart data for forecasts."""
        from backend.services.forecasting import prepare_chart_data
        
        forecast = {
            'dates': ['2025-01-01', '2025-01-02', '2025-01-03'],
            'values': [100, 110, 105],
            'lower_bound': [90, 100, 95],
            'upper_bound': [110, 120, 115]
        }
        
        chart_data = prepare_chart_data(forecast)
        
        assert 'labels' in chart_data
        assert 'datasets' in chart_data
        assert len(chart_data['labels']) == 3


class TestMultiCityForecasting:
    """Test forecasting across multiple cities."""
    
    async def test_forecast_all_cities(self):
        """Test generating forecasts for all target cities."""
        from backend.services.forecasting import forecast_all_cities
        
        cities = ["jaipur", "surat", "lucknow", "mumbai"]
        
        with patch('backend.services.timegpt_service.TimeGPTService') as mock_service:
            mock_instance = Mock()
            mock_instance.forecast_demand = AsyncMock(return_value={
                "forecast": [{"value": 100}] * 30
            })
            mock_service.return_value = mock_instance
            
            results = await forecast_all_cities(
                cities=cities,
                business_type="jewelry",
                festival="diwali_2025",
                days=30
            )
            
            assert len(results) == len(cities)
            assert all(city in results for city in cities)


class TestForecastCaching:
    """Test caching of forecast results."""
    
    async def test_cache_forecast_result(self):
        """Test that forecast results are cached."""
        from backend.services.forecasting import get_cached_forecast, cache_forecast
        
        cache_key = "forecast_jaipur_jewelry_diwali_2025"
        forecast_data = {"forecast": [{"value": 100}]}
        
        # Cache the forecast
        await cache_forecast(cache_key, forecast_data, ttl=3600)
        
        # Retrieve from cache
        cached = await get_cached_forecast(cache_key)
        
        assert cached is not None
        assert cached == forecast_data
    
    async def test_forecast_cache_invalidation(self):
        """Test cache invalidation on new data."""
        from backend.services.forecasting import invalidate_forecast_cache
        
        # Invalidate all forecasts for a city
        await invalidate_forecast_cache(city="jaipur")
        
        # Subsequent forecast should recalculate
        # (Test would verify this by checking cache miss)
