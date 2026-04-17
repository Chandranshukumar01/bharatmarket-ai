"""Forecast Accuracy Tracker.

Tracks forecast vs actual to measure and improve prediction accuracy over time.
Compares base TimeGPT forecasts with Indian market-calibrated forecasts.

Day 16: Measure calibration impact on forecasting accuracy.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Dict, List, Optional

import numpy as np
from sqlalchemy import select, and_

from backend.services.db import get_async_session
from backend.services.db_models import (
    ForecastPrediction as DBForecastPrediction,
    ForecastActual as DBForecastActual,
)

logger = logging.getLogger(__name__)


@dataclass
class ForecastPredictionSchema:
    """A single forecast prediction stored for accuracy tracking."""

    id: int
    city: str
    business_type: str
    metric: str  # sales, footfall, revenue, etc.
    forecast_values: List[float]
    forecast_dates: List[datetime]
    base_values: List[float]  # TimeGPT base (for comparison)
    calibration_applied: bool
    created_at: datetime


@dataclass
class ForecastActualSchema:
    """Actual value recorded when it occurs."""

    prediction_id: int
    date: datetime
    actual_value: float
    recorded_at: datetime


@dataclass
class AccuracyMetrics:
    """Accuracy metrics for a forecast."""

    mape: float
    rmse: float
    mae: float
    directional_accuracy: float
    calibration_lift: float
    samples: int


class ForecastAccuracyTracker:
    """
    Service to track and analyze forecast accuracy.
    Maintains historical record of predictions and their eventual actual values.
    """

    def __init__(self, min_samples_for_report: int = 5):
        self.min_samples_for_report = min_samples_for_report

    async def record_prediction(
        self,
        city: str,
        business_type: str,
        metric: str,
        forecast_values: List[float],
        forecast_dates: List[datetime],
        base_values: List[float],
        calibration_applied: bool = True,
    ) -> Optional[int]:
        """
        Record a forecast prediction for later accuracy tracking.

        Args:
            city: City name
            business_type: Business category
            metric: Prediction metric (e.g. 'sales')
            forecast_values: List of predicted values
            forecast_dates: List of matching dates
            base_values: Standard/Uncalibrated values (optional)
            calibration_applied: Whether Indian market calibration was used

        Returns:
            Prediction ID or None if failed
        """
        try:
            async with get_async_session() as session:
                if session is None:
                    return None

                prediction = DBForecastPrediction(
                    city=city.lower(),
                    business_type=business_type.lower(),
                    metric=metric.lower(),
                    forecast_values=forecast_values,
                    forecast_dates=[d.isoformat() for d in forecast_dates],
                    base_values=base_values,
                    calibration_applied=calibration_applied,
                    created_at=datetime.utcnow(),
                )

                session.add(prediction)
                await session.commit()
                await session.refresh(prediction)

                logger.info(
                    f"Recorded forecast for {city} {business_type}: "
                    f"{len(forecast_values)} days, ID={prediction.id}"
                )

                return prediction.id

        except Exception as e:
            logger.error(f"Failed to record forecast: {e}")
            return None

    async def record_actual(
        self, prediction_id: int, date: datetime, actual_value: float
    ) -> bool:
        """
        Record actual value when it occurs for accuracy comparison.
        """
        try:
            async with get_async_session() as session:
                if session is None:
                    return False

                actual = DBForecastActual(
                    prediction_id=prediction_id,
                    date=date,
                    actual_value=actual_value,
                    recorded_at=datetime.utcnow(),
                )

                session.add(actual)
                await session.commit()

                return True

        except Exception as e:
            logger.error(f"Failed to record actual: {e}")
            return False

    async def get_accuracy_report(
        self, city: str, business_type: str, metric: str, days_back: int = 30
    ) -> Dict:
        """
        Generate accuracy report for a specific segment.

        Args:
            city: City
            business_type: Category
            metric: Metric
            days_back: Analyze last N days of history

        Returns:
            Dictionary of accuracy metrics
        """
        try:
            async with get_async_session() as session:
                if session is None:
                    return {"error": "Database not available"}

                # Get predictions with actuals recorded
                cutoff_date = datetime.utcnow() - timedelta(days=days_back)

                stmt = (
                    select(DBForecastPrediction, DBForecastActual)
                    .join(
                        DBForecastActual,
                        DBForecastPrediction.id == DBForecastActual.prediction_id,
                    )
                    .where(
                        and_(
                            DBForecastPrediction.city == city.lower(),
                            DBForecastPrediction.business_type == business_type.lower(),
                            DBForecastPrediction.metric == metric.lower(),
                            DBForecastActual.recorded_at >= cutoff_date,
                        )
                    )
                )

                result = await session.execute(stmt)
                rows = result.all()

                if len(rows) < self.min_samples_for_report:
                    return {
                        "status": "insufficient_data",
                        "city": city,
                        "business_type": business_type,
                        "metric": metric,
                        "samples_found": len(rows),
                        "min_required": self.min_samples_for_report,
                        "message": f"Need {self.min_samples_for_report} actuals, found {len(rows)}",
                    }

                # Separate calibrated vs base forecasts
                calibrated_errors = []
                base_errors = []
                directional_correct = 0
                directional_total = 0

                for prediction, actual in rows:
                    # Find the forecast value for this actual date
                    forecast_date_str = actual.date.isoformat()

                    if forecast_date_str in prediction.forecast_dates:
                        idx = prediction.forecast_dates.index(forecast_date_str)

                        calibrated_forecast = prediction.forecast_values[idx]
                        base_forecast = (
                            prediction.base_values[idx]
                            if prediction.base_values
                            else calibrated_forecast
                        )
                        actual_value = actual.actual_value

                        # Calculate errors
                        calibrated_error = abs(
                            (actual_value - calibrated_forecast) / max(actual_value, 1)
                        )
                        base_error = abs(
                            (actual_value - base_forecast) / max(actual_value, 1)
                        )

                        calibrated_errors.append(calibrated_error)
                        base_errors.append(base_error)

                        # Directional accuracy (did we predict up/down correctly?)
                        if idx > 0:
                            prev_actual = prediction.forecast_values[
                                idx - 1
                            ]  # Previous day
                            actual_direction = actual_value > prev_actual
                            forecast_direction = calibrated_forecast > prev_actual

                            if actual_direction == forecast_direction:
                                directional_correct += 1
                            directional_total += 1

                if not calibrated_errors:
                    return {"error": "No matching forecast-actual pairs found"}

                # Calculate metrics
                calibrated_mape = np.mean(calibrated_errors) * 100
                base_mape = np.mean(base_errors) * 100 if base_errors else None

                calibrated_rmse = np.sqrt(np.mean([e**2 for e in calibrated_errors]))

                directional_accuracy = (
                    (directional_correct / directional_total * 100)
                    if directional_total > 0
                    else None
                )

                # Improvement from calibration
                improvement = None
                if base_mape:
                    improvement = ((base_mape - calibrated_mape) / base_mape) * 100

                return {
                    "status": "success",
                    "city": city,
                    "business_type": business_type,
                    "metric": metric,
                    "samples_analyzed": len(calibrated_errors),
                    "period_days": days_back,
                    "calibrated": {
                        "mape": round(calibrated_mape, 2),
                        "rmse": round(calibrated_rmse, 4),
                        "directional_accuracy": round(directional_accuracy, 1)
                        if directional_accuracy
                        else None,
                    },
                    "base_timegpt": {"mape": round(base_mape, 2) if base_mape else None}
                    if base_mape
                    else None,
                    "improvement": {
                        "mape_reduction_percentage": round(improvement, 1)
                        if improvement
                        else None,
                        "calibration_better": improvement > 0 if improvement else None,
                    },
                    "summary": (
                        f"Calibration improved accuracy by {improvement:.1f}%"
                        if improvement
                        else "Need more base comparisons"
                    ),
                }

        except Exception as e:
            logger.error(f"Failed to generate accuracy report: {e}")
            return {"error": str(e)}

    async def get_calibration_effectiveness(self, days_back: int = 90) -> Dict:
        """
        Overall effectiveness of calibration across cities and business types.
        Returns:
            Summary of calibration impact
        """
        # Implementation shell for Phase 6
        return {
            "status": "analysis_pending",
            "message": "Aggregate effectiveness report under construction",
        }

    async def get_pending_predictions(self, days_old: int = 7) -> List[Dict]:
        """
        Find predictions that don't have actual values recorded yet.
        """
        try:
            async with get_async_session() as session:
                cutoff_date = datetime.utcnow() - timedelta(days=days_old)

                stmt = select(DBForecastPrediction).where(
                    and_(
                        DBForecastPrediction.created_at >= cutoff_date,
                    )
                )

                result = await session.execute(stmt)
                unmatched = result.scalars().all()

                pending = []
                today = datetime.utcnow().date()

                for pred in unmatched:
                    # Check if any forecast dates have passed
                    past_dates = []
                    for date_str in pred.forecast_dates:
                        fdate = datetime.fromisoformat(date_str).date()
                        if fdate <= today:
                            past_dates.append(date_str)

                    if past_dates:
                        pending.append(
                            {
                                "id": pred.id,
                                "city": pred.city,
                                "business_type": pred.business_type,
                                "metric": pred.metric,
                                "dates_to_record": past_dates,
                            }
                        )

                return pending

        except Exception as e:
            logger.error(f"Failed to get pending predictions: {e}")
            return []

    def calculate_mape(self, actual: List[float], forecast: List[float]) -> float:
        """Calculate Mean Absolute Percentage Error."""
        if not actual or not forecast:
            return float("inf")
        actual, forecast = np.array(actual), np.array(forecast)
        return np.mean(np.abs((actual - forecast) / actual)) * 100

    def calculate_rmse(self, actual: List[float], forecast: List[float]) -> float:
        """Calculate Root Mean Square Error."""
        if not actual or not forecast:
            return float("inf")
        actual, forecast = np.array(actual), np.array(forecast)
        return np.sqrt(np.mean((actual - forecast) ** 2))

    def calculate_mae(self, actual: List[float], forecast: List[float]) -> float:
        """Calculate Mean Absolute Error."""
        if not actual or not forecast:
            return float("inf")  # Return infinity for empty history, not 0.0
        actual, forecast = np.array(actual), np.array(forecast)
        return np.mean(np.abs(actual - forecast))


def get_forecast_tracker() -> ForecastAccuracyTracker:
    """Get the forecast accuracy tracker instance."""
    return ForecastAccuracyTracker()
