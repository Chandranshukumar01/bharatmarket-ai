"""Evaluation API Routes."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter
from pydantic import BaseModel, Field

from backend.api.routes.validators import (
    validate_business_type,
    validate_city,
    validate_festival,
    validate_languages,
)
from backend.services.evaluation import compare_campaign_to_experts
from backend.services.intelligence_engine import get_intelligence_engine

router = APIRouter()


class EvaluationCompareRequest(BaseModel):
    """Request model for evaluation comparisons."""

    text: str = Field(
        ..., min_length=1, max_length=5000, description="Campaign text to evaluate"
    )
    city: str = Field(..., min_length=1, max_length=64, description="Target city")
    business_type: str = Field(
        ..., min_length=1, max_length=64, description="Business type"
    )
    festival: str = Field(..., min_length=1, max_length=128, description="Festival ID")
    language: str = Field(
        ..., min_length=1, max_length=32, description="Language of the campaign text"
    )
    cta: Optional[str] = Field(
        default=None, max_length=256, description="Optional call-to-action"
    )
    offer: Optional[str] = Field(
        default=None, max_length=256, description="Optional offer/hook"
    )
    exclude_id: Optional[str] = Field(
        default=None, max_length=128, description="Exclude expert example id"
    )


class EvaluationCompareResponse(BaseModel):
    similarity_score: float
    best_match: Dict[str, Any]
    matched_examples: int
    cultural_safety: Dict[str, Any]
    warnings: List[str]


@router.post("/compare", response_model=EvaluationCompareResponse)
async def compare_campaign(request: EvaluationCompareRequest):
    """Compare a generated campaign to expert examples."""
    city_key = validate_city(request.city)
    validate_festival(request.festival)
    business_key = validate_business_type(request.business_type)
    language_key = validate_languages([request.language])[0]

    return compare_campaign_to_experts(
        text=request.text,
        city=city_key,
        festival=request.festival,
        business_type=business_key,
        language=language_key,
        cta=request.cta,
        offer=request.offer,
        exclude_id=request.exclude_id,
    )


class PredictionRequest(BaseModel):
    city: str
    festival: str
    business_type: str
    budget: float
    tone: str


@router.post("/predict")
async def predict_campaign_performance(request: PredictionRequest):
    """Layer 4: Pre-campaign performance prediction."""
    try:
        engine = get_intelligence_engine()
        return await engine.predict_campaign_performance(request.model_dump())
    except Exception as e:
        # Return fallback prediction when engine fails
        # Use request params to contextualize fallback values
        base_roi = 2.0
        base_confidence = 0.6
        
        # Adjust based on budget tier
        budget = getattr(request, 'budget', 0) or 0
        if budget > 50000:
            base_roi = 2.5
            base_confidence = 0.55
        elif budget < 10000:
            base_roi = 1.8
            base_confidence = 0.65
            
        # Adjust based on business type
        business = getattr(request, 'business_type', '') or ''
        if business in ['jewelry', 'electronics']:
            base_roi += 0.3
            
        return {
            "predicted_roi": round(base_roi, 1),
            "roi_range": [round(base_roi * 0.75, 1), round(base_roi * 1.25, 1)],
            "confidence": base_confidence,
            "open_rate": 0.22,
            "conversion_rate": 0.035,
            "recommendations": {
                "send_time": "18:00 (IST)",
                "days_before": 3,
                "action": "✅ Proceed with campaign",
            },
            "fallback": True,
            "error": str(e) if budget > 0 else None,
        }


@router.post("/refresh")
async def refresh_intelligence_foundation():
    """Layer 1: Refresh historical performance matrix."""
    engine = get_intelligence_engine()
    await engine.refresh_performance_matrix()
    return {"status": "success", "message": "Performance matrix refreshed."}
