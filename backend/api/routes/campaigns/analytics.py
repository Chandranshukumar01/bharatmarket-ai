"""Campaign Analytics API - Performance tracking and reporting.

Enables reporting campaign outcomes (conversions, revenue) and
retrieving performance analytics (ROAS, CTR, channel effectiveness).
"""

from __future__ import annotations

import uuid
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException, Path
from pydantic import BaseModel, Field

from backend.api.dependencies import get_current_business, get_current_user
from backend.services.campaign_conversion_tracker import get_conversion_tracker

router = APIRouter(prefix="/analytics", tags=["Campaign Analytics"])


class CampaignOutcomeReport(BaseModel):
    """Request to report campaign outcome metrics."""

    impressions: int = Field(default=0, ge=0, description="Total impressions")
    clicks: int = Field(default=0, ge=0, description="Total clicks")
    conversions: int = Field(default=0, ge=0, description="Total conversions (sales)")
    revenue: float = Field(default=0.0, ge=0, description="Revenue in INR")
    spend: float = Field(default=0.0, ge=0, description="Ad spend in INR")
    engagement_score: float = Field(
        default=0.0, ge=0, le=1, description="Engagement 0-1"
    )
    channel: str = Field(default="unknown", description="Channel: whatsapp, sms, email")


class CampaignPerformanceResponse(BaseModel):
    """Campaign performance metrics response."""

    campaign_run_id: int
    total_impressions: int
    total_clicks: int
    total_conversions: int
    total_revenue_inr: float
    total_spend_inr: float
    ctr: float
    conversion_rate: float
    roas: float
    cpa_inr: float
    avg_engagement_score: float
    data_points: int
    profitable: bool


class ChannelPerformance(BaseModel):
    """Channel performance breakdown."""

    channel: str
    impressions: int
    clicks: int
    conversions: int
    revenue_inr: float
    spend_inr: float
    roas: float


@router.post("/{campaign_run_id}/outcome", response_model=Dict[str, Any])
async def report_campaign_outcome(
    outcome: CampaignOutcomeReport,
    campaign_run_id: int = Path(..., description="Campaign run ID"),
    user_id: str = Depends(get_current_user),
    business_id: uuid.UUID = Depends(get_current_business),
):
    """
    Report campaign outcome/metrics for a campaign run.
    """
    tracker = get_conversion_tracker()

    outcome_id = await tracker.record_outcome(
        campaign_run_id=campaign_run_id, metrics=outcome.dict()
    )

    if outcome_id is None:
        raise HTTPException(status_code=500, detail="Failed to record campaign outcome")

    # Calculate ROAS for immediate feedback
    roas = outcome.revenue / max(outcome.spend, 1)

    return {
        "status": "success",
        "outcome_id": outcome_id,
        "campaign_run_id": campaign_run_id,
        "calculated_roas": round(roas, 2),
        "profitable": roas > 1.0,
        "message": "Campaign outcome recorded successfully",
    }


@router.get(
    "/{campaign_run_id}/performance", response_model=CampaignPerformanceResponse
)
async def get_campaign_performance(
    campaign_run_id: int = Path(..., description="Campaign run ID"),
    user_id: str = Depends(get_current_user),
    business_id: uuid.UUID = Depends(get_current_business),
):
    """
    Get aggregated performance metrics for a campaign.
    """
    tracker = get_conversion_tracker()

    performance = await tracker.get_campaign_performance(campaign_run_id)

    if performance is None:
        raise HTTPException(
            status_code=404,
            detail=f"No performance data found for campaign {campaign_run_id}",
        )

    return CampaignPerformanceResponse(**performance)


@router.get("/{campaign_run_id}/channels", response_model=List[ChannelPerformance])
async def get_channel_analytics(
    campaign_run_id: int = Path(..., description="Campaign run ID"),
    user_id: str = Depends(get_current_user),
    business_id: uuid.UUID = Depends(get_current_business),
):
    """
    Get performance breakdown by channel (WhatsApp, SMS, Email).
    """
    tracker = get_conversion_tracker()

    channels = await tracker.get_channel_analytics(campaign_run_id)

    if not channels:
        raise HTTPException(
            status_code=404,
            detail=f"No channel data found for campaign {campaign_run_id}",
        )

    return [ChannelPerformance(**ch) for ch in channels]


@router.get("/city-comparison")
async def get_city_performance_comparison(
    user_id: str = Depends(get_current_user),
    business_id: uuid.UUID = Depends(get_current_business),
):
    """
    Compare campaign performance across all cities.
    """
    tracker = get_conversion_tracker()

    cities = await tracker.get_city_comparison()

    if not cities:
        raise HTTPException(
            status_code=404, detail="No city performance data available"
        )

    return {
        "cities": cities,
        "total_cities": len(cities),
        "best_performing": cities[0] if cities else None,
        "worst_performing": cities[-1] if cities else None,
    }


@router.get("/roas-leaderboard")
async def get_roas_leaderboard(
    limit: int = 10,
    user_id: str = Depends(get_current_user),
    business_id: uuid.UUID = Depends(get_current_business),
):
    """
    Get top performing campaigns by ROAS.
    """
    # This would query across all campaigns and order by ROAS
    # For now, return a placeholder structure
    return {
        "leaderboard": [],
        "message": "Leaderboard requires aggregation query implementation",
        "note": "Use /analytics/{id}/performance for individual campaign ROAS",
    }
