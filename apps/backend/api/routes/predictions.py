"""Festival Sales Prediction API Routes
Uses TimeGPT + Ensemble models for festival-driven sales forecasting.
"""

import logging
from typing import List, Optional

from fastapi import APIRouter, HTTPException
from fastapi_cache.decorator import cache
from ...core.cache.prediction import cached, festival_city_key
from pydantic import BaseModel, Field

from backend.domain.prediction.orchestrator import (
    orchestrate_festival_prediction,
    get_upcoming_festivals_for_city,
    batch_predict_festivals,
    PredictionValidationError,
    PredictionServiceError,
)


class BatchPredictionRequest(BaseModel):
    """Request model for batch festival sales prediction."""

    cities: List[str] = Field(..., description="List of city IDs")
    festival: str = Field(..., description="Festival ID (e.g., diwali_2024)")


router = APIRouter()
logger = logging.getLogger(__name__)


class FestivalPredictionRequest(BaseModel):
    """Request model for festival sales prediction."""

    city: str = Field(
        ...,
        min_length=1,
        max_length=64,
        description="Target city (jaipur, lucknow, surat)",
    )
    business_type: str = Field(
        ...,
        min_length=1,
        max_length=64,
        description="Business type (jewelry, textiles, electronics)",
    )
    festival: str = Field(
        ..., min_length=1, max_length=128, description="Festival ID (e.g., diwali_2024)"
    )
    historical_avg_daily_sales: float = Field(
        ..., gt=0, le=1_000_000_000, description="Average daily sales in INR"
    )
    historical_series: Optional[List[dict]] = Field(
        default=None,
        max_length=730,
        description="Optional daily historical series for TimeGPT as list of {ds, y} objects",
    )

    class Config:
        json_schema_extra = {
            "example": {
                "city": "jaipur",
                "business_type": "jewelry",
                "festival": "dhanteras_2024",
                "historical_avg_daily_sales": 50000,
            }
        }


class FestivalPredictionResponse(BaseModel):
    """Response model for festival sales prediction."""

    prediction: dict
    factors: dict
    comparison: dict
    confidence: float
    model_used: str


from fastapi.responses import ORJSONResponse

@router.post("/festival", response_class=ORJSONResponse)
async def predict_festival_sales(prediction_request: FestivalPredictionRequest):
    """Predict sales uplift for a specific festival (Synchronous)."""
    try:
        result = await orchestrate_festival_prediction(
            city=prediction_request.city,
            festival=prediction_request.festival,
            business_type=prediction_request.business_type,
            historical_avg_daily_sales=prediction_request.historical_avg_daily_sales,
            historical_series=prediction_request.historical_series,
        )
        return ORJSONResponse(content=result)
    except PredictionValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except PredictionServiceError as e:
        logger.exception("Festival prediction failed")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/festival/async")
async def predict_festival_sales_async(prediction_request: FestivalPredictionRequest):
    """
    Predict sales uplift for a specific festival (Asynchronous).
    Returns a task_id for polling.
    """
    try:
        from backend.tasks.prediction_tasks import generate_prediction_async
        
        task = generate_prediction_async.delay(
            city=prediction_request.city,
            festival=prediction_request.festival,
            business_type=prediction_request.business_type,
            historical_avg_daily_sales=prediction_request.historical_avg_daily_sales,
            historical_series=prediction_request.historical_series,
        )
        
        return {
            "task_id": str(task.id),
            "status": "submitted",
            "message": "Prediction task submitted to background workers"
        }
    except Exception as e:
        logger.exception("Async prediction submission failed")
        raise HTTPException(status_code=500, detail=f"Failed to submit background task: {e}")


@router.get("/festivals/{city}")
@cache(expire=3600)
async def get_upcoming_festivals(city: str, limit: int = 5):
    """Get upcoming festivals for a city."""
    try:
        return get_upcoming_festivals_for_city(city, limit)
    except PredictionValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception:
        logger.exception("Failed to get upcoming festivals")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post("/batch-predict")
@cache(expire=3600)
async def batch_predict_festivals_endpoint(request: BatchPredictionRequest):
    """Batch prediction for multiple cities."""
    try:
        return await batch_predict_festivals(request.cities, request.festival)
    except PredictionValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception:
        logger.exception("Batch prediction failed")
        raise HTTPException(status_code=500, detail="Internal server error")
