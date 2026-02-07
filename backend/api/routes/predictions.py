"""
Festival Sales Prediction API Routes
Uses TimeGPT + Ensemble models for festival-driven sales forecasting
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import List, Optional
import logging

from backend.services.analytics_store import record_prediction
from backend.services.prediction_service import (
    predict_festival_sales as predict_festival_sales_service,
)
from backend.services.persistence import save_prediction_run
from backend.api.routes.validators import (
    validate_business_type,
    validate_city,
    validate_festival,
)

router = APIRouter()
logger = logging.getLogger(__name__)


class FestivalPredictionRequest(BaseModel):
    """Request model for festival sales prediction"""
    city: str = Field(..., min_length=1, max_length=64, description="Target city (jaipur, lucknow, surat)")
    business_type: str = Field(..., min_length=1, max_length=64, description="Business type (jewelry, textiles, electronics)")
    festival: str = Field(..., min_length=1, max_length=128, description="Festival ID (e.g., diwali_2024)")
    historical_avg_daily_sales: float = Field(..., gt=0, le=1_000_000_000, description="Average daily sales in INR")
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
                "historical_avg_daily_sales": 50000
            }
        }


class FestivalPredictionResponse(BaseModel):
    """Response model for festival sales prediction"""
    prediction: dict
    factors: dict
    comparison: dict
    confidence: float
    model_used: str


@router.post("/festival", response_model=FestivalPredictionResponse)
async def predict_festival_sales(request: FestivalPredictionRequest):
    """
    Predict sales uplift for a specific festival
    
    Uses ensemble of TimeGPT, XGBoost, LightGBM, and CatBoost
    """
    try:
        city_key = validate_city(request.city)
        validate_festival(request.festival)
        business_key = validate_business_type(request.business_type)
        if request.historical_avg_daily_sales <= 0:
            raise HTTPException(status_code=400, detail="Historical average sales must be positive.")

        result = predict_festival_sales_service(
            city=city_key,
            festival=request.festival,
            business_type=business_key,
            historical_avg_daily_sales=request.historical_avg_daily_sales,
            historical_series=request.historical_series,
        )

        record_prediction(
            city=city_key,
            business_type=business_key,
            predicted_uplift=float(result.get("prediction", {}).get("expected_uplift_percent", 0.0)),
            confidence=float(result.get("confidence", 0.0)),
        )

        try:
            await save_prediction_run(
                payload={
                    "city": city_key,
                    "festival": request.festival,
                    "business_type": business_key,
                    "historical_avg_daily_sales": request.historical_avg_daily_sales,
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
async def get_upcoming_festivals(city: str, limit: int = 5):
    """Get upcoming festivals for a city"""
    from backend.services.config_loader import load_festivals, load_cities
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
        upcoming.append({
            "name": fest_key.replace("_", " ").title(),
            "id": fest_key,
            "commercial_impact": fest_data.get("commercial_impact_score", 3),
            "peak_categories": fest_data.get("peak_categories", []),
        })
    
    return {
        "city": city_key,
        "upcoming_festivals": upcoming,
        "total": len(upcoming),
    }


@router.post("/batch-predict")
async def batch_predict_festivals(cities: List[str], festival: str):
    """Batch prediction for multiple cities"""
    from backend.services.prediction_service import predict_festival_sales as predict_service
    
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
                "expected_uplift_percent": result.get("prediction", {}).get("expected_uplift_percent", 0),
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
