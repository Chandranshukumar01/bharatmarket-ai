"""Shared fixtures for prediction integration tests.

INTEGRATION DISCIPLINE:
- Real SQLite async database (aiosqlite) - inherited from tests/integration/conftest.py
- TimeGPT API mocked (external dependency)
- Deterministic data fixtures
- One flow per test file

NOTE: db_session fixture inherited from parent tests/integration/conftest.py
"""

import pytest
from datetime import datetime
from unittest.mock import patch, Mock

# Import shared fixtures to eliminate Ghost Utility redundancy
from tests.fixtures.mocks.standard import mock_timegpt
# Shared fixture provides a MagicMock with predict, forecast, get_forecast methods


@pytest.fixture
async def sample_prediction_run(db_session):
    """Create sample prediction run in database."""
    from apps.backend.core.db.models import PredictionRun

    prediction = PredictionRun(
        city="mumbai",
        festival="diwali",
        business_type="retail",
        historical_avg_daily_sales=50000.0,
        expected_uplift_percent=150.0,
        confidence=0.85,
        model_used="timegpt",
        raw_json={"forecast_horizon": 7, "seasonality": True},
    )
    db_session.add(prediction)
    await db_session.commit()
    await db_session.refresh(prediction)

    return prediction


@pytest.fixture
async def sample_forecast_predictions(db_session):
    """Create sample forecast predictions."""
    from apps.backend.core.db.models import ForecastPrediction

    forecasts = [
        ForecastPrediction(
            city="mumbai",
            business_type="retail",
            metric="sales",
            forecast_values=[55000.0, 60000.0, 65000.0],
            forecast_dates=["2026-11-01", "2026-11-02", "2026-11-03"],
            base_values=[50000.0, 51000.0, 52000.0],
            calibration_applied=True,
        ),
        ForecastPrediction(
            city="delhi",
            business_type="fnb",
            metric="revenue",
            forecast_values=[35000.0, 38000.0, 36000.0],
            forecast_dates=["2026-03-15", "2026-03-16", "2026-03-17"],
            base_values=None,
            calibration_applied=True,
        ),
    ]

    for forecast in forecasts:
        db_session.add(forecast)

    await db_session.commit()
    for forecast in forecasts:
        await db_session.refresh(forecast)

    return forecasts
