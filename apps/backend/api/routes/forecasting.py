"""Forecasting API Routes with Indian Market Calibration.

Exposes calibrated forecasting and accuracy tracking endpoints.

Day 16: Forecasting Accuracy Mastery
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Path, Query
from pydantic import BaseModel

from backend.domain.prediction.timegpt import get_timegpt_client
from backend.domain.prediction.forecast_tracker import get_forecast_tracker
from backend.domain.prediction.market_calibration import IndianMarketCalendar

router = APIRouter(prefix="/predictions", tags=["Forecasting"])


class CalibratedForecastRequest(BaseModel):
    """Request for calibrated forecast."""

    city: str
    business_type: str
    metric: str = "sales"
    horizon_days: int = 30
    historical_avg_daily_sales: Optional[float] = None


class RecordActualRequest(BaseModel):
    """Request to record actual value."""

    prediction_id: int
    date: str  # ISO format
    actual_value: float


@router.post("/calibrated", response_model=Dict[str, Any])
async def get_calibrated_forecast(request: CalibratedForecastRequest):
    """
    Get Indian market-calibrated forecast.

    Applies festival, payday, regional, and weather factors to TimeGPT forecast.

    **Example Response:**
    ```json
    {
      "city": "Mumbai",
      "business_type": "jewelry",
      "forecast": {
        "values": [50000, 75000, 125000, 180000, ...],
        "dates": ["2026-11-10", "2026-11-11", "2026-11-12", ...],
        "mean": 95000
      },
      "uplift_percent": 85.0,
      "confidence": 0.92,
      "key_factors": [
        {"type": "festival", "name": "Diwali", "impact": 2.5, ...}
      ]
    }
    ```
    """
    try:
        client = get_timegpt_client()

        result = await client.forecast_with_calibration(
            city=request.city,
            business_type=request.business_type,
            metric=request.metric,
            horizon_days=request.horizon_days,
            historical_avg_daily_sales=request.historical_avg_daily_sales,
        )

        if not result:
            raise HTTPException(status_code=500, detail="Forecast generation failed")

        return result

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/accuracy/{city}/{business_type}", response_model=Dict[str, Any])
async def get_forecast_accuracy(
    city: str = Path(..., description="City name"),
    business_type: str = Path(..., description="Business type"),
    metric: str = Query("sales", description="Metric analyzed"),
    days_back: int = Query(90, description="Days of history to analyze"),
):
    """
    Get forecast accuracy report for a city/business combination.

    Compares calibrated forecasts vs actual outcomes.
    Shows MAPE, RMSE, directional accuracy.

    **Example:**
    ```
    GET /predictions/accuracy/Mumbai/jewelry?metric=sales&days_back=90
    ```
    """
    try:
        tracker = get_forecast_tracker()

        report = await tracker.get_accuracy_report(
            city=city, business_type=business_type, metric=metric, days_back=days_back
        )

        return report

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/record-actual", response_model=Dict[str, Any])
async def record_actual_outcome(request: RecordActualRequest):
    """
    Record actual outcome for a forecast to measure accuracy.

    Used to feed the accuracy tracking system.
    """
    try:
        tracker = get_forecast_tracker()

        date = datetime.fromisoformat(request.date)

        success = await tracker.record_actual(
            prediction_id=request.prediction_id,
            date=date,
            actual_value=request.actual_value,
        )

        if success:
            return {
                "status": "success",
                "message": "Actual value recorded for accuracy tracking",
            }
        else:
            raise HTTPException(status_code=500, detail="Failed to record actual value")

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/pending", response_model=List[Dict[str, Any]])
async def get_pending_predictions(
    days_old: int = Query(30, description="How many days back to check"),
    limit: int = Query(100, ge=1, le=1000, description="Maximum results to return"),
    offset: int = Query(0, ge=0, description="Number of results to skip"),
):
    """
    Get forecasts that are waiting for actual values.

    Shows which predictions need actual outcomes recorded.
    """
    try:
        tracker = get_forecast_tracker()

        pending = await tracker.get_pending_predictions(days_old=days_old)
        
        # Apply pagination
        total = len(pending)
        paginated = pending[offset:offset + limit]
        
        return {
            "items": paginated,
            "total": total,
            "limit": limit,
            "offset": offset,
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/festival-calendar", response_model=List[Dict[str, Any]])
async def get_festival_calendar(
    year: int = Query(2026, description="Year for calendar"),
):
    """
    Get Indian festival calendar with commercial impact data.

    Shows all festivals and their expected impact on sales.
    """
    try:
        calendar = IndianMarketCalendar.get_festival_calendar(year)
        return calendar
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/city-insights/{city}", response_model=Dict[str, Any])
async def get_city_insights(city: str = Path(..., description="City name")):
    """
    Get forecasting insights for a specific city.

    Shows city tier, observed festivals, peak seasons, and multiplier.
    """
    try:
        insights = IndianMarketCalendar.get_city_insights(city)
        return insights
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/comparison/{city}/{business_type}", response_model=Dict[str, Any])
async def compare_calibrated_vs_base(
    city: str = Path(..., description="City name"),
    business_type: str = Path(..., description="Business type"),
    horizon_days: int = Query(30, description="Forecast horizon"),
):
    """
    Side-by-side comparison of base TimeGPT vs calibrated forecast.

    Shows exactly how much calibration improves the forecast.
    """
    try:
        client = get_timegpt_client()

        # Get calibrated forecast
        calibrated = await client.forecast_with_calibration(
            city=city, business_type=business_type, horizon_days=horizon_days
        )

        if not calibrated:
            raise HTTPException(status_code=500, detail="Forecast generation failed")

        # Extract comparison data
        base_mean = calibrated["base_forecast"]["mean"]
        calibrated_mean = calibrated["forecast"]["mean"]
        uplift = calibrated["uplift_percent"]

        return {
            "city": city,
            "business_type": business_type,
            "comparison": {
                "base_timegpt": {
                    "mean_daily": base_mean,
                    "total_forecast": base_mean * horizon_days,
                },
                "calibrated": {
                    "mean_daily": calibrated_mean,
                    "total_forecast": calibrated_mean * horizon_days,
                },
                "improvement": {
                    "uplift_percent": uplift,
                    "additional_revenue": (calibrated_mean - base_mean) * horizon_days,
                },
            },
            "key_factors": calibrated["key_factors"],
            "confidence": calibrated["confidence"],
            "sample_daily_values": {
                "base": calibrated["base_forecast"]["values"][:5],
                "calibrated": calibrated["forecast"]["values"][:5],
            },
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
