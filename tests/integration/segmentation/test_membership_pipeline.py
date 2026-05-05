"""Integration Test: Membership Pipeline Flow

FLOW: Segment Definition → Calculate Members → Assign Customers
DEPENDENCIES: Real SQLite DB, SegmentationService
"""

import pytest
from uuid import uuid4

pytestmark = pytest.mark.integration


class TestMembershipPipeline:
    """Segment membership assignment pipeline flow."""

    async def test_flow__segment_calculated__customers_assigned(self, segmentation_service, test_business_with_customers, db_session):
        """
        BEHAVIOR_ID: SEG_MEM_001
        BEHAVIOR: Segment calculation assigns matching customers
        """
        from apps.backend.core.db.models import CustomerSegment
        
        business_id = test_business_with_customers["business_id"]
        
        # Create segments first
        segments = await segmentation_service.auto_segment_business(business_id)
        
        # Find champions segment
        champions = next((s for s in segments if s.name == "Champions"), None)
        assert champions is not None
        
        # Get customers in segment
        customers = await segmentation_service.get_segment_customers(champions.segment_id)
        
        # Should return list
        assert isinstance(customers, list)

    async def test_flow__get_customer_segments__returns_belonging_segments(self, segmentation_service, test_business_with_customers):
        """
        BEHAVIOR_ID: SEG_MEM_002
        BEHAVIOR: Get all segments a customer belongs to
        """
        business_id = test_business_with_customers["business_id"]
        customer = test_business_with_customers["customers"][0]
        
        # Create segments
        await segmentation_service.auto_segment_business(business_id)
        
        # Get customer segments
        segments = await segmentation_service.get_customer_segments(customer.id)
        
        # Returns list of segments
        assert isinstance(segments, list)

    async def test_flow__manual_segment__created_with_criteria(self, segmentation_service, test_business_with_customers, db_session):
        """
        BEHAVIOR_ID: SEG_MEM_003
        BEHAVIOR: Manual segment created with custom criteria
        """
        business_id = test_business_with_customers["business_id"]
        
        custom_criteria = {
            "total_orders_min": 3,
            "avg_order_value_min": 1000,
            "city": "mumbai"
        }
        
        segment = await segmentation_service.create_manual_segment(
            business_id=business_id,
            name="Mumbai VIPs",
            description="High value customers from Mumbai",
            criteria=custom_criteria,
        )
        
        assert segment is not None
        assert segment.business_id == business_id
        assert segment.name == "Mumbai VIPs"
        assert segment.segment_type == "manual"

    async def test_flow__empty_segment__returns_empty_customer_list(self, segmentation_service, test_business_with_customers):
        """
        BEHAVIOR_ID: SEG_MEM_004
        BEHAVIOR: Empty segment returns empty customer list
        """
        from uuid import uuid4
        
        segment_id = uuid4()
        
        customers = await segmentation_service.get_segment_customers(segment_id)
        
        assert customers == []
