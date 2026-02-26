"""Campaign Conversion Tracker - Track actual business outcomes.

Reports campaign performance (impressions, clicks, conversions, revenue)
to enable the auto-optimizer and provide analytics.

This is the critical piece that connects campaign generation to outcomes,
enabling the auto-optimizer to make data-driven recommendations.
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

from backend.db.session_v2 import get_async_session
from backend.services.db_models import CampaignOutcome, CampaignRun

logger = logging.getLogger(__name__)


class CampaignConversionTracker:
    """
    Track campaign outcomes and provide performance analytics.
    
    This enables:
    - ROAS calculation (Return on Ad Spend)
    - Auto-optimizer data
    - Campaign effectiveness analytics
    """
    
    async def record_outcome(
        self,
        campaign_run_id: int,
        metrics: Dict[str, Any]
    ) -> Optional[int]:
        """
        Record a campaign outcome/metrics update.
        
        Args:
            campaign_run_id: The campaign run ID
            metrics: Dict with impressions, clicks, conversions, revenue, spend, engagement_score
            
        Returns:
            The outcome record ID or None if failed
        """
        if CampaignOutcome is None:
            logger.warning("CampaignOutcome model not available")
            return None
        
        try:
            async with get_async_session() as session:
                if session is None:
                    return None
                
                # Get campaign info for city
                campaign = await session.get(CampaignRun, campaign_run_id)
                if not campaign:
                    logger.warning(f"Campaign {campaign_run_id} not found")
                    return None
                
                outcome = CampaignOutcome(
                    campaign_run_id=campaign_run_id,
                    timestamp=datetime.utcnow(),
                    impressions=metrics.get("impressions", 0),
                    clicks=metrics.get("clicks", 0),
                    conversions=metrics.get("conversions", 0),
                    revenue=float(metrics.get("revenue", 0)),
                    spend=float(metrics.get("spend", 0)),
                    engagement_score=float(metrics.get("engagement_score", 0)),
                    channel=metrics.get("channel", "unknown"),
                    city=campaign.city
                )
                
                session.add(outcome)
                await session.commit()
                await session.refresh(outcome)
                
                # Calculate and log ROAS
                roas = outcome.revenue / max(outcome.spend, 1)
                logger.info(
                    f"Campaign {campaign_run_id} outcome recorded: "
                    f"ROAS={roas:.2f}, Revenue=₹{outcome.revenue:.0f}, "
                    f"Spend=₹{outcome.spend:.0f}"
                )
                
                return int(outcome.id)
                
        except Exception as e:
            logger.error(f"Failed to record campaign outcome: {e}")
            return None
    
    async def get_campaign_performance(
        self,
        campaign_run_id: int
    ) -> Optional[Dict[str, Any]]:
        """
        Get aggregated performance for a campaign.
        
        Returns:
            Dict with total metrics and calculated ROAS/CTR/Conversion rate
        """
        if CampaignOutcome is None:
            return None
        
        try:
            async with get_async_session() as session:
                if session is None:
                    return None
                
                from sqlalchemy import func, select  # type: ignore
                
                stmt = (
                    select(
                        func.sum(CampaignOutcome.impressions).label("total_impressions"),
                        func.sum(CampaignOutcome.clicks).label("total_clicks"),
                        func.sum(CampaignOutcome.conversions).label("total_conversions"),
                        func.sum(CampaignOutcome.revenue).label("total_revenue"),
                        func.sum(CampaignOutcome.spend).label("total_spend"),
                        func.avg(CampaignOutcome.engagement_score).label("avg_engagement"),
                        func.count().label("record_count")
                    )
                    .where(CampaignOutcome.campaign_run_id == campaign_run_id)
                )
                
                result = await session.execute(stmt)
                row = result.fetchone()
                
                if not row or row.record_count == 0:
                    return None
                
                total_impressions = row.total_impressions or 0
                total_clicks = row.total_clicks or 0
                total_conversions = row.total_conversions or 0
                total_revenue = float(row.total_revenue or 0)
                total_spend = float(row.total_spend or 0)
                
                # Calculate derived metrics
                ctr = total_clicks / max(total_impressions, 1)
                conversion_rate = total_conversions / max(total_clicks, 1)
                roas = total_revenue / max(total_spend, 1)
                cpa = total_spend / max(total_conversions, 1)  # Cost per acquisition
                
                return {
                    "campaign_run_id": campaign_run_id,
                    "total_impressions": int(total_impressions),
                    "total_clicks": int(total_clicks),
                    "total_conversions": int(total_conversions),
                    "total_revenue_inr": round(total_revenue, 2),
                    "total_spend_inr": round(total_spend, 2),
                    "ctr": round(ctr, 4),
                    "conversion_rate": round(conversion_rate, 4),
                    "roas": round(roas, 2),
                    "cpa_inr": round(cpa, 2),
                    "avg_engagement_score": round(float(row.avg_engagement or 0), 2),
                    "data_points": int(row.record_count),
                    "profitable": roas > 1.0
                }
                
        except Exception as e:
            logger.error(f"Failed to get campaign performance: {e}")
            return None
    
    async def get_channel_analytics(
        self,
        campaign_run_id: int
    ) -> List[Dict[str, Any]]:
        """Get performance breakdown by channel (whatsapp, sms, email)."""
        if CampaignOutcome is None:
            return []
        
        try:
            async with get_async_session() as session:
                if session is None:
                    return []
                
                from sqlalchemy import func, select  # type: ignore
                
                stmt = (
                    select(
                        CampaignOutcome.channel,
                        func.sum(CampaignOutcome.impressions).label("impressions"),
                        func.sum(CampaignOutcome.clicks).label("clicks"),
                        func.sum(CampaignOutcome.conversions).label("conversions"),
                        func.sum(CampaignOutcome.revenue).label("revenue"),
                        func.sum(CampaignOutcome.spend).label("spend")
                    )
                    .where(CampaignOutcome.campaign_run_id == campaign_run_id)
                    .group_by(CampaignOutcome.channel)
                )
                
                result = await session.execute(stmt)
                
                channels = []
                for row in result.fetchall():
                    revenue = float(row.revenue or 0)
                    spend = float(row.spend or 0)
                    roas = revenue / max(spend, 1)
                    
                    channels.append({
                        "channel": row.channel,
                        "impressions": int(row.impressions or 0),
                        "clicks": int(row.clicks or 0),
                        "conversions": int(row.conversions or 0),
                        "revenue_inr": round(revenue, 2),
                        "spend_inr": round(spend, 2),
                        "roas": round(roas, 2)
                    })
                
                return sorted(channels, key=lambda x: x["roas"], reverse=True)
                
        except Exception as e:
            logger.error(f"Failed to get channel analytics: {e}")
            return []
    
    async def get_city_comparison(
        self,
        business_type: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Compare campaign performance across cities."""
        if CampaignOutcome is None:
            return []
        
        try:
            async with get_async_session() as session:
                if session is None:
                    return []
                
                from sqlalchemy import func, select  # type: ignore
                
                stmt = (
                    select(
                        CampaignOutcome.city,
                        func.sum(CampaignOutcome.revenue).label("total_revenue"),
                        func.sum(CampaignOutcome.spend).label("total_spend"),
                        func.sum(CampaignOutcome.conversions).label("total_conversions"),
                        func.count().label("campaign_count")
                    )
                    .group_by(CampaignOutcome.city)
                )
                
                result = await session.execute(stmt)
                
                cities = []
                for row in result.fetchall():
                    revenue = float(row.total_revenue or 0)
                    spend = float(row.total_spend or 0)
                    roas = revenue / max(spend, 1)
                    
                    cities.append({
                        "city": row.city,
                        "total_revenue_inr": round(revenue, 2),
                        "total_spend_inr": round(spend, 2),
                        "roas": round(roas, 2),
                        "total_conversions": int(row.total_conversions or 0),
                        "campaign_count": int(row.campaign_count)
                    })
                
                return sorted(cities, key=lambda x: x["roas"], reverse=True)
                
        except Exception as e:
            logger.error(f"Failed to get city comparison: {e}")
            return []


# Global tracker instance
_conversion_tracker: Optional[CampaignConversionTracker] = None


def get_conversion_tracker() -> CampaignConversionTracker:
    """Get or create the global conversion tracker."""
    global _conversion_tracker
    if _conversion_tracker is None:
        _conversion_tracker = CampaignConversionTracker()
    return _conversion_tracker
