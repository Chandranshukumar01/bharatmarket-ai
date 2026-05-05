"""Integration Test: Auto-Segmentation Flow

FLOW: Business Data → Auto-Segment → Create Segments → Assign Members
DEPENDENCIES: Real SQLite DB, SegmentationService
"""

from uuid import uuid4

import pytest

pytestmark = pytest.mark.integration


class TestAutoSegmentationFlow:
    """Full auto-segmentation pipeline flow."""

    async def test_flow__business_with_data__creates_nine_segments(
        self, segmentation_service, test_business_with_customers
    ):
        """
        BEHAVIOR_ID: SEG_FLOW_001
        BEHAVIOR: Auto-segment creates all 9 default segments
        """
        business_id = test_business_with_customers["business_id"]

        segments = await segmentation_service.auto_segment_business(business_id)

        assert len(segments) == 9
        segment_names = {s.name for s in segments}
        expected_names = {
            "Champions",
            "Loyal Customers",
            "Potential Loyalists",
            "New Customers",
            "At Risk",
            "Hibernating",
            "Price Sensitive",
            "Big Spenders",
            "Bargain Hunters",
        }
        assert segment_names == expected_names

    async def test_flow__business_with_data__calculates_memberships(
        self, segmentation_service, test_business_with_customers, db_session
    ):
        """
        BEHAVIOR_ID: SEG_FLOW_002
        BEHAVIOR: Auto-segment creates customer-segment memberships
        """
        from sqlalchemy import func, select

        from apps.backend.core.db.models import CustomerSegmentMembership

        business_id = test_business_with_customers["business_id"]

        await segmentation_service.auto_segment_business(business_id)

        # Verify memberships created
        query = select(func.count()).select_from(CustomerSegmentMembership)
        result = await db_session.execute(query)
        membership_count = result.scalar()

        # Should have some memberships (customers match segments)
        assert membership_count > 0

    async def test_flow__empty_business__creates_segments_no_members(
        self, segmentation_service, db_session
    ):
        """
        BEHAVIOR_ID: SEG_FLOW_003
        BEHAVIOR: Empty business creates segments without memberships
        """
        from sqlalchemy import func, select

        from apps.backend.core.db.models import CustomerSegmentMembership

        empty_business_id = uuid4()

        segments = await segmentation_service.auto_segment_business(empty_business_id)

        # Segments created
        assert len(segments) == 9

        # No memberships (no customers)
        query = select(func.count()).select_from(CustomerSegmentMembership)
        result = await db_session.execute(query)
        membership_count = result.scalar()
        assert membership_count == 0

    async def test_flow__rerun_idempotent__no_duplicate_segments(
        self, segmentation_service, test_business_with_customers
    ):
        """
        BEHAVIOR_ID: SEG_FLOW_004
        BEHAVIOR: Re-running auto-segment is idempotent
        """
        business_id = test_business_with_customers["business_id"]

        # First run
        segments_1 = await segmentation_service.auto_segment_business(business_id)
        ids_1 = {s.segment_id for s in segments_1}

        # Second run
        segments_2 = await segmentation_service.auto_segment_business(business_id)
        ids_2 = {s.segment_id for s in segments_2}

        # Same segments returned
        assert ids_1 == ids_2
        assert len(segments_1) == len(segments_2)
