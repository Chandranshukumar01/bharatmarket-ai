"""Churn Prevention Service
Identifies high-value customers at risk of churn and triggers retention flows.
"""

import logging
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional
from uuid import UUID

from sqlalchemy import or_, select

from backend.models.langgraph_workflow import generate_campaign_with_langgraph
from backend.services.db import get_async_session
from backend.services.db_models import (
    Customer,
    CustomerSegment,
    CustomerSegmentMembership,
)
from backend.services.optimization.pricing_engine import get_pricing_engine

logger = logging.getLogger(__name__)


class ChurnService:
    """Automated churn detection and prevention.
    Focuses on margin-preserving retention for high-LTV customers.
    """

    async def get_at_risk_high_value_customers(
        self, business_id: UUID
    ) -> List[Dict[str, Any]]:
        """Detects 'Champions' or 'Big Spenders' who haven't engaged in 30+ days."""
        async with get_async_session() as session:
            if session is None:
                return []

            # Cutoff for 'at risk'
            cutoff_date = datetime.utcnow() - timedelta(days=30)

            # Query: High value segment members with last_order or last_engagement > 30 days
            stmt = (
                select(Customer)
                .join(CustomerSegmentMembership)
                .join(CustomerSegment)
                .where(Customer.business_id == business_id)
                .where(
                    or_(
                        CustomerSegment.name == "Champions",
                        CustomerSegment.name == "Big Spenders",
                    )
                )
                .where(Customer.last_order_at < cutoff_date)
                # Note: Real implementation would also check CampaignEngagement table
            )

            result = await session.execute(stmt)
            customers = result.scalars().all()

            return [
                {
                    "id": c.id,
                    "name": c.name,
                    "last_active": c.last_order_at,
                    "total_revenue": c.total_revenue,
                    "risk_level": "High"
                    if (datetime.utcnow() - c.last_order_at).days > 60
                    else "Medium",
                }
                for c in customers
            ]

    async def generate_retention_campaign(self, customer_id: UUID) -> Dict[str, Any]:
        """Lazily triggered retention campaign generation.
        Invoked when a high-risk customer is identified during an API call.
        """
        async with get_async_session() as session:
            if session is None:
                return {"status": "error", "message": "DB Unavailable"}

            customer = await session.get(Customer, customer_id)
            if not customer:
                return {"status": "error", "message": "Customer not found"}

            # 1. Get an aggressive retention offer from the pricing engine
            pricing = get_pricing_engine()
            # Simulate high-risk request to pricing engine
            offer = await pricing.get_recommended_offer("at_risk", customer.business_id)

            # 2. Use customer-aware context instead of fixed hardcoded values.
            city = (
                getattr(customer, "city", None)
                or getattr(customer, "location", None)
                or "india"
            )
            business_type = (
                getattr(customer, "business_type", None)
                or "general"
            )
            language = customer.preferred_language or "hindi"

            campaign = await generate_campaign_with_langgraph(
                city=str(city),
                festival="retention_special",
                business_type=str(business_type),
                budget=0,  # Not spend based
                language=language,
            )

            # Customize for churn prevention
            campaign["message"] = (
                f"We miss you, {customer.name}! " + campaign["message"]
            )
            campaign["offer_details"] = offer
            campaign["type"] = "retention_trigger"

            return campaign


_churn_service: Optional[ChurnService] = None


def get_churn_service() -> ChurnService:
    global _churn_service
    if _churn_service is None:
        _churn_service = ChurnService()
    return _churn_service
