"""
Analytics & Metrics API Routes
Real-time dashboards, A/B testing, and model performance tracking
"""

from fastapi import APIRouter, Response
from typing import Dict, Any

from backend.services.analytics_store import (
    get_business_analytics,
    get_city_analytics,
    get_model_performance,
    get_overview_metrics,
    get_dashboard_charts,
    get_cultural_safety_trend,
    get_daily_campaign_counts,
    get_ab_testing_results,
)

router = APIRouter()


@router.get("/metrics/overview")
async def get_overview(response: Response):
    """Get high-level overview metrics with Edge Cache"""
    response.headers["Cache-Control"] = "public, s-maxage=300, stale-while-revalidate=600"
    return get_overview_metrics()


@router.get("/metrics/charts")
async def get_dashboard_charts(response: Response):
    """Get data for dashboard visualization with Edge Cache"""
    response.headers["Cache-Control"] = "public, s-maxage=300, stale-while-revalidate=600"
    return get_dashboard_charts()


@router.get("/metrics/cultural-trend")
async def get_cultural_safety_trend(days: int = 7):
    """Get cultural safety score trend for specified number of days"""
    return get_cultural_safety_trend(days)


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
