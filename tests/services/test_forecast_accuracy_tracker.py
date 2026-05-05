from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, PropertyMock, patch

import pytest

from apps.backend.services.forecast_accuracy_tracker import (
    AccuracyMetrics,
    ForecastAccuracyTracker,
    ForecastActualSchema,
    ForecastPredictionSchema,
    get_forecast_tracker,
)


@pytest.fixture
def tracker():
    return ForecastAccuracyTracker()


def test_dataclasses():
    """Test dataclass definitions."""
    p = ForecastPredictionSchema(
        id=1,
        city="mumbai",
        business_type="retail",
        metric="sales",
        forecast_values=[100.0],
        forecast_dates=[datetime.now()],
        base_values=[90.0],
        calibration_applied=True,
        created_at=datetime.now(),
    )
    assert p.id == 1

    a = ForecastActualSchema(1, datetime.now(), 110.0, datetime.now())
    assert a.actual_value == 110.0

    m = AccuracyMetrics(10.0, 5.0, 4.0, 0.8, 0.1, 10)
    assert m.mape == 10.0


@pytest.mark.asyncio
async def test_record_prediction_success(tracker):
    """Test successful prediction recording."""
    mock_session = AsyncMock()
    mock_ctx = MagicMock()
    mock_ctx.__aenter__.return_value = mock_session

    # Patch where it is imported!
    with (
        patch(
            "backend.services.forecast_accuracy_tracker.get_async_session", return_value=mock_ctx
        ),
        patch("backend.services.forecast_accuracy_tracker.DBForecastPrediction") as mock_model,
    ):
        mock_instance = MagicMock()
        type(mock_instance).id = PropertyMock(return_value=123)
        mock_model.return_value = mock_instance

        res = await tracker.record_prediction(
            "mumbai", "retail", "sales", [100.0], [datetime(2026, 1, 1)], [90.0]
        )
        assert res == 123
        assert mock_session.add.called
        assert mock_session.commit.called


@pytest.mark.asyncio
async def test_record_prediction_failure(tracker):
    """Test prediction recording failure."""
    mock_ctx = MagicMock()
    mock_ctx.__aenter__.side_effect = Exception("DB Error")
    with (
        patch(
            "backend.services.forecast_accuracy_tracker.get_async_session", return_value=mock_ctx
        ),
        patch("backend.services.forecast_accuracy_tracker.DBForecastPrediction") as mock_model,
    ):
        res = await tracker.record_prediction("m", "b", "met", [1], [datetime.now()], [1])
        assert res is None


@pytest.mark.asyncio
async def test_record_actual(tracker):
    """Test recording actual values."""
    mock_session = AsyncMock()
    mock_ctx = MagicMock()
    mock_ctx.__aenter__.return_value = mock_session

    with (
        patch(
            "backend.services.forecast_accuracy_tracker.get_async_session", return_value=mock_ctx
        ),
        patch("backend.services.forecast_accuracy_tracker.DBForecastActual") as mock_model,
    ):
        assert await tracker.record_actual(1, datetime.now(), 100.0) is True

    # Failure
    mock_session.commit.side_effect = Exception("DB Fail")
    with (
        patch(
            "backend.services.forecast_accuracy_tracker.get_async_session", return_value=mock_ctx
        ),
        patch("backend.services.forecast_accuracy_tracker.DBForecastActual") as mock_model,
    ):
        assert await tracker.record_actual(1, datetime.now(), 100.0) is False


@pytest.mark.asyncio
async def test_get_accuracy_report_insufficient(tracker):
    """Test report with insufficient data."""
    mock_session = AsyncMock()
    mock_result = MagicMock()
    mock_result.all.return_value = []
    mock_session.execute.return_value = mock_result
    mock_ctx = MagicMock()
    mock_ctx.__aenter__.return_value = mock_session

    with (
        patch(
            "backend.services.forecast_accuracy_tracker.get_async_session", return_value=mock_ctx
        ),
        patch("backend.services.forecast_accuracy_tracker.select") as mock_select,
        patch("backend.services.forecast_accuracy_tracker.and_") as mock_and,
    ):
        mock_select.return_value.join.return_value.where.return_value = MagicMock()

        report = await tracker.get_accuracy_report("mumbai", "retail", "sales")
        assert report["status"] == "insufficient_data"


@pytest.mark.asyncio
async def test_get_accuracy_report_success(tracker):
    """Test full accuracy report generation."""
    mock_session = AsyncMock()

    base_date = datetime(2026, 1, 1)
    rows = []
    for i in range(10):
        pred = MagicMock()
        pred.id = i
        pred.forecast_dates = [(base_date + timedelta(days=j)).isoformat() for j in range(20)]
        pred.forecast_values = [100.0] * 20
        pred.base_values = [90.0] * 20

        actual = MagicMock()
        actual.date = base_date + timedelta(days=i)
        actual.actual_value = 105.0

        rows.append((pred, actual))

    mock_result = MagicMock()
    mock_result.all.return_value = rows
    mock_session.execute.return_value = mock_result
    mock_ctx = MagicMock()
    mock_ctx.__aenter__.return_value = mock_session

    with (
        patch(
            "backend.services.forecast_accuracy_tracker.get_async_session", return_value=mock_ctx
        ),
        patch("backend.services.forecast_accuracy_tracker.select") as mock_select,
        patch("backend.services.forecast_accuracy_tracker.and_") as mock_and,
    ):
        mock_select.return_value.join.return_value.where.return_value = MagicMock()

        report = await tracker.get_accuracy_report("mumbai", "retail", "sales")
        assert report["status"] == "success"
        assert report["samples_analyzed"] == 10


@pytest.mark.asyncio
async def test_get_pending_predictions(tracker):
    """Test pending predictions retrieval."""
    mock_session = AsyncMock()
    pred = MagicMock()
    pred.id = 1
    today = datetime.utcnow()
    past = today - timedelta(days=1)
    pred.forecast_dates = [past.isoformat()]
    pred.city = "mumbai"
    pred.business_type = "retail"
    pred.metric = "sales"

    mock_res = MagicMock()
    mock_res.scalars.return_value.all.return_value = [pred]
    mock_session.execute.return_value = mock_res
    mock_ctx = MagicMock()
    mock_ctx.__aenter__.return_value = mock_session

    with (
        patch(
            "backend.services.forecast_accuracy_tracker.get_async_session", return_value=mock_ctx
        ),
        patch("backend.services.forecast_accuracy_tracker.select") as mock_select,
        patch("backend.services.forecast_accuracy_tracker.and_") as mock_and,
    ):
        mock_select.return_value.where.return_value = MagicMock()

        res = await tracker.get_pending_predictions()
        assert len(res) == 1


def test_math_helpers(tracker):
    """Test MAPE and RMSE calculations."""
    actuals = [100.0, 200.0]
    forecasts = [110.0, 190.0]

    mape = tracker.calculate_mape(actuals, forecasts)
    assert mape == pytest.approx(7.5)

    rmse = tracker.calculate_rmse(actuals, forecasts)
    assert rmse == pytest.approx(10.0)

    assert tracker.calculate_mape([], []) == float("inf")
    assert tracker.calculate_rmse([], []) == float("inf")


@pytest.mark.asyncio
async def test_get_forecast_tracker():
    """Test singleton getter."""
    t = get_forecast_tracker()
    assert isinstance(t, ForecastAccuracyTracker)


@pytest.mark.asyncio
async def test_effectiveness_pending(tracker):
    """Test effectiveness summary (currently shell)."""
    res = await tracker.get_calibration_effectiveness()
    assert res["status"] == "analysis_pending"
