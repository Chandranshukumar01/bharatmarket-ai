"""Revenue Optimization API Routes
Exposes Predictive LTV, Dynamic Pricing, and Send-Time Optimization.
"""

import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Path
from pydantic import BaseModel

from backend.api.dependencies import get_current_business
from backend.domain.campaign.optimizer import get_auto_optimizer
from backend.domain.optimization.churn_service import ChurnService, get_churn_service
from backend.domain.optimization.ltv_service import LTVService, get_ltv_service
from backend.domain.optimization.pricing_engine import (
    PricingEngine,
    get_pricing_engine,
)
from backend.domain.optimization.send_time_service import (
    SendTimeService,
    get_send_time_service,
)
from backend.domain.ai.intelligence_engine import get_intelligence_engine

router = APIRouter(prefix="/optimize", tags=["Revenue Optimization"])
logger = logging.getLogger(__name__)


class ConversionRecordRequest(BaseModel):
    campaign_id: int
    actual_roi: float


# ==================== PROMPT OPTIMIZATION ENDPOINTS (Day 2) ====================


@router.post("/prompt-optimization/run")
async def run_prompt_optimization():
    """
    Manually trigger prompt A/B test optimization.

    Analyzes prompt variant performance and switches to winning variant if criteria met.
    """
    optimizer = get_auto_optimizer()

    try:
        result = await optimizer.optimize_campaign_generation()
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/prompt-optimization/status")
async def get_prompt_optimization_status():
    """
    Current prompt optimization status.

    Returns:
        - Current default prompt variant
        - All variant performance stats
        - Latest recommendations
        - Last optimization timestamp
    """
    optimizer = get_auto_optimizer()

    try:
        # Get current default variant
        current_default = await optimizer.get_current_default_variant(
            "campaign_generation"
        )

        # Get all variant stats
        stats = await optimizer.get_all_variant_stats()

        # Get last optimization timestamp from Redis
        last_optimized = None
        try:
            from backend.core.clients import get_redis_client

            redis = get_redis_client()
            last_optimized = await redis.get(
                "prompt_variant_updated:campaign_generation"
            )
        except Exception:
            pass

        return {
            "current_default_variant": current_default,
            "variant_performance": stats,
            "last_optimized": last_optimized,
            "test_id": "campaign_generation",
            "auto_optimize_threshold": optimizer.auto_optimize_threshold,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/prompt-optimization/recommendations/{campaign_id}")
async def get_prompt_recommendations(
    campaign_id: int = Path(..., description="Campaign ID to analyze"),
):
    """
    Specific recommendations for a campaign based on its performance.

    Returns tiered recommendations based on ROAS:
    - ROAS < 1.0: HIGH priority (reduce spend, switch variant)
    - ROAS 1.0-2.0: MEDIUM priority (test variants, optimize)
    - ROAS > 2.0: LOW priority (scale budget, document wins)
    """
    optimizer = get_auto_optimizer()

    try:
        # Fetch campaign performance
        performances = await optimizer._fetch_performance(campaign_id)

        if not performances:
            return {
                "campaign_id": campaign_id,
                "status": "no_data",
                "message": "No performance data found. Run campaign first and report outcomes.",
                "recommendations": [],
            }

        # Calculate average ROAS
        avg_roas = sum(p.roi + 1 for p in performances) / len(performances)

        # Analyze and recommend
        recommendations = []

        if avg_roas < 1.0:
            recommendations.append(
                {
                    "priority": "HIGH",
                    "issue": "Losing money (ROAS < 1.0)",
                    "actions": [
                        "Reduce ad spend by 30%",
                        "Switch to 'competitive_urgency' prompt variant",
                        "Add stronger risk reversal (COD, returns)",
                        "Target more specific audience segment",
                    ],
                    "expected_impact": "Stop losses, improve to break-even",
                }
            )
        elif avg_roas < 2.0:
            recommendations.append(
                {
                    "priority": "MEDIUM",
                    "issue": "Breaking even but not profitable (ROAS 1.0-2.0)",
                    "actions": [
                        "Test 'cultural_deep' prompt variant",
                        "Optimize for higher-margin products",
                        "Improve landing page conversion",
                        "Add scarcity messaging",
                    ],
                    "expected_impact": "Improve ROAS to 2.0+",
                }
            )
        else:
            recommendations.append(
                {
                    "priority": "LOW",
                    "issue": "Profitable (ROAS > 2.0)",
                    "actions": [
                        "Scale budget by 20%",
                        "Expand to similar audience segments",
                        "Document winning elements for replication",
                    ],
                    "expected_impact": "Increase total profit while maintaining ROAS",
                }
            )

        return {
            "campaign_id": campaign_id,
            "avg_roas": round(avg_roas, 2),
            "samples_analyzed": len(performances),
            "recommendations": recommendations,
            "latest_performance": (
                {
                    "ctr": round(performances[-1].ctr, 3),
                    "conversion_rate": round(performances[-1].conversion_rate, 3),
                    "roi": round(performances[-1].roi, 2),
                }
                if performances
                else None
            ),
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==================== EXISTING REVENUE OPTIMIZATION ENDPOINTS ====================


@router.post("/record-conversion")
async def record_conversion(request: ConversionRecordRequest):
    """Record actual campaign performance to feed the auto-optimization loop."""
    engine = get_intelligence_engine()
    await engine.record_actual_performance(request.campaign_id, request.actual_roi)
    return {"status": "success", "message": "Feedback loop updated."}


@router.get("/ltv/{customer_id}")
async def get_predicted_ltv(
    customer_id: UUID, service: LTVService = Depends(get_ltv_service)
):
    """Get 90-day predicted spend for a specific customer.
    Uses AI analysis of purchase history.
    """
    result = await service.predict_ltv(customer_id)
    if not result:
        raise HTTPException(
            status_code=404, detail="Customer data unavailable for prediction"
        )
    return result


@router.get("/pricing/recommend")
async def get_price_recommendation(
    segment_name: str,
    business_id: UUID = Depends(get_current_business),
    engine: PricingEngine = Depends(get_pricing_engine),
):
    """Get optimized offer recommendation for a specific customer segment.
    Uses margin-safe rule engine + A/B test results.
    """
    return await engine.get_recommended_offer(segment_name, business_id)


@router.get("/send-time/{customer_id}")
async def get_send_time_recommendation(
    customer_id: UUID, service: SendTimeService = Depends(get_send_time_service)
):
    """Get personalized optimal send time based on collaborative filtering."""
    return await service.get_optimal_time(customer_id)


@router.get("/churn/at-risk")
async def get_at_risk_customers(
    business_id: UUID = Depends(get_current_business),
    service: ChurnService = Depends(get_churn_service),
):
    """Identify high-value customers with declining engagement patterns."""
    return await service.get_at_risk_high_value_customers(business_id)


@router.post("/churn/trigger-retention/{customer_id}")
async def trigger_retention_flow(
    customer_id: UUID, service: ChurnService = Depends(get_churn_service)
):
    """Auto-generate a retention campaign for an at-risk customer."""
    return await service.generate_retention_campaign(customer_id)
