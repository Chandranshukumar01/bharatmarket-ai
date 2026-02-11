"""
Revenue Optimization API Routes
Exposes Predictive LTV, Dynamic Pricing, and Send-Time Optimization.
"""

from fastapi import APIRouter, Depends, HTTPException
from uuid import UUID
import logging

from backend.services.optimization.ltv_service import get_ltv_service, LTVService
from backend.services.optimization.pricing_engine import get_pricing_engine, PricingEngine
from backend.services.optimization.send_time_service import get_send_time_service, SendTimeService
from backend.services.optimization.churn_service import get_churn_service, ChurnService
from backend.api.dependencies import get_current_business

router = APIRouter(prefix="/optimize", tags=["Revenue Optimization"])
logger = logging.getLogger(__name__)

@router.get("/ltv/{customer_id}")
async def get_predicted_ltv(
    customer_id: UUID,
    service: LTVService = Depends(get_ltv_service)
):
    """
    Get 90-day predicted spend for a specific customer.
    Uses AI analysis of purchase history.
    """
    result = await service.predict_ltv(customer_id)
    if not result:
        raise HTTPException(status_code=404, detail="Customer data unavailable for prediction")
    return result

@router.get("/pricing/recommend")
async def get_price_recommendation(
    segment_name: str,
    business_id: UUID = Depends(get_current_business),
    engine: PricingEngine = Depends(get_pricing_engine)
):
    """
    Get optimized offer recommendation for a specific customer segment.
    Uses margin-safe rule engine + A/B test results.
    """
    return await engine.get_recommended_offer(segment_name, business_id)

@router.get("/send-time/{customer_id}")
async def get_send_time_recommendation(
    customer_id: UUID,
    service: SendTimeService = Depends(get_send_time_service)
):
    """
    Get personalized optimal send time based on collaborative filtering.
    """
    return await service.get_optimal_time(customer_id)

@router.get("/churn/at-risk")
async def get_at_risk_customers(
    business_id: UUID = Depends(get_current_business),
    service: ChurnService = Depends(get_churn_service)
):
    """
    Identify high-value customers with declining engagement patterns.
    """
    return await service.get_at_risk_high_value_customers(business_id)

@router.post("/churn/trigger-retention/{customer_id}")
async def trigger_retention_flow(
    customer_id: UUID,
    service: ChurnService = Depends(get_churn_service)
):
    """
    Auto-generate a retention campaign for an at-risk customer.
    """
    return await service.generate_retention_campaign(customer_id)
