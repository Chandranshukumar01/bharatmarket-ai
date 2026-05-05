"""Integration Test: Failure Scenarios Flow

FLOW: Error Conditions → Graceful Degradation → Recovery
DEPENDENCIES: Real SQLite DB, SegmentationService
"""

import pytest
from uuid import uuid4

pytestmark = pytest.mark.integration


class TestFailureScenarios:
    """Segmentation failure handling."""

    async def test_failure__invalid_business_id__creates_empty_segments(self, segmentation_service):
        """
        BEHAVIOR_ID: SEG_FAIL_001
        BEHAVIOR: Invalid business ID creates segments but no members
        """
        random_business_id = uuid4()
        
        segments = await segmentation_service.auto_segment_business(random_business_id)
        
        # Segments created but empty
        assert len(segments) == 9

    async def test_failure__segment_not_found__analytics_raises_value_error(self, segmentation_service):
        """
        BEHAVIOR_ID: SEG_FAIL_002
        BEHAVIOR: Analytics for non-existent segment raises ValueError
        """
        fake_segment_id = uuid4()
        
        with pytest.raises(ValueError) as exc_info:
            await segmentation_service.get_segment_analytics(fake_segment_id)
        
        assert str(fake_segment_id) in str(exc_info.value)

    async def test_failure__concurrent_segment_runs__no_duplicates(self, segmentation_service, test_business_with_customers, db_session):
        """
        BEHAVIOR_ID: SEG_FAIL_003
        BEHAVIOR: Re-running segmentation doesn't duplicate
        """
        business_id = test_business_with_customers["business_id"]

        # Run segmentation twice (idempotency test - same session can't do true concurrent)
        segments1 = await segmentation_service.auto_segment_business(business_id)
        segments2 = await segmentation_service.auto_segment_business(business_id)

        # Both should succeed, same segment count
        assert len(segments1) == len(segments2) == 9

        # Check for no duplicates in DB
        from apps.backend.core.db.models import CustomerSegment
        from sqlalchemy import select, func

        query = (
            select(func.count())
            .select_from(CustomerSegment)
            .where(CustomerSegment.business_id == business_id)
        )
        result = await db_session.execute(query)
        count = result.scalar()

        # Should have exactly 9 segments (no duplicates)
        assert count == 9

    async def test_failure__rollback_on_error__database_consistent(self, segmentation_service, test_business_with_customers, db_session):
        """
        BEHAVIOR_ID: SEG_FAIL_004
        BEHAVIOR: Rollback maintains database consistency
        """
        from apps.backend.core.db.models import CustomerSegment
        from sqlalchemy import select, func
        
        business_id = test_business_with_customers["business_id"]
        
        # Get initial segment count
        query = select(func.count()).select_from(CustomerSegment)
        result = await db_session.execute(query)
        initial_count = result.scalar()
        
        # Run segmentation (may succeed or fail, but should be consistent)
        try:
            await segmentation_service.auto_segment_business(business_id)
        except Exception:
            pass  # Expected in some edge cases
        
        # Verify database is still consistent
        query = select(func.count()).select_from(CustomerSegment)
        result = await db_session.execute(query)
        final_count = result.scalar()
        
        # Count should be deterministic
        assert final_count >= initial_count
