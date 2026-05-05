"""Integration Test: Large Dataset Handling Flow

FLOW: Many Customers/Orders → Segmentation → Performance Check
DEPENDENCIES: Real SQLite DB, SegmentationService
"""

import pytest
from uuid import uuid4
from datetime import datetime, timedelta
from decimal import Decimal

pytestmark = pytest.mark.integration


class TestLargeDatasetHandling:
    """Segmentation with large datasets."""

    async def test_flow__fifty_customers__segments_in_reasonable_time(self, segmentation_service, db_session):
        """
        BEHAVIOR_ID: SEG_LARGE_001
        BEHAVIOR: 50 customers segmented within time budget
        """
        from apps.backend.core.db.models import Customer, Order
        
        business_id = uuid4()
        base_time = datetime.now()
        
        # Create 50 customers with 2 orders each
        for i in range(50):
            customer = Customer(
                id=uuid4(),
                business_id=business_id,
                email=f"customer{i}@test.com",
                name=f"Customer {i}",
                city_tier=(i % 3) + 1,
            )
            db_session.add(customer)
            await db_session.flush()
            
            # Add 2 orders per customer
            for j in range(2):
                order = Order(
                    id=uuid4(),
                    customer_id=customer.id,
                    amount=float(500 + (j * 100)),
                    created_at=base_time - timedelta(days=j * 10),
                )
                db_session.add(order)
        
        await db_session.commit()
        
        import time
        start = time.time()
        segments = await segmentation_service.auto_segment_business(business_id)
        elapsed = time.time() - start
        
        # Should complete in reasonable time (< 10s for integration)
        assert len(segments) == 9
        assert elapsed < 10.0

    async def test_flow__many_orders_single_customer__rfm_calculated(self, segmentation_service, db_session):
        """
        BEHAVIOR_ID: SEG_LARGE_002
        BEHAVIOR: Customer with 100 orders - RFM calculated correctly
        """
        from apps.backend.core.db.models import Customer, Order
        
        business_id = uuid4()
        customer = Customer(
            id=uuid4(),
            business_id=business_id,
            email="manyorders@test.com",
            name="Many Orders Customer",
            city_tier=1,
        )
        db_session.add(customer)
        await db_session.flush()
        
        # Add 100 orders
        base_time = datetime.now()
        for i in range(100):
            order = Order(
                id=uuid4(),
                customer_id=customer.id,
                amount=float(100 + (i % 10) * 10),
                created_at=base_time - timedelta(days=i * 3),
            )
            db_session.add(order)
        
        await db_session.commit()
        
        # RFM calculation should handle many orders
        await segmentation_service.recalculate_customer_rfm(customer.id)
        
        # Refresh and verify
        from apps.backend.core.db.models import Customer as CustomerModel
        result = await db_session.get(CustomerModel, customer.id)
        assert result.total_orders == 100
        assert result.total_revenue > 0
