"""A/B Testing Framework with consistent hashing and statistical tracking.

Features:
- Consistent hashing for sticky variant assignment
- Statistical significance tracking (chi-square test)
- Auto-winner selection based on confidence threshold
"""

import hashlib
import logging
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from scipy import stats
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.services.db_models import ABTest, ABTestVariant, ABTestEvent

logger = logging.getLogger(__name__)


def _ensure_uuid(value: str | uuid.UUID) -> uuid.UUID:
    """Ensure value is a UUID object."""
    if isinstance(value, uuid.UUID):
        return value
    return uuid.UUID(value)


class ConsistentHash:
    """Consistent hashing for sticky variant assignment."""

    @staticmethod
    def get_bucket(key: str, num_buckets: int) -> int:
        """Get consistent bucket for key."""
        hash_val = hashlib.md5(key.encode(), usedforsecurity=False).hexdigest()
        return int(hash_val, 16) % num_buckets


class CampaignABTest:
    """Complete A/B testing framework for campaigns."""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.consistent_hash = ConsistentHash()

    async def assign_variant(
        self, business_id: str, test_id: str, user_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Assign variant using consistent hashing for stickiness.
        
        2026 FIX: Race-condition-free assignment using database UNIQUE constraint.
        
        Industry Pattern:
        1. Try INSERT first (exploits DB-level uniqueness)
        2. If IntegrityError, another request won - return their assignment
        3. Single round-trip, no race condition

        Args:
            business_id: Business identifier
            test_id: A/B test identifier
            user_id: Optional user identifier for consistency

        Returns:
            Variant assignment with metadata
        """
        from sqlalchemy.exc import IntegrityError
        
        # Convert test_id to UUID if needed
        test_uuid = _ensure_uuid(test_id)
        
        # Get test and variants
        result = await self.session.execute(
            select(ABTest).where(ABTest.id == test_uuid, ABTest.status == "active")
        )
        test = result.scalar_one_or_none()

        if not test:
            logger.warning(f"No active test found for {test_id}")
            return {"variant_id": None, "test_id": test_id, "reason": "no_active_test"}

        # Check if winner already selected
        if test.winner_variant_id:
            winner = await self.session.get(ABTestVariant, test.winner_variant_id)
            if winner:
                return {
                    "variant_id": str(winner.id),
                    "test_id": test_id,
                    "is_winner": True,
                    "variant_name": winner.name,
                }

        # Get all variants
        variants_result = await self.session.execute(
            select(ABTestVariant).where(ABTestVariant.test_id == test_uuid)
        )
        variants = list(variants_result.scalars().all())

        if not variants:
            logger.warning(f"No variants found for test {test_id}")
            return {"variant_id": None, "test_id": test_id, "reason": "no_variants"}

        # Use consistent hashing for new assignment
        hash_key = f"{business_id}:{user_id or 'anon'}:{test_id}"
        bucket = self.consistent_hash.get_bucket(hash_key, len(variants))
        selected_variant = variants[bucket]

        # 2026 FIX: Race-condition-free assignment using INSERT + constraint
        if user_id:
            try:
                # ATTEMPT 1: Try to create new assignment (atomic)
                event = ABTestEvent(
                    id=uuid.uuid4(),
                    test_id=test_uuid,
                    variant_id=selected_variant.id,
                    user_id=user_id,
                    event_type="assignment",
                )
                self.session.add(event)
                await self.session.flush()  # Trigger constraint check
                
                # Success - new assignment created
                selected_variant.impressions += 1
                await self.session.commit()
                
                logger.debug(f"New assignment created: user={user_id}, variant={selected_variant.id}")
                
                return {
                    "variant_id": str(selected_variant.id),
                    "test_id": test_id,
                    "variant_name": selected_variant.name,
                    "bucket": bucket,
                    "is_sticky": False,
                    "assignment_type": "new",
                }
                
            except IntegrityError:
                # Another request won the race - return their assignment
                await self.session.rollback()
                
                # ATTEMPT 2: Fetch the winning assignment
                existing_stmt = (
                    select(ABTestEvent)
                    .where(ABTestEvent.test_id == test_uuid, ABTestEvent.user_id == user_id)
                    .order_by(ABTestEvent.created_at.desc())
                )
                existing_result = await self.session.execute(existing_stmt)
                existing = existing_result.scalar_one_or_none()
                
                if existing:
                    winner_variant = await self.session.get(ABTestVariant, existing.variant_id)
                    logger.debug(f"Returning existing assignment: user={user_id}, variant={existing.variant_id}")
                    
                    return {
                        "variant_id": str(existing.variant_id),
                        "test_id": test_id,
                        "variant_name": winner_variant.name if winner_variant else None,
                        "bucket": None,
                        "is_sticky": True,
                        "assignment_type": "existing",
                    }
        
        # No user_id provided - create assignment without stickiness check
        event = ABTestEvent(
            id=uuid.uuid4(),
            test_id=test_uuid,
            variant_id=selected_variant.id,
            user_id=user_id,
            event_type="assignment",
        )
        self.session.add(event)
        selected_variant.impressions += 1
        await self.session.commit()

        return {
            "variant_id": str(selected_variant.id),
            "test_id": test_id,
            "variant_name": selected_variant.name,
            "bucket": bucket,
            "is_sticky": False,
            "assignment_type": "new",
        }

    async def record_conversion(
        self,
        test_id: str,
        variant_id: str,
        user_id: Optional[str] = None,
        conversion_value: float = 1.0,
    ) -> bool:
        """Record a conversion event for a variant.

        Args:
            test_id: A/B test identifier
            variant_id: Variant identifier
            user_id: Optional user identifier
            conversion_value: Value of the conversion

        Returns:
            True if recorded successfully
        """
        try:
            # Convert to UUID objects
            test_uuid = _ensure_uuid(test_id)
            variant_uuid = _ensure_uuid(variant_id)
            
            # Log conversion event
            event = ABTestEvent(
                id=uuid.uuid4(),
                test_id=test_uuid,
                variant_id=variant_uuid,
                user_id=user_id,
                event_type="conversion",
                value=conversion_value,
            )
            self.session.add(event)

            # Update variant conversions
            variant = await self.session.get(ABTestVariant, variant_uuid)
            if variant:
                variant.conversions += 1
                variant.total_conversion_value += conversion_value

            await self.session.commit()

            # Check for statistical significance after each conversion
            await self.check_statistical_significance(test_id)

            return True
        except Exception as e:
            logger.error(f"Failed to record conversion: {e}")
            await self.session.rollback()
            return False

    async def get_test_statistics(self, test_id: str) -> Dict[str, Any]:
        """Get statistical summary of A/B test.

        Returns:
            Dictionary with statistics for each variant
        """
        test_uuid = _ensure_uuid(test_id)
        
        result = await self.session.execute(
            select(
                ABTestVariant.id,
                ABTestVariant.name,
                ABTestVariant.impressions,
                ABTestVariant.conversions,
                ABTestVariant.total_conversion_value,
            ).where(ABTestVariant.test_id == test_uuid)
        )

        variants = []
        for row in result.all():
            impressions = row.impressions or 0
            conversions = row.conversions or 0

            conversion_rate = conversions / max(1, impressions)

            variants.append(
                {
                    "variant_id": row.id,
                    "name": row.name,
                    "impressions": impressions,
                    "conversions": conversions,
                    "conversion_rate": round(conversion_rate * 100, 2),
                    "total_value": row.total_conversion_value,
                }
            )

        # Calculate chi-square test if we have enough data
        chi_square_result = await self._calculate_chi_square(test_id)

        return {
            "test_id": test_id,
            "variants": variants,
            "chi_square": chi_square_result,
            "total_impressions": sum(v["impressions"] for v in variants),
            "total_conversions": sum(v["conversions"] for v in variants),
        }

    async def _calculate_chi_square(self, test_id: str) -> Optional[Dict[str, Any]]:
        """Calculate chi-square test for statistical significance."""
        test_uuid = _ensure_uuid(test_id)
        
        result = await self.session.execute(
            select(
                ABTestVariant.id,
                ABTestVariant.impressions,
                ABTestVariant.conversions,
            ).where(ABTestVariant.test_id == test_uuid)
        )

        rows = result.all()
        if len(rows) < 2:
            return None

        # Build contingency table
        # [conversions, non-conversions] for each variant
        table = []
        for row in rows:
            conversions = row.conversions or 0
            impressions = row.impressions or 0
            non_conversions = impressions - conversions
            table.append([conversions, non_conversions])

        if len(table) < 2:
            return None

        try:
            chi2, p_value, dof, expected = stats.chi2_contingency(table)

            return {
                "chi2": round(chi2, 4),
                "p_value": round(p_value, 4),
                "degrees_of_freedom": dof,
                "is_significant": p_value < 0.05,
                "confidence_level": 0.05,
            }
        except Exception as e:
            logger.warning(f"Chi-square calculation failed: {e}")
            return None

    async def check_statistical_significance(self, test_id: str) -> Optional[str]:
        """Check if test has reached statistical significance.

        Returns:
            Winner variant ID if significance reached, None otherwise
        """
        stats = await self.get_test_statistics(test_id)

        if not stats["chi_square"]:
            return None

        chi_square = stats["chi_square"]

        # Need significant p-value and minimum sample size
        min_sample_size = 100  # Minimum conversions per variant

        has_enough_data = all(
            v["conversions"] >= min_sample_size for v in stats["variants"]
        )

        if chi_square["is_significant"] and has_enough_data:
            # Select winner (highest conversion rate)
            winner = max(stats["variants"], key=lambda v: v["conversion_rate"])

            # Auto-select winner
            await self.select_winner(test_id, winner["variant_id"])

            logger.info(
                f"Auto-selected winner for test {test_id}: "
                f"{winner['name']} (rate: {winner['conversion_rate']}%)"
            )

            return winner["variant_id"]

        return None

    async def select_winner(self, test_id: str, variant_id: str) -> bool:
        """Manually or automatically select a winner variant.

        Args:
            test_id: A/B test identifier
            variant_id: Winning variant identifier

        Returns:
            True if winner selected successfully
        """
        try:
            test_uuid = _ensure_uuid(test_id)
            variant_uuid = _ensure_uuid(variant_id)
            
            test = await self.session.get(ABTest, test_uuid)
            if not test:
                return False

            test.winner_variant_id = variant_uuid
            test.status = "completed"
            test.completed_at = datetime.utcnow()

            await self.session.commit()

            return True
        except Exception as e:
            logger.error(f"Failed to select winner: {e}")
            await self.session.rollback()
            return False

    async def create_test(
        self, name: str, business_id: str, variants: List[Dict[str, Any]]
    ) -> str:
        """Create a new A/B test.

        Args:
            name: Test name
            business_id: Business identifier
            variants: List of variant configs (name, description, offer_details)

        Returns:
            Test ID
        """
        business_uuid = _ensure_uuid(business_id)
        
        test = ABTest(
            id=uuid.uuid4(),
            name=name,
            business_id=business_uuid,
            status="active",
        )
        self.session.add(test)
        await self.session.flush()

        for variant_config in variants:
            variant = ABTestVariant(
                id=uuid.uuid4(),
                test_id=test.id,
                name=variant_config["name"],
                description=variant_config.get("description", ""),
                offer_details=variant_config.get("offer_details", {}),
                traffic_percentage=variant_config.get(
                    "traffic_percentage", 100 / len(variants)
                ),
            )
            self.session.add(variant)

        await self.session.commit()

        return str(test.id)
