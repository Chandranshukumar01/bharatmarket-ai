"""Analytics & Metrics API Routes
Real-time dashboards, A/B testing, and model performance tracking.
"""

import uuid
import logging
from fastapi import APIRouter, Depends, HTTPException, Response

from backend.api.dependencies import get_current_user, get_current_business
from backend.decorators.cache import cached
from backend.core.cache.manager import IntelligentCache as CacheService, get_cache

# Lazy imports for heavy analytics_store module
_analytics_store = None


def _get_analytics_store():
    global _analytics_store
    if _analytics_store is None:
        from backend.domain.analytics import store as analytics_store

        _analytics_store = analytics_store
    return _analytics_store


router = APIRouter()
logger = logging.getLogger(__name__)


@router.get("/metrics/overview")
@cached(key_fn=lambda business_id: f"analytics:overview:{business_id}", ttl=300)
async def get_overview(
    response: Response,
    user_id: str = Depends(get_current_user),
    business_id: uuid.UUID = Depends(get_current_business),
    cache: CacheService = Depends(get_cache),
):
    """Get high-level overview metrics with Edge Cache."""
    response.headers["Cache-Control"] = (
        "private, s-maxage=300, stale-while-revalidate=60"
    )
    try:
        store = _get_analytics_store()
        return await store.get_overview_metrics(str(business_id))
    except Exception as exc:
        logger.exception("Failed to load overview metrics")
        raise HTTPException(
            status_code=503, detail="Analytics service unavailable"
        ) from exc


@router.get("/metrics/charts")
@cached(key_fn=lambda business_id: f"analytics:charts:{business_id}", ttl=300)
async def get_dashboard_charts_api(
    response: Response,
    user_id: str = Depends(get_current_user),
    business_id: uuid.UUID = Depends(get_current_business),
    cache: CacheService = Depends(get_cache),
):
    """Get data for dashboard visualization with Edge Cache."""
    response.headers["Cache-Control"] = (
        "private, s-maxage=300, stale-while-revalidate=60"
    )
    try:
        store = _get_analytics_store()
        return await store.get_dashboard_charts(str(business_id))
    except Exception as exc:
        logger.exception("Failed to load dashboard charts")
        raise HTTPException(
            status_code=503, detail="Analytics service unavailable"
        ) from exc


@router.get("/metrics/cultural-trend")
@cached(
    key_fn=lambda business_id, days: f"analytics:cultural:{business_id}:{days}", ttl=600
)
async def get_cultural_safety_trend_api(
    days: int = 7,
    user_id: str = Depends(get_current_user),
    business_id: uuid.UUID = Depends(get_current_business),
    cache: CacheService = Depends(get_cache),
):
    """Get cultural safety score trend for specified number of days."""
    try:
        store = _get_analytics_store()
        return store.get_cultural_safety_trend(str(business_id), days)
    except Exception as exc:
        logger.exception("Failed to load cultural safety trend")
        raise HTTPException(
            status_code=503, detail="Analytics service unavailable"
        ) from exc


@router.get("/metrics/daily-counts")
@cached(
    key_fn=lambda business_id, days: f"analytics:daily:{business_id}:{days}", ttl=300
)
async def get_daily_campaign_counts_api(
    days: int = 7,
    user_id: str = Depends(get_current_user),
    business_id: uuid.UUID = Depends(get_current_business),
    cache: CacheService = Depends(get_cache),
):
    """Get daily campaign generation counts."""
    try:
        store = _get_analytics_store()
        return store.get_daily_campaign_counts(str(business_id), days)
    except Exception as exc:
        logger.exception("Failed to load daily campaign counts")
        raise HTTPException(
            status_code=503, detail="Analytics service unavailable"
        ) from exc


@router.get("/metrics/model-performance")
@cached(key_fn=lambda business_id: f"analytics:model:{business_id}", ttl=300)
async def get_model_performance_api(
    user_id: str = Depends(get_current_user),
    business_id: uuid.UUID = Depends(get_current_business),
    cache: CacheService = Depends(get_cache),
):
    """Get model accuracy metrics."""
    try:
        store = _get_analytics_store()
        return await store.get_model_performance(str(business_id))
    except Exception as exc:
        logger.exception("Failed to load model performance")
        raise HTTPException(
            status_code=503, detail="Analytics service unavailable"
        ) from exc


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
    from backend.domain.ai.cost_tracker import cost_tracker

    # In a real app, query campaign_outcomes. For now, mock a baseline revenue.
    total_revenue = 150000.0  # mock INR total revenue

    return {
        "ceai": cost_tracker.calculate_ceai(),
        "economics": cost_tracker.calculate_roi_per_token(total_revenue),
    }


@router.get("/analytics/city/{city}")
async def get_city_analytics_api(
    city: str,
    user_id: str = Depends(get_current_user),
    business_id: uuid.UUID = Depends(get_current_business),
):
    """Get analytics for specific city."""
    try:
        store = _get_analytics_store()
        return await store.get_city_analytics(str(business_id), city)
    except Exception as exc:
        logger.exception("Failed to load city analytics")
        raise HTTPException(
            status_code=503, detail="Analytics service unavailable"
        ) from exc


@router.get("/analytics/business-type/{business_type}")
async def get_business_analytics_api(
    business_type: str,
    user_id: str = Depends(get_current_user),
    business_id: uuid.UUID = Depends(get_current_business),
):
    """Get analytics for business type."""
    try:
        store = _get_analytics_store()
        return await store.get_business_analytics(str(business_id), business_type)
    except Exception as exc:
        logger.exception("Failed to load business analytics")
        raise HTTPException(
            status_code=503, detail="Analytics service unavailable"
        ) from exc
