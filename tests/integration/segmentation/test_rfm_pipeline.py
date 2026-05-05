"""Integration Test: RFM Pipeline Flow

FLOW: Customer Orders → RFM Calculation → Update Customer Stats
DEPENDENCIES: Real SQLite DB, SegmentationService
"""

import pytest
from uuid import uuid4
from datetime import datetime, UTC

pytestmark = pytest.mark.integration


class TestRFMPipeline:
    """RFM calculation pipeline flow."""

    async def test_flow__customer_with_orders__calculates_rfm(self, segmentation_service, test_business_with_customers, db_session):
        """
        BEHAVIOR_ID: SEG_RFM_001
        BEHAVIOR: RFM calculation updates customer with correct stats
        """
        from apps.backend.core.db.models import Customer
        
        # Champion customer (first in list)
        customer = test_business_with_customers["customers"][0]
        
        await segmentation_service.recalculate_customer_rfm(customer.id)
        
        # Refresh customer from DB
        result = await db_session.get(Customer, customer.id)
        
        # Should have 4 orders, ~1375 avg
        assert result.total_orders == 4
        assert result.total_revenue > 0
        assert result.avg_order_value > 0
        assert result.last_order_at is not None
        assert result.first_order_at is not None

    async def test_flow__customer_no_orders__handles_gracefully(self, segmentation_service, test_business_with_customers, db_session):
        """
        BEHAVIOR_ID: SEG_RFM_002
        BEHAVIOR: Customer with no orders handled gracefully
        """
        from apps.backend.core.db.models import Customer
        
        # Create customer without orders
        business_id = test_business_with_customers["business_id"]
        customer = Customer(
            id=uuid4(),
            business_id=business_id,
            email="noorders@test.com",
            name="No Orders",
            city_tier=1,
        )
        db_session.add(customer)
        await db_session.commit()
        
        # Should not crash
        await segmentation_service.recalculate_customer_rfm(customer.id)
        
        result = await db_session.get(Customer, customer.id)
        assert result is not None

    async def test_flow__batch_rfm__processes_all_customers(self, segmentation_service, test_business_with_customers, db_session):
        """
        BEHAVIOR_ID: SEG_RFM_003
        BEHAVIOR: Batch RFM processes all business customers
        """
        from apps.backend.core.db.models import Customer
        
        business_id = test_business_with_customers["business_id"]
        
        await segmentation_service.recalculate_business_rfm(business_id)
        
        # Verify all customers have RFM data
        from sqlalchemy import select
        query = select(Customer).where(Customer.business_id == business_id)
        result = await db_session.execute(query)
        customers = result.scalars().all()
        
        for customer in customers:
            assert customer.total_orders is not None
            assert customer.total_revenue is not None

    async def test_flow__nonexistent_customer__returns_early(self, segmentation_service):
        """
        BEHAVIOR_ID: SEG_RFM_004
        BEHAVIOR: Non-existent customer returns without error
        """
        fake_customer_id = uuid4()
        
        # Should not raise
        await segmentation_service.recalculate_customer_rfm(fake_customer_id)
        assert True, "Non-existent customer handled gracefully"
