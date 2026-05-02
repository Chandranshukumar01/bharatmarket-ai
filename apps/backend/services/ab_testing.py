"""A/B Testing Service for BharatMarket AI.
Handles experiment creation, variant assignment, and performance tracking.
"""

import logging
import uuid
from typing import Any, Dict, List
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from backend.services.db_models import ABTest, ABTestVariant, ABTestEvent

logger = logging.getLogger(__name__)


class ABTestingService:
    """Service to manage A/B tests and experiments."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_test(
        self, business_id: uuid.UUID, name: str, variants: List[Dict[str, Any]]
    ) -> ABTest:
        """Create a new A/B test with multiple variants."""
        test = ABTest(
            business_id=business_id,
            name=name,
            status="active",
            created_at=datetime.utcnow(),
        )
        self.db.add(test)
        await self.db.flush()

        for v_data in variants:
            variant = ABTestVariant(
                test_id=test.id,
                name=v_data.get("name", ""),
                offer_details=v_data.get("offer_details", {}),
                traffic_weight=v_data.get("traffic_weight", 1.0),
            )
            self.db.add(variant)

        await self.db.commit()
        await self.db.refresh(test)
        return test

    async def get_active_tests(self, business_id: uuid.UUID) -> List[ABTest]:
        """Get all active tests for a business."""
        query = select(ABTest).where(
            ABTest.business_id == business_id, ABTest.status == "active"
        )
        result = await self.db.execute(query)
        return list(result.scalars().all())

    async def record_event(
        self,
        test_id: uuid.UUID,
        variant_id: uuid.UUID,
        event_type: str,
        value: float = 0.0,
    ):
        """Record an event (impression, click, conversion) for a variant."""
        event = ABTestEvent(
            test_id=test_id,
            variant_id=variant_id,
            event_type=event_type,
            value=value,
            created_at=datetime.utcnow(),
        )
        self.db.add(event)

        # Update variant counters for immediate feedback
        variant = await self.db.get(ABTestVariant, variant_id)
        if variant:
            if event_type == "impression":
                variant.impressions = (variant.impressions or 0) + 1
            elif event_type == "conversion":
                variant.conversions = (variant.conversions or 0) + 1
                variant.total_conversion_value = (
                    variant.total_conversion_value or 0.0
                ) + value

        await self.db.commit()

    async def get_test_results(self, test_id: uuid.UUID) -> Dict[str, Any]:
        """Calculate and return results for a specific test."""
        test = await self.db.get(ABTest, test_id)
        if not test:
            raise ValueError(f"Test {test_id} not found")

        query = select(ABTestVariant).where(ABTestVariant.test_id == test_id)
        result = await self.db.execute(query)
        variants = result.scalars().all()

        results = []
        for v in variants:
            ctr = (v.conversions or 0) / max(v.impressions or 1, 1)
            results.append(
                {
                    "variant_id": str(v.id),
                    "name": v.name,
                    "impressions": v.impressions,
                    "conversions": v.conversions,
                    "conversion_rate": ctr,
                    "revenue": v.total_conversion_value,
                }
            )

        return {
            "test_id": str(test_id),
            "name": test.name,
            "status": test.status,
            "variants": results,
        }
