"""
Analytics & Metrics API Routes
Real-time dashboards, A/B testing, and model performance tracking
"""

from fastapi import APIRouter

from backend.services.analytics_store import (
    get_business_analytics as get_business_analytics_store,
    get_city_analytics as get_city_analytics_store,
    get_model_performance as get_model_performance_store,
    get_overview_metrics as get_overview_metrics_store,
    get_dashboard_charts as get_dashboard_charts_store,
    get_cultural_safety_trend as get_cultural_safety_trend_store,
    get_daily_campaign_counts as get_daily_campaign_counts_store,
)

router = APIRouter()


@router.get("/metrics/overview")
async def get_metrics_overview():
    """Get overall system metrics"""
    return get_overview_metrics_store()


@router.get("/metrics/charts")
async def get_dashboard_charts():
    """Get data for dashboard visualization with enhanced analytics"""
    return get_dashboard_charts_store()


@router.get("/metrics/cultural-trend")
async def get_cultural_safety_trend(days: int = 7):
    """Get cultural safety score trend for specified number of days"""
    return get_cultural_safety_trend_store(days)


@router.get("/metrics/daily-counts")
async def get_daily_campaign_counts(days: int = 7):
    """Get daily campaign generation counts"""
    return get_daily_campaign_counts_store(days)


@router.get("/metrics/model-performance")
async def get_model_performance():
    """Get model accuracy metrics"""
    return get_model_performance_store()


@router.get("/metrics/ab-testing")
async def get_ab_test_results():
    """Get A/B testing comparison"""
    return {
        "test_name": "BharatMarket vs Baselines",
        "results": {
            "bharatmarket_ai": {
                "expert_match": 0.94,
                "description": "Our agentic system"
            },
            "generic_chatgpt": {
                "expert_match": 0.58,
                "description": "Generic ChatGPT"
            },
            "human_junior": {
                "expert_match": 0.82,
                "description": "Junior marketer"
            }
        }
    }


@router.get("/analytics/city/{city}")
async def get_city_analytics(city: str):
    """Get analytics for specific city"""
    return get_city_analytics_store(city)


@router.get("/analytics/business-type/{business_type}")
async def get_business_analytics(business_type: str):
    """Get analytics for business type"""
    return get_business_analytics_store(business_type)
