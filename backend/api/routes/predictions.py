"""Festival Sales Prediction API Routes
Uses TimeGPT + Ensemble models for festival-driven sales forecasting.
"""

import logging
from typing import List, Optional

from fastapi import APIRouter, HTTPException
from fastapi_cache.decorator import cache
from pydantic import BaseModel, Field

from backend.api.routes.validators import (
    validate_business_type,
    validate_city,
    validate_festival,
)
from backend.services.analytics_store import record_prediction
from backend.services.persistence import save_prediction_run
from backend.services.prediction_service import (
    predict_festival_sales as predict_festival_sales_service,
)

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


@router.post("/festival", response_model=FestivalPredictionResponse)
@cache(expire=3600)
async def predict_festival_sales(prediction_request: FestivalPredictionRequest):
    """Predict sales uplift for a specific festival.

    Uses an ensemble of TimeGPT, XGBoost, LightGBM, and CatBoost models
    combined with GraphRAG cultural context for hyperlocal predictions.

    **Example Request:**
    ```json
    {
        "city": "jaipur",
        "business_type": "jewelry",
        "festival": "dhanteras_2024",
        "historical_avg_daily_sales": 50000
    }
    ```

    **Example Response:**
    ```json
    {
        "prediction": {
            "expected_uplift_percent": 45.2,
            "predicted_daily_sales": 72600,
            "confidence_interval": [65000, 82000]
        },
        "factors": {
            "city_festival_match": 1.3,
            "business_sensitivity": 1.5,
            "historical_trend": 1.1
        },
        "comparison": {
            "last_year_uplift": 42.0,
            "industry_avg": 35.0
        },
        "confidence": 0.85,
        "model_used": "ensemble_v1"
    }
    ```
    """
    try:
        city_key = validate_city(prediction_request.city)
        validate_festival(prediction_request.festival)
        business_key = validate_business_type(prediction_request.business_type)
        if prediction_request.historical_avg_daily_sales <= 0:
            raise HTTPException(
                status_code=400, detail="Historical average sales must be positive."
            )

        result = predict_festival_sales_service(
            city=city_key,
            festival=prediction_request.festival,
            business_type=business_key,
            historical_avg_daily_sales=prediction_request.historical_avg_daily_sales,
            historical_series=prediction_request.historical_series,
        )

        prediction_data = result.get("prediction") if isinstance(result, dict) else {}
        if not isinstance(prediction_data, dict):
            prediction_data = {}

        record_prediction(
            city=city_key,
            business_type=business_key,
            predicted_uplift=float(
                prediction_data.get("expected_uplift_percent", 0.0)
            ),
            confidence=float(result.get("confidence", 0.0)) if isinstance(result, dict) else 0.0,
        )

        try:
            await save_prediction_run(
                payload={
                    "city": city_key,
                    "festival": prediction_request.festival,
                    "business_type": business_key,
                    "historical_avg_daily_sales": prediction_request.historical_avg_daily_sales,
                },
                result=result,
            )
        except Exception:
            logger.exception("Failed to persist prediction run")

        return result
    except HTTPException:
        raise
    except Exception:
        logger.exception("Festival prediction failed")
        raise HTTPException(status_code=500, detail="Prediction failed.")


@router.get("/festivals/{city}")
@cache(expire=3600)
async def get_upcoming_festivals(city: str, limit: int = 5):
    """Get upcoming festivals for a city."""
    from backend.services.config_loader import load_festivals
    from config.settings import CITY_CONFIG

    city_key = city.lower()

    # Get city-specific festivals from config
    city_info = CITY_CONFIG.get(city_key, {})
    key_festivals = city_info.get("key_festivals", [])

    # Load festival details
    festivals = load_festivals()

    upcoming = []
    for fest_key in key_festivals[:limit]:
        fest_data = festivals.get(fest_key, {})
        upcoming.append(
            {
                "name": fest_key.replace("_", " ").title(),
                "id": fest_key,
                "commercial_impact": fest_data.get("commercial_impact_score", 3),
                "peak_categories": fest_data.get("peak_categories", []),
            }
        )

    return {
        "city": city_key,
        "upcoming_festivals": upcoming,
        "total": len(upcoming),
    }


@router.post("/batch-predict")
@cache(expire=3600)
async def batch_predict_festivals(cities: List[str], festival: str):
    """Batch prediction for multiple cities."""
    from backend.services.prediction_service import (
        predict_festival_sales as predict_service,
    )

    predictions = {}
    errors = []

    for city in cities:
        try:
            city_key = validate_city(city)
            result = predict_service(
                city=city_key,
                festival=festival,
                business_type="retail",  # Default for batch
                historical_avg_daily_sales=50000,  # Default baseline
            )
            predictions[city_key] = {
                "expected_uplift_percent": result.get("prediction", {}).get(
                    "expected_uplift_percent", 0
                ),
                "confidence": result.get("confidence", 0),
            }
        except HTTPException as e:
            errors.append({"city": city, "error": e.detail})
        except Exception as e:
            errors.append({"city": city, "error": str(e)})

    return {
        "festival": festival,
        "predictions": predictions,
        "errors": errors if errors else None,
    }
