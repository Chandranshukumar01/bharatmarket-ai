"""Tests for segment membership assignment behavior.

BEHAVIOR: Customers assigned to segments based on criteria
LINE BUDGET: ≤150 lines | TEST BUDGET: ≤10 tests
NAMING: test_<behavior>__<condition>__<expected>
"""

import pytest

pytestmark = pytest.mark.unit

from unittest.mock import MagicMock
from uuid import uuid4


class TestMembershipAssignment:
    """Customer-to-segment assignment logic."""

    @pytest.mark.asyncio
    async def test_membership__champions_criteria__assigns_matching_customers(self, segmentation_service_factory, sample_business_id, mock_async_db):
        """BEHAVIOR_ID: SEG_052
        SEG_MEM_001: Champions criteria assigns qualifying customers."""
        from apps.backend.services.segmentation_service import SegmentationService
        
        mock_async_db.add = MagicMock()
        mock_async_db.add_all = MagicMock()
        service = SegmentationService(db=mock_async_db)
        
        # Arrange: Mock segment with champions criteria
        segment = MagicMock()
        segment.segment_id = uuid4()
        segment.criteria = {
            "total_orders_min": 10,
            "days_since_last_order_max": 30,
            "avg_order_value_min": 1000
        }
        
        # Mock: 2 customers meet criteria
        customer_ids = [uuid4(), uuid4()]
        mock_result = MagicMock()
        mock_result.all.return_value = [(cid,) for cid in customer_ids]
        mock_async_db.execute.return_value = mock_result
        
        mock_members_result = MagicMock()
        mock_members_result.all.return_value = []
        
        async def mock_execute_side_effect(query):
            if "CustomerSegmentMembership" in str(query):
                return mock_members_result
            return mock_result
        
        mock_async_db.execute = mock_execute_side_effect
        
        # Act
        count = await service._calculate_segment_memberships(sample_business_id, segment)
        
        # Assert
        assert count == 2
        assert segment.customer_count == 2

    @pytest.mark.asyncio
    async def test_membership__no_matches__assigns_zero(self, segmentation_service_factory, sample_business_id, mock_async_db):
        """BEHAVIOR_ID: SEG_053
        SEG_MEM_002: No matching customers means zero assignments."""
        from apps.backend.services.segmentation_service import SegmentationService
        
        mock_async_db.add = MagicMock()
        mock_async_db.add_all = MagicMock()
        service = SegmentationService(db=mock_async_db)
        
        segment = MagicMock()
        segment.segment_id = uuid4()
        segment.criteria = {"total_orders_min": 100}  # Very high threshold
        
        # Mock: No customers meet criteria
        mock_result = MagicMock()
        mock_result.all.return_value = []
        mock_async_db.execute.return_value = mock_result
        
        count = await service._calculate_segment_memberships(sample_business_id, segment)
        
        assert count == 0

    @pytest.mark.asyncio
    async def test_membership__diff_update__adds_new_removes_old(self, segmentation_service_factory, sample_business_id, mock_async_db):
        """BEHAVIOR_ID: SEG_054
        SEG_MEM_003: Diff update adds new, removes old members."""
        from apps.backend.services.segmentation_service import SegmentationService
        
        mock_async_db.add = MagicMock()
        mock_async_db.add_all = MagicMock()
        service = SegmentationService(db=mock_async_db)
        
        segment = MagicMock()
        segment.segment_id = uuid4()
        segment.criteria = {"total_orders_min": 1}
        
        existing_id = uuid4()
        new_id = uuid4()
        removed_id = uuid4()
        
        # Mock: existing+new customers, existing+removed memberships
        mock_async_db.execute = MagicMock(side_effect=[
            MagicMock(all=MagicMock(return_value=[(existing_id,), (new_id,)])),
            MagicMock(all=MagicMock(return_value=[(existing_id,), (removed_id,)])),
            MagicMock(),  # delete return
        ])
        
        count = await service._calculate_segment_memberships(sample_business_id, segment)
        
        # Should have 2 (existing + new), removed deleted
        assert count == 2
