"""Integration Test: Forecast Pipeline Flow

FLOW: Forecast Data → Store → Calculate Accuracy → Analysis
DEPENDENCIES: Real SQLite DB
"""

import pytest

pytestmark = pytest.mark.integration


class TestForecastPipeline:
    """Forecast prediction pipeline flow."""

    async def test_flow__forecast_created__stored_with_values(self, db_session, sample_forecast_predictions):
        """
        BEHAVIOR_ID: PRED_FORECAST_001
        BEHAVIOR: Forecast predictions stored with value arrays
        """
        from apps.backend.core.db.models import ForecastPrediction
        from sqlalchemy import select
        
        query = select(ForecastPrediction).where(ForecastPrediction.city == "mumbai")
        result = await db_session.execute(query)
        forecast = result.scalar_one_or_none()
        
        assert forecast is not None
        assert len(forecast.forecast_values) == 3
        assert len(forecast.forecast_dates) == 3

    async def test_flow__calculate_mape__with_base_values(self, db_session, sample_forecast_predictions):
        """
        BEHAVIOR_ID: PRED_FORECAST_002
        BEHAVIOR: MAPE calculated when base values available
        """
        from apps.backend.core.db.models import ForecastPrediction
        from sqlalchemy import select
        
        query = select(ForecastPrediction).where(ForecastPrediction.city == "mumbai")
        result = await db_session.execute(query)
        forecast = result.scalar_one()
        
        # Calculate MAPE
        if forecast.base_values and forecast.forecast_values:
            errors = []
            for actual, predicted in zip(forecast.base_values, forecast.forecast_values):
                if actual > 0:
                    pct_error = abs((actual - predicted) / actual) * 100
                    errors.append(pct_error)
            
            if errors:
                mape = sum(errors) / len(errors)
                assert mape < 50  # Reasonable accuracy

    async def test_flow__forecast_by_metric__filtered_results(self, db_session, sample_forecast_predictions):
        """
        BEHAVIOR_ID: PRED_FORECAST_003
        BEHAVIOR: Forecasts filtered by metric type
        """
        from apps.backend.core.db.models import ForecastPrediction
        from sqlalchemy import select
        
        query = select(ForecastPrediction).where(ForecastPrediction.metric == "sales")
        result = await db_session.execute(query)
        sales_forecasts = result.scalars().all()
        
        assert len(sales_forecasts) >= 1
        for f in sales_forecasts:
            assert f.metric == "sales"

    async def test_flow__calibration_flag__persisted(self, db_session, sample_forecast_predictions):
        """
        BEHAVIOR_ID: PRED_FORECAST_004
        BEHAVIOR: Calibration applied flag persisted
        """
        from apps.backend.core.db.models import ForecastPrediction
        from sqlalchemy import select
        
        query = select(ForecastPrediction)
        result = await db_session.execute(query)
        forecasts = result.scalars().all()
        
        for forecast in forecasts:
            assert isinstance(forecast.calibration_applied, bool)
