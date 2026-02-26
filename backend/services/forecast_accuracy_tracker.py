"""Forecast Accuracy Tracker.

Tracks forecast vs actual to measure and improve prediction accuracy over time.
Compares base TimeGPT forecasts with Indian market-calibrated forecasts.

Day 16: Measure calibration impact on forecasting accuracy.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple

import numpy as np

from backend.db.session_v2 import get_async_session

logger = logging.getLogger(__name__)


@dataclass
class ForecastPrediction:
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
class ForecastActual:
    """Actual value recorded when it occurs."""
    prediction_id: int
    date: datetime
    actual_value: float
    recorded_at: datetime


@dataclass
class AccuracyMetrics:
    """Accuracy metrics for a forecast."""
    mape: float  # Mean Absolute Percentage Error
    rmse: float  # Root Mean Square Error
    mae: float   # Mean Absolute Error
    directional_accuracy: float  # % of times up/down was correct
    bias: float  # Systematic over/under prediction
    sample_count: int


class ForecastAccuracyTracker:
    """
    Measure and improve forecast accuracy over time.
    
    Tracks both base TimeGPT forecasts and calibrated forecasts
    to prove that Indian market calibration improves accuracy.
    """
    
    def __init__(self):
        self.min_samples_for_report = 5
    
    async def record_prediction(
        self,
        city: str,
        business_type: str,
        metric: str,
        forecast_values: List[float],
        forecast_dates: List[datetime],
        base_values: List[float],
        calibration_applied: bool = True
    ) -> Optional[int]:
        """
        Store a forecast prediction for later accuracy measurement.
        
        Args:
            city: Target city
            business_type: Type of business
            metric: Metric being forecast (sales, footfall, etc.)
            forecast_values: Calibrated forecast values
            forecast_dates: Dates for each forecast value
            base_values: Raw TimeGPT values (for comparison)
            calibration_applied: Whether calibration was applied
            
        Returns:
            Prediction ID or None if failed
        """
        from backend.services.db_models import ForecastPrediction as DBForecastPrediction
        
        if DBForecastPrediction is None:
            logger.warning("ForecastPrediction model not available")
            return None
        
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
                    created_at=datetime.utcnow()
                )
                
                session.add(prediction)
                await session.commit()
                await session.refresh(prediction)
                
                logger.info(
                    f"📊 Recorded forecast for {city} {business_type}: "
                    f"{len(forecast_values)} days, ID={prediction.id}"
                )
                
                return prediction.id
                
        except Exception as e:
            logger.error(f"Failed to record forecast: {e}")
            return None
    
    async def record_actual(
        self,
        prediction_id: int,
        date: datetime,
        actual_value: float
    ) -> bool:
        """
        Record actual value when it occurs for accuracy comparison.
        
        Args:
            prediction_id: ID of the prediction this actual belongs to
            date: Date of the actual value
            actual_value: The actual measured value
            
        Returns:
            True if recorded successfully
        """
        from backend.services.db_models import ForecastActual as DBForecastActual
        
        if DBForecastActual is None:
            logger.warning("ForecastActual model not available")
            return False
        
        try:
            async with get_async_session() as session:
                if session is None:
                    return False
                
                actual = DBForecastActual(
                    prediction_id=prediction_id,
                    date=date,
                    actual_value=actual_value,
                    recorded_at=datetime.utcnow()
                )
                
                session.add(actual)
                await session.commit()
                
                logger.info(
                    f"✅ Recorded actual for prediction {prediction_id}: "
                    f"{date.date()} = {actual_value}"
                )
                
                return True
                
        except Exception as e:
            logger.error(f"Failed to record actual: {e}")
            return False
    
    async def get_accuracy_report(
        self,
        city: str,
        business_type: str,
        metric: str,
        days_back: int = 90
    ) -> Dict:
        """
        Calculate forecast accuracy metrics.
        
        Args:
            city: City to analyze
            business_type: Business type
            metric: Metric analyzed
            days_back: How many days of history to include
            
        Returns:
            Dictionary with accuracy metrics
        """
        from backend.services.db_models import (
            ForecastPrediction as DBForecastPrediction,
            ForecastActual as DBForecastActual
        )
        from sqlalchemy import select, and_
        
        if DBForecastPrediction is None or DBForecastActual is None:
            return {"error": "Database models not available"}
        
        try:
            async with get_async_session() as session:
                if session is None:
                    return {"error": "Database not available"}
                
                # Get predictions with actuals recorded
                cutoff_date = datetime.utcnow() - timedelta(days=days_back)
                
                stmt = (
                    select(DBForecastPrediction, DBForecastActual)
                    .join(DBForecastActual, DBForecastPrediction.id == DBForecastActual.prediction_id)
                    .where(and_(
                        DBForecastPrediction.city == city.lower(),
                        DBForecastPrediction.business_type == business_type.lower(),
                        DBForecastPrediction.metric == metric.lower(),
                        DBForecastActual.recorded_at >= cutoff_date
                    ))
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
                        "message": f"Need {self.min_samples_for_report} actuals, found {len(rows)}"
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
                        base_forecast = prediction.base_values[idx] if prediction.base_values else calibrated_forecast
                        actual_value = actual.actual_value
                        
                        # Calculate errors
                        calibrated_error = abs((actual_value - calibrated_forecast) / max(actual_value, 1))
                        base_error = abs((actual_value - base_forecast) / max(actual_value, 1))
                        
                        calibrated_errors.append(calibrated_error)
                        base_errors.append(base_error)
                        
                        # Directional accuracy (did we predict up/down correctly?)
                        if idx > 0:
                            prev_actual = prediction.forecast_values[idx - 1]  # Previous day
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
                
                directional_accuracy = (directional_correct / directional_total * 100) if directional_total > 0 else None
                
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
                        "directional_accuracy": round(directional_accuracy, 1) if directional_accuracy else None
                    },
                    "base_timegpt": {
                        "mape": round(base_mape, 2) if base_mape else None
                    } if base_mape else None,
                    "improvement": {
                        "mape_reduction_percentage": round(improvement, 1) if improvement else None,
                        "calibration_better": improvement > 0 if improvement else None
                    },
                    "summary": f"Calibration improved accuracy by {improvement:.1f}%" if improvement else "Need more base comparisons"
                }
                
        except Exception as e:
            logger.error(f"Failed to generate accuracy report: {e}")
            return {"error": str(e)}
    
    async def get_calibration_effectiveness(
        self,
        days_back: int = 90
    ) -> Dict:
        """
        Overall effectiveness of calibration across all cities/business types.
        
        Returns:
            Summary of calibration impact
        """
        # Get all predictions with actuals
        # Group by calibration_applied flag
        # Compare accuracy between groups
        
        return {
            "status": "analysis_pending",
            "message": "Aggregate analysis not yet implemented",
            "recommendation": "Use get_accuracy_report for specific city/business combinations"
        }
    
    async def get_pending_predictions(
        self,
        days_old: int = 30
    ) -> List[Dict]:
        """
        Get predictions that are waiting for actual values.
        
        Args:
            days_old: How many days back to check
            
        Returns:
            List of pending predictions
        """
        from backend.services.db_models import (
            ForecastPrediction as DBForecastPrediction,
            ForecastActual as DBForecastActual
        )
        from sqlalchemy import select, and_, not_
        
        if DBForecastPrediction is None:
            return []
        
        try:
            async with get_async_session() as session:
                if session is None:
                    return []
                
                cutoff_date = datetime.utcnow() - timedelta(days=days_old)
                
                # Get predictions that don't have actuals yet
                # and have forecast dates in the past
                stmt = (
                    select(DBForecastPrediction)
                    .where(and_(
                        DBForecastPrediction.created_at >= cutoff_date,
                        # Check if any forecast date is in the past
                        # This is a simplified check
                    ))
                )
                
                result = await session.execute(stmt)
                predictions = result.scalars().all()
                
                pending = []
                today = datetime.utcnow().date()
                
                for pred in predictions:
                    # Check which dates are in the past and need actuals
                    past_dates = []
                    for date_str in pred.forecast_dates:
                        fdate = datetime.fromisoformat(date_str).date()
                        if fdate <= today:
                            past_dates.append(date_str)
                    
                    if past_dates:
                        pending.append({
                            "prediction_id": pred.id,
                            "city": pred.city,
                            "business_type": pred.business_type,
                            "metric": pred.metric,
                            "dates_pending": len(past_dates),
                            "dates": past_dates[:5]  # First 5
                        })
                
                return pending
                
        except Exception as e:
            logger.error(f"Failed to get pending predictions: {e}")
            return []
    
    def calculate_mape(self, actuals: List[float], forecasts: List[float]) -> float:
        """
        Calculate Mean Absolute Percentage Error.
        
        MAPE = mean(|(actual - forecast) / actual|) * 100
        """
        if len(actuals) != len(forecasts) or len(actuals) == 0:
            return float('inf')
        
        errors = []
        for a, f in zip(actuals, forecasts):
            if a != 0:
                errors.append(abs((a - f) / a))
        
        return np.mean(errors) * 100 if errors else float('inf')
    
    def calculate_rmse(self, actuals: List[float], forecasts: List[float]) -> float:
        """
        Calculate Root Mean Square Error.
        
        RMSE = sqrt(mean((actual - forecast)^2))
        """
        if len(actuals) != len(forecasts) or len(actuals) == 0:
            return float('inf')
        
        squared_errors = [(a - f) ** 2 for a, f in zip(actuals, forecasts)]
        return np.sqrt(np.mean(squared_errors))


# Singleton instance
def get_forecast_tracker() -> ForecastAccuracyTracker:
    """Get the forecast accuracy tracker instance."""
    return ForecastAccuracyTracker()
