"""Elite tests for Forecast Accuracy Tracker.

Tests for ForecastAccuracyTracker covering:
- Recording predictions and actuals
- Accuracy metrics calculation (MAPE, RMSE, MAE)
- Generating accuracy reports
- Finding pending predictions
"""

import pytest
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch
import numpy as np

@pytest.mark.unit
class TestForecastAccuracyTracker:
    """Tests for the ForecastAccuracyTracker class."""

    @pytest.fixture
    def tracker(self):
        from backend.domain.prediction.forecast_tracker import ForecastAccuracyTracker
        return ForecastAccuracyTracker(min_samples_for_report=1)

    @pytest.mark.asyncio
    @pytest.mark.unit
    async def test_record_prediction_success(self, tracker):
        """Test recording a prediction successfully into DB."""
        async def mock_refresh(obj):
            obj.id = 42
            
        mock_session_obj = AsyncMock()
        mock_session_obj.add = MagicMock()
        mock_session_obj.refresh = AsyncMock(side_effect=mock_refresh)
        mock_session = AsyncMock()
        mock_session.__aenter__.return_value = mock_session_obj
        
        with patch("backend.domain.prediction.forecast_tracker.get_async_session", return_value=mock_session):
            prediction_id = await tracker.record_prediction(
                city="delhi",
                business_type="retail",
                metric="sales",
                forecast_values=[100.0, 110.0],
                forecast_dates=[datetime.now(), datetime.now() + timedelta(days=1)],
                base_values=[90.0, 100.0],
                calibration_applied=True
            )
            
            assert prediction_id is not None
            mock_session_obj.add.assert_called_once()
            mock_session_obj.commit.assert_called_once()

    @pytest.mark.asyncio
    @pytest.mark.unit
    async def test_record_actual_success(self, tracker):
        """Test recording an actual value successfully."""
        mock_session_obj = AsyncMock()
        mock_session_obj.add = MagicMock()
        mock_session = AsyncMock()
        mock_session.__aenter__.return_value = mock_session_obj
        
        with patch("backend.domain.prediction.forecast_tracker.get_async_session", return_value=mock_session):
            success = await tracker.record_actual(
                prediction_id=42,
                date=datetime.now(),
                actual_value=105.0
            )
            
            assert success is True
            mock_session_obj.add.assert_called_once()
            mock_session_obj.commit.assert_called_once()

    @pytest.mark.asyncio
    @pytest.mark.unit
    async def test_get_accuracy_report_insufficient_data(self, tracker):
        """Test accuracy report handles insufficient data gracefully."""
        mock_session_obj = AsyncMock()
        
        mock_result = MagicMock()
        # Return empty rows
        mock_result.all.return_value = []
        mock_session_obj.execute.return_value = mock_result
        
        mock_session = AsyncMock()
        mock_session.__aenter__.return_value = mock_session_obj
        
        with patch("backend.domain.prediction.forecast_tracker.get_async_session", return_value=mock_session):
            report = await tracker.get_accuracy_report(city="pune", business_type="jewelry", metric="sales")
            
            assert report["status"] == "insufficient_data"

    @pytest.mark.asyncio
    @pytest.mark.unit
    async def test_get_accuracy_report_success(self, tracker):
        """Test successful calculation of accuracy report with mocked data."""
        mock_session_obj = AsyncMock()
        
        # Mocks
        prediction = MagicMock()
        prediction.city = "pune"
        prediction.business_type = "jewelry"
        prediction.metric = "sales"
        
        test_date_str = datetime.utcnow().isoformat()
        
        prediction.forecast_dates = [test_date_str]
        prediction.forecast_values = [100.0]
        prediction.base_values = [80.0]
        
        actual = MagicMock()
        # Need date as object for isoformat mapping, but actual isoformat mapping expects 
        # actual.date to be datetime
        actual.date = datetime.fromisoformat(test_date_str)
        actual.actual_value = 110.0
        
        mock_result = MagicMock()
        mock_result.all.return_value = [(prediction, actual)]
        mock_session_obj.execute.return_value = mock_result
        
        mock_session = AsyncMock()
        mock_session.__aenter__.return_value = mock_session_obj
        
        with patch("backend.domain.prediction.forecast_tracker.get_async_session", return_value=mock_session):
            report = await tracker.get_accuracy_report(city="pune", business_type="jewelry", metric="sales")
            
            assert report["status"] == "success"
            assert "calibrated" in report
            assert "base_timegpt" in report
            assert "improvement" in report

    @pytest.mark.asyncio
    @pytest.mark.unit
    async def test_get_pending_predictions(self, tracker):
        """Test finding pending predictions."""
        mock_session_obj = AsyncMock()
        
        prediction = MagicMock()
        prediction.id = 1
        prediction.city = "pune"
        prediction.business_type = "food"
        prediction.metric = "orders"
        
        # Datetime 2 days ago
        past_date = (datetime.utcnow() - timedelta(days=2)).isoformat()
        prediction.forecast_dates = [past_date]
        
        mock_result = MagicMock()
        mock_result.scalars().all.return_value = [prediction]
        mock_session_obj.execute.return_value = mock_result
        
        mock_session = AsyncMock()
        mock_session.__aenter__.return_value = mock_session_obj
        
        with patch("backend.domain.prediction.forecast_tracker.get_async_session", return_value=mock_session):
            pending = await tracker.get_pending_predictions()
            
            assert len(pending) == 1
            assert pending[0]["id"] == 1
            assert "dates_to_record" in pending[0]

    @pytest.mark.unit
    def test_calculate_mape(self, tracker):
        """Test pure function calculate_mape."""
        actual = [100.0, 150.0, 200.0]
        forecast = [110.0, 140.0, 180.0]
        
        mape = tracker.calculate_mape(actual, forecast)
        # Expected manual calc: (10% + 6.67% + 10%) / 3 = ~8.88%
        assert 8.0 < mape < 9.0

    @pytest.mark.unit
    def test_calculate_mape_empty(self, tracker):
        """Test calculate_mape empty array handles."""
        assert tracker.calculate_mape([], []) == float("inf")

    @pytest.mark.unit
    def test_calculate_rmse(self, tracker):
        """Test pure function calculate_rmse."""
        actual = [10.0, 20.0]
        forecast = [12.0, 15.0]
        # (4 + 25) / 2 = 14.5 -> sqrt = ~3.8
        rmse = tracker.calculate_rmse(actual, forecast)
        assert 3.7 < rmse < 3.9

    @pytest.mark.unit
    def test_calculate_mae(self, tracker):
        """Test pure function calculate_mae."""
        actual = [10.0, 20.0]
        forecast = [12.0, 15.0]
        # (2 + 5) / 2 = 3.5
        mae = tracker.calculate_mae(actual, forecast)
        assert mae == 3.5
