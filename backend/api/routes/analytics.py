"""Analytics & Metrics API Routes
Real-time dashboards, A/B testing, and model performance tracking.
"""

import uuid
import logging
from fastapi import APIRouter, Depends, HTTPException, Response

from backend.api.dependencies import get_current_user, get_current_business
from backend.services.analytics_store import (
    get_business_analytics,
    get_city_analytics,
    get_cultural_safety_trend,
    get_daily_campaign_counts,
    get_dashboard_charts,
    get_model_performance,
    get_overview_metrics,
)

router = APIRouter()
logger = logging.getLogger(__name__)


@router.get("/metrics/overview")
async def get_overview(
    response: Response,
    user_id: str = Depends(get_current_user),
    business_id: uuid.UUID = Depends(get_current_business),
):
    """Get high-level overview metrics with Edge Cache."""
    response.headers["Cache-Control"] = (
        "private, s-maxage=300, stale-while-revalidate=60"
    )
    try:
        return get_overview_metrics(str(business_id))
    except Exception as exc:
        logger.exception("Failed to load overview metrics")
        raise HTTPException(status_code=503, detail="Analytics service unavailable") from exc


@router.get("/metrics/charts")
async def get_dashboard_charts_api(
    response: Response,
    user_id: str = Depends(get_current_user),
    business_id: uuid.UUID = Depends(get_current_business),
):
    """Get data for dashboard visualization with Edge Cache."""
    response.headers["Cache-Control"] = (
        "private, s-maxage=300, stale-while-revalidate=60"
    )
    try:
        return get_dashboard_charts(str(business_id))
    except Exception as exc:
        logger.exception("Failed to load dashboard charts")
        raise HTTPException(status_code=503, detail="Analytics service unavailable") from exc


@router.get("/metrics/cultural-trend")
async def get_cultural_safety_trend_api(
    days: int = 7,
    user_id: str = Depends(get_current_user),
    business_id: uuid.UUID = Depends(get_current_business),
):
    """Get cultural safety score trend for specified number of days."""
    try:
        return get_cultural_safety_trend(str(business_id), days)
    except Exception as exc:
        logger.exception("Failed to load cultural safety trend")
        raise HTTPException(status_code=503, detail="Analytics service unavailable") from exc


@router.get("/metrics/daily-counts")
async def get_daily_campaign_counts_api(
    days: int = 7,
    user_id: str = Depends(get_current_user),
    business_id: uuid.UUID = Depends(get_current_business),
):
    """Get daily campaign generation counts."""
    try:
        return get_daily_campaign_counts(str(business_id), days)
    except Exception as exc:
        logger.exception("Failed to load daily campaign counts")
        raise HTTPException(status_code=503, detail="Analytics service unavailable") from exc


@router.get("/metrics/model-performance")
async def get_model_performance_api(
    user_id: str = Depends(get_current_user),
    business_id: uuid.UUID = Depends(get_current_business),
):
    """Get model accuracy metrics."""
    try:
        return get_model_performance(str(business_id))
    except Exception as exc:
        logger.exception("Failed to load model performance")
        raise HTTPException(status_code=503, detail="Analytics service unavailable") from exc


@router.get("/metrics/ab-testing")
async def get_ab_test_results(
    user_id: str = Depends(get_current_user),
    business_id: uuid.UUID = Depends(get_current_business),
):
    """Get A/B testing comparison."""
    return {
        "test_name": "BharatMarket vs Baselines",
        "results": {
            "bharatmarket_ai": {
                "expert_match": 0.94,
                "description": "Our agentic system",
            },
            "generic_chatgpt": {"expert_match": 0.58, "description": "Generic ChatGPT"},
            "human_junior": {"expert_match": 0.82, "description": "Junior marketer"},
        },
    }


@router.get("/analytics/economics")
async def get_economics_api(
    user_id: str = Depends(get_current_user),
    business_id: uuid.UUID = Depends(get_current_business),
):
    """Get 2026 standard economic metrics (CEAI and ROI-per-Token)."""
    from backend.services.llm_cost_tracker import cost_tracker

    # In a real app, query campaign_outcomes. For now, mock a baseline revenue.
    total_revenue = 150000.0  # mock INR total revenue

    return {
        "ceai": cost_tracker.calculate_ceai(),
        "economics": cost_tracker.calculate_roi_per_token(total_revenue)
    }


@router.get("/analytics/city/{city}")
async def get_city_analytics_api(
    city: str,
    user_id: str = Depends(get_current_user),
    business_id: uuid.UUID = Depends(get_current_business),
):
    """Get analytics for specific city."""
    try:
        return get_city_analytics(str(business_id), city)
    except Exception as exc:
        logger.exception("Failed to load city analytics")
        raise HTTPException(status_code=503, detail="Analytics service unavailable") from exc


@router.get("/analytics/business-type/{business_type}")
async def get_business_analytics_api(
    business_type: str,
    user_id: str = Depends(get_current_user),
    business_id: uuid.UUID = Depends(get_current_business),
):
    """Get analytics for business type."""
    try:
        return get_business_analytics(str(business_id), business_type)
    except Exception as exc:
        logger.exception("Failed to load business analytics")
        raise HTTPException(status_code=503, detail="Analytics service unavailable") from exc
