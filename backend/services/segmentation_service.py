"""Customer Segmentation Service for BharatMarket AI.
Auto-segments customers based on RFM analysis (Recency, Frequency, Monetary)
and demographic data.
"""

import logging
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional
from uuid import UUID

from sqlalchemy import and_, delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.services.db import get_async_session
from backend.services.db_models import (
    Customer,
    CustomerSegment,
    CustomerSegmentMembership,
)

logger = logging.getLogger(__name__)


class SegmentationService:
    """Service for customer segmentation operations.
    Implements RFM (Recency, Frequency, Monetary) analysis
    and demographic segmentation for Indian market context.
    """

    # Default segment definitions based on RFM + demographics
    DEFAULT_SEGMENTS = {
        "champions": {
            "name": "Champions",
            "description": "High value, frequent buyers. Your best customers.",
            "criteria": {
                "total_orders_min": 10,
                "days_since_last_order_max": 30,
                "avg_order_value_min": 1000,
            },
            "priority": 1,
        },
        "loyal_customers": {
            "name": "Loyal Customers",
            "description": "Regular buyers who purchase consistently.",
            "criteria": {
                "total_orders_min": 5,
                "days_since_last_order_max": 60,
                "avg_order_value_min": 500,
            },
            "priority": 2,
        },
        "potential_loyalists": {
            "name": "Potential Loyalists",
            "description": "Recent buyers with potential to become loyal.",
            "criteria": {
                "total_orders_min": 2,
                "total_orders_max": 4,
                "days_since_last_order_max": 45,
            },
            "priority": 3,
        },
        "new_customers": {
            "name": "New Customers",
            "description": "First-time buyers who need nurturing.",
            "criteria": {"total_orders_exact": 1, "days_since_first_order_max": 30},
            "priority": 4,
        },
        "at_risk": {
            "name": "At Risk",
            "description": "Used to purchase frequently but haven't recently.",
            "criteria": {
                "total_orders_min": 3,
                "days_since_last_order_min": 60,
                "days_since_last_order_max": 90,
            },
            "priority": 5,
        },
        "hibernating": {
            "name": "Hibernating",
            "description": "Long time no purchase. Reactivation needed.",
            "criteria": {"days_since_last_order_min": 90, "total_orders_min": 1},
            "priority": 6,
        },
        "price_sensitive": {
            "name": "Price Sensitive",
            "description": "Buy primarily on discount. Low AOV.",
            "criteria": {
                "avg_order_value_max": 500,
                "discount_usage_rate_min": 0.6,
                "total_orders_min": 2,
            },
            "priority": 7,
        },
        "big_spenders": {
            "name": "Big Spenders",
            "description": "High AOV customers. Quality over price.",
            "criteria": {"avg_order_value_min": 2000, "total_orders_min": 2},
            "priority": 8,
        },
        "bargain_hunters": {
            "name": "Bargain Hunters",
            "description": "Only purchase during sales/festivals.",
            "criteria": {"discount_usage_rate_min": 0.8, "total_orders_min": 3},
            "priority": 9,
        },
    }

    def __init__(self, db: AsyncSession):
        self.db = db

    async def auto_segment_business(
        self, business_id: UUID, force_recalculation: bool = False
    ) -> List[CustomerSegment]:
        """Automatically create and populate default segments for a business."""
        logger.info(f"Starting auto-segmentation for business {business_id}")

        # Check if segments exist and are recent
        if not force_recalculation:
            existing = await self._get_recent_segments(business_id)
            if existing:
                logger.info(f"Found recent segments for {business_id}, skipping")
                return existing

        # Create default segments if they don't exist
        segments = []
        for segment_key, segment_def in self.DEFAULT_SEGMENTS.items():
            segment = await self._get_or_create_segment(
                business_id=business_id,
                segment_key=segment_key,
                segment_def=segment_def,
            )
            segments.append(segment)

        # Calculate memberships for each segment
        for segment in segments:
            await self._calculate_segment_memberships(business_id, segment)

        logger.info( f"Auto-segmentation complete for {business_id}: {len(segments)} segments" )
        return segments

    async def recalculate_customer_rfm(self, customer_id: UUID):
        """Recalculate RFM statistics for a single customer based on their orders."""
        from backend.services.db_models import Order
        
        logger.debug(f"Recalculating RFM for customer {customer_id}")
        
        # Aggregate order data
        stats_query = (
            select(
                func.count(Order.id).label("total_orders"),
                func.sum(Order.amount).label("total_revenue"),
                func.avg(Order.amount).label("avg_order_value"),
                func.max(Order.created_at).label("last_order_at"),
                func.min(Order.created_at).label("first_order_at"),
                func.sum(Order.discount_amount).label("total_discount")
            )
            .where(Order.customer_id == customer_id)
        )
        result = await self.db.execute(stats_query)
        stats = result.one()
        
        if not stats.total_orders:
            return
            
        # Update customer record
        customer = await self.db.get(Customer, customer_id)
        if customer:
            customer.total_orders = stats.total_orders
            customer.total_revenue = float(stats.total_revenue or 0)
            customer.avg_order_value = float(stats.avg_order_value or 0)
            customer.last_order_at = stats.last_order_at
            customer.first_order_at = stats.first_order_at
            
            # Calculate discount rates
            if customer.total_revenue > 0:
                customer.discount_usage_rate = float((stats.total_discount or 0) / customer.total_revenue)
                
            await self.db.commit()
            logger.info(f"RFM updated for customer {customer_id}: {customer.total_orders} orders")

    async def recalculate_business_rfm(self, business_id: UUID):
        """Batch recalculate RFM for all customers of a business."""
        from backend.services.db_models import Customer
        
        query = select(Customer.id).where(Customer.business_id == business_id)
        result = await self.db.execute(query)
        customer_ids = [row[0] for row in result.all()]
        
        for cid in customer_ids:
            # We use a separate transaction per customer to avoid large lock hold times
            # In a production system, this could be a Celery/background task
            await self.recalculate_customer_rfm(cid)

    async def get_segment_customers(
        self, segment_id: UUID, limit: int = 100, offset: int = 0
    ) -> List[Customer]:
        """Get all customers in a specific segment."""
        query = (
            select(Customer)
            .join(CustomerSegmentMembership)
            .where(CustomerSegmentMembership.segment_id == segment_id)
            .where(CustomerSegmentMembership.match_score > 0.7)
            .limit(limit)
            .offset(offset)
        )
        result = await self.db.execute(query)
        return list(result.scalars().all())

    async def get_customer_segments(self, customer_id: UUID) -> List[CustomerSegment]:
        """Get all segments a customer belongs to."""
        query = (
            select(CustomerSegment)
            .join(CustomerSegmentMembership)
            .where(CustomerSegmentMembership.customer_id == customer_id)
            .where(CustomerSegment.is_active)
            .order_by(CustomerSegmentMembership.match_score.desc())
        )
        result = await self.db.execute(query)
        return list(result.scalars().all())

    async def create_manual_segment(
        self, business_id: UUID, name: str, description: str, criteria: Dict[str, Any]
    ) -> CustomerSegment:
        """Create a custom manual segment with user-defined criteria."""
        segment = CustomerSegment(
            business_id=business_id,
            name=name,
            description=description,
            segment_type="manual",
            criteria=criteria,
        )
        self.db.add(segment)
        await self.db.commit()
        await self.db.refresh(segment)

        # Calculate initial memberships
        await self._calculate_segment_memberships(business_id, segment)

        return segment

    async def get_segment_analytics(self, segment_id: UUID) -> Dict[str, Any]:
        """Get performance analytics for a segment."""
        segment = await self.db.get(CustomerSegment, segment_id)
        if not segment:
            raise ValueError(f"Segment {segment_id} not found")

        # Get customer statistics
        stats_query = (
            select(
                func.count(Customer.id).label("total_customers"),
                func.avg(Customer.total_revenue).label("avg_revenue"),
                func.sum(Customer.total_revenue).label("total_revenue"),
                func.avg(Customer.avg_order_value).label("avg_aov"),
            )
            .join(CustomerSegmentMembership)
            .where(CustomerSegmentMembership.segment_id == segment_id)
        )
        result = await self.db.execute(stats_query)
        stats = result.one()

        return {
            "segment_id": str(segment_id),
            "segment_name": segment.name,
            "customer_count": stats.total_customers or 0,
            "total_revenue": float(stats.total_revenue or 0),
            "avg_customer_value": float(stats.avg_revenue or 0),
            "avg_order_value": float(stats.avg_aov or 0),
            "campaign_performance": {
                "total_campaigns": segment.total_campaigns_sent,
                "avg_open_rate": float(segment.avg_open_rate or 0),
                "avg_click_rate": float(segment.avg_click_rate or 0),
                "avg_conversion_rate": float(segment.avg_conversion_rate or 0),
            },
        }

    # Private helper methods

    async def _get_recent_segments(
        self, business_id: UUID, max_age_hours: int = 24
    ) -> Optional[List[CustomerSegment]]:
        """Check if segments were calculated recently."""
        cutoff = datetime.utcnow() - timedelta(hours=max_age_hours)
        query = (
            select(CustomerSegment)
            .where(CustomerSegment.business_id == business_id)
            .where(CustomerSegment.last_calculated_at > cutoff)
            .where(CustomerSegment.is_active)
        )
        result = await self.db.execute(query)
        segments = result.scalars().all()
        return list(segments) if segments else None

    async def _get_or_create_segment(
        self, business_id: UUID, segment_key: str, segment_def: Dict[str, Any]
    ) -> CustomerSegment:
        """Get existing segment or create new one."""
        # Check if segment exists
        query = (
            select(CustomerSegment)
            .where(CustomerSegment.business_id == business_id)
            .where(CustomerSegment.name == segment_def["name"])
        )
        result = await self.db.execute(query)
        existing = result.scalar_one_or_none()

        if existing:
            # Update criteria if changed
            existing.criteria = segment_def["criteria"]
            existing.description = segment_def["description"]
            await self.db.commit()
            return existing

        # Create new segment
        segment = CustomerSegment(
            business_id=business_id,
            name=segment_def["name"],
            description=segment_def["description"],
            segment_type="auto",
            criteria=segment_def["criteria"],
        )
        self.db.add(segment)
        await self.db.commit()
        await self.db.refresh(segment)
        return segment

    async def _calculate_segment_memberships(
        self, business_id: UUID, segment: CustomerSegment
    ) -> int:
        """Calculate which customers belong to a segment."""
        criteria = segment.criteria
        now = datetime.utcnow()

        # Build dynamic query based on criteria
        conditions = [Customer.business_id == business_id]

        # Order count conditions
        if "total_orders_min" in criteria:
            conditions.append(Customer.total_orders >= criteria["total_orders_min"])
        if "total_orders_max" in criteria:
            conditions.append(Customer.total_orders <= criteria["total_orders_max"])
        if "total_orders_exact" in criteria:
            conditions.append(Customer.total_orders == criteria["total_orders_exact"])

        # Recency conditions
        if "days_since_last_order_max" in criteria:
            cutoff = now - timedelta(days=criteria["days_since_last_order_max"])
            conditions.append(Customer.last_order_at >= cutoff)
        if "days_since_last_order_min" in criteria:
            cutoff = now - timedelta(days=criteria["days_since_last_order_min"])
            conditions.append(Customer.last_order_at <= cutoff)

        # Monetary conditions
        if "avg_order_value_min" in criteria:
            conditions.append(
                Customer.avg_order_value >= criteria["avg_order_value_min"]
            )
        if "avg_order_value_max" in criteria:
            conditions.append(
                Customer.avg_order_value <= criteria["avg_order_value_max"]
            )

        # Discount behavior
        if "discount_usage_rate_min" in criteria:
            conditions.append(
                Customer.discount_usage_rate >= criteria["discount_usage_rate_min"]
            )

        # Geographic (City Tier)
        if "city_tier" in criteria and criteria["city_tier"]:
            conditions.append(Customer.city_tier.in_(criteria["city_tier"]))

        # Linguistic (Languages)
        if "languages" in criteria and criteria["languages"]:
            conditions.append(Customer.preferred_language.in_(criteria["languages"]))

        # Execute query
        query = select(Customer.id).where(and_(*conditions))
        result = await self.db.execute(query)
        new_customer_ids = {row[0] for row in result.all()}

        # Get current memberships
        current_query = select(CustomerSegmentMembership.customer_id).where(
            CustomerSegmentMembership.segment_id == segment.segment_id
        )
        current_result = await self.db.execute(current_query)
        current_customer_ids = {row[0] for row in current_result.all()}

        # Diff and Update
        to_add = new_customer_ids - current_customer_ids
        to_remove = current_customer_ids - new_customer_ids

        if to_remove:
            await self.db.execute(
                delete(CustomerSegmentMembership)
                .where(CustomerSegmentMembership.segment_id == segment.segment_id)
                .where(CustomerSegmentMembership.customer_id.in_(list(to_remove)))
            )

        if to_add:
            memberships = [
                CustomerSegmentMembership(
                    customer_id=cid,
                    segment_id=segment.segment_id,
                    match_score=1.0,
                    match_reasons=list(criteria.keys()),
                )
                for cid in to_add
            ]
            self.db.add_all(memberships)

        # Update segment stats
        segment.customer_count = len(new_customer_ids)
        segment.last_calculated_at = now
        await self.db.commit()

        return len(new_customer_ids)


async def get_segmentation_service() -> SegmentationService:
    """FastAPI dependency for segmentation service."""
    async with get_async_session() as db:
        if db is None:
            raise Exception("Database session unavailable")
        yield SegmentationService(db)
