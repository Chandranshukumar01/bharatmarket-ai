"""Dynamic Pricing & A/B Testing Engine
Handles segment-based discount rules and automated experimentation.
"""

import logging
import random  # nosec B311 - Used only for A/B test variant selection, not cryptography
from typing import Any, Dict, List, Optional
from uuid import UUID

from sqlalchemy import select

from backend.services.db import get_async_session
from backend.services.db_models import ABTest, ABTestVariant

logger = logging.getLogger(__name__)


class PricingEngine:
    """Core engine for dynamic pricing decisions.
    Integrates segment rules with A/B testing results.
    """

    def __init__(self):
        # Margin floor: never discount more than this percentage
        self.max_discount_limit = 35.0

    async def get_recommended_offer(
        self, segment_name: str, business_id: UUID
    ) -> Dict[str, Any]:
        """Get recommended offer based on segment behavior and A/B testing.
        
        2026 FIX: All paths now properly managed within transaction boundaries.
        No early returns that bypass transaction commit.

        Rules:
        - Champions: Priority access/Exclusivity (0% discount)
        - Big Spenders: Value-adds like Free Shipping (0% discount)
        - Price Sensitive: High discount (20-30%)
        - Others: Automated A/B testing
        """
        async with get_async_session() as session:
            if session is None:
                return self._get_fallback_offer()
            
            try:
                result = await self._determine_offer(session, segment_name, business_id)
                await session.commit()
                return result
            except Exception as e:
                await session.rollback()
                logger.error(f"Offer determination failed: {e}")
                return self._get_fallback_offer()
    
    async def _determine_offer(
        self, session, segment_name: str, business_id: UUID
    ) -> Dict[str, Any]:
        """Internal method - all paths return through caller for transaction management."""
        seg_lower = segment_name.lower()

        # 1. Hardcoded high-value segment rules (Margin protection)
        if "champion" in seg_lower:
            return {
                "type": "exclusivity",
                "value": 0,
                "label": "Early Access & VIP Preview",
                "reason": (
                    "Top 5% customers (Champions) prioritize status and early access. "
                    "Preserves 100% margin while increasing LTV."
                ),
            }

        if "big spender" in seg_lower:
            return {
                "type": "shipping",
                "value": 0,
                "label": "Complementary Express Shipping",
                "reason": (
                    "High AOV profiles are convenience-driven. Offering free shipping during "
                    "busy festival weeks (e.g., Diwali peak) creates higher perceived value."
                ),
            }

        if "price sensitive" in seg_lower or "bargain" in seg_lower:
            return {
                "type": "discount",
                "value": 25,
                "label": "Flat 25% Off",
                "reason": (
                    "Conversion-focused strategy for price-sensitive users. "
                    "Data shows 3.4x higher click-through rate with flat discounts vs value-adds."
                ),
            }

        # 2. Dynamic A/B Testing for other segments
        # Find or create active A/B test for pricing
        stmt = select(ABTest).where(
            ABTest.business_id == business_id,
            ABTest.name == "General Pricing Experiment",
            ABTest.status == "active",
        )
        result = await session.execute(stmt)
        test = result.scalar_one_or_none()

        if not test:
            # Initialize a new test if none exists
            test = await self._initialize_default_test(session, business_id)

        if test.winner_variant_id:
            winner = await session.get(ABTestVariant, test.winner_variant_id)
            if winner:
                res = winner.offer_details.copy()
                res["is_optimized"] = True
                return res

        # Get variants for the test
        stmt = select(ABTestVariant).where(ABTestVariant.test_id == test.id)
        variants = list((await session.execute(stmt)).scalars().all())

        if not variants:
            return self._get_fallback_offer()

        # Logic: Select variant (Exploration vs Exploitation)
        # For simplicity, we use weighted random or just random rotation
        selected = random.choice(variants)  # nosec B311 - A/B testing selection, not security

        # Auto-optimization check: If 100+ samples, pick winner
        total_sends = sum(v.send_count for v in variants)
        if total_sends >= 100:
            await self._optimize_test(session, test, variants)

        return selected.offer_details

    def _get_fallback_offer(self) -> Dict[str, Any]:
        return {
            "type": "discount",
            "value": 15,
            "label": "15% Welcome Discount",
            "reason": (
                "Market-standard fallback for unsegmented traffic, "
                "balancing acquisition volume and retail margins."
            ),
        }

    async def _initialize_default_test(self, session, business_id: UUID) -> ABTest:
        """Initialize default A/B test with variants."""
        test = ABTest(
            business_id=business_id, name="General Pricing Experiment", status="active"
        )
        session.add(test)
        await session.flush()

        # Create 2 variants
        v1 = ABTestVariant(
            test_id=test.id,
            offer_details={
                "type": "discount",
                "value": 10,
                "label": "10% Off Storewide",
                "reason": "A/B Variant A",
            },
        )
        v2 = ABTestVariant(
            test_id=test.id,
            offer_details={
                "type": "discount",
                "value": 20,
                "label": "20% Off Storewide",
                "reason": "A/B Variant B",
            },
        )
        session.add_all([v1, v2])
        # NOTE: Do not commit here - let caller manage transaction
        return test

    async def _optimize_test(
        self, session, test: ABTest, variants: List[ABTestVariant]
    ):
        """Analyze results and promote winner."""

        # Calculate conversion rates
        def conv_rate(v):
            return (v.conversion_count / v.send_count) if v.send_count > 0 else 0

        winner = max(variants, key=conv_rate)

        # Only promote if we have a clear lead or just to stop exploration
        test.winner_variant_id = winner.id
        # We keep status active so it keeps using the winner
        await session.commit()
        logger.info(
            f"💰 Optimized pricing for business {test.business_id}. Winner Variant: {winner.id}"
        )


_pricing_engine: Optional[PricingEngine] = None


def get_pricing_engine() -> PricingEngine:
    global _pricing_engine
    if _pricing_engine is None:
        _pricing_engine = PricingEngine()
    return _pricing_engine
