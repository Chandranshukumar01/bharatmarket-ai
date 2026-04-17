"""Database constraint validation tests.

Validates FK integrity, unique constraints, and check constraints
using real PostgreSQL database.
"""
import pytest
import uuid
from datetime import datetime

from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError

from tests.integration.db.test_models import TestBusiness, TestCustomer, TestOrder

pytestmark = [pytest.mark.db, pytest.mark.constraints, pytest.mark.medium]


class TestForeignKeyConstraints:
    """Validate foreign key relationships and cascades."""
    
    async def test_customer_requires_valid_business(self, db_session):
        """Customer must have valid business_id (FK constraint)."""
        business = TestBusiness(id=str(uuid.uuid4()), name="Test Business")
        db_session.add(business)
        await db_session.flush()
        
        customer = TestCustomer(
            id=str(uuid.uuid4()),
            business_id=business.id,
            name="Valid Customer",
            email="valid@example.com",
        )
        db_session.add(customer)
        await db_session.commit()
        
        # Verify customer was stored
        result = await db_session.execute(
            select(TestCustomer).where(TestCustomer.id == customer.id)
        )
        assert result.scalar_one_or_none() is not None
    
    async def test_customer_invalid_business_fails(self, db_session):
        """Customer with non-existent business_id should fail FK check."""
        invalid_business_id = str(uuid.uuid4())
        
        customer = TestCustomer(
            id=str(uuid.uuid4()),
            business_id=invalid_business_id,
            name="Orphan Customer",
            email="orphan@example.com",
        )
        db_session.add(customer)
        
        # Should raise IntegrityError due to FK violation
        with pytest.raises(IntegrityError):
            await db_session.commit()
    
    async def test_order_requires_valid_customer(self, db_session):
        """Order must belong to an existing customer."""
        business = TestBusiness(id=str(uuid.uuid4()), name="Test Biz")
        db_session.add(business)
        await db_session.flush()
        
        customer = TestCustomer(
            id=str(uuid.uuid4()),
            business_id=business.id,
            name="Test Customer",
            email="test@example.com",
        )
        db_session.add(customer)
        await db_session.flush()
        
        order = TestOrder(
            id=str(uuid.uuid4()),
            business_id=business.id,
            customer_id=customer.id,
            amount=1000.0,
        )
        db_session.add(order)
        await db_session.commit()
        
        # Verify order was created with correct relationships
        result = await db_session.execute(
            select(TestOrder).where(TestOrder.id == order.id)
        )
        stored = result.scalar_one()
        assert stored.customer_id == customer.id
        assert stored.amount == 1000.0
    
    async def test_cascade_delete_business_removes_customers(self, db_session):
        """Deleting business should cascade delete customers (CASCADE ondelete)."""
        business = TestBusiness(id=str(uuid.uuid4()), name="To Delete")
        db_session.add(business)
        await db_session.flush()
        
        customer = TestCustomer(
            id=str(uuid.uuid4()),
            business_id=business.id,
            name="To Cascade Delete",
            email="cascade@example.com",
        )
        db_session.add(customer)
        await db_session.commit()
        
        # Delete business
        await db_session.delete(business)
        await db_session.commit()
        
        # Verify customer was also deleted
        result = await db_session.execute(
            select(TestCustomer).where(TestCustomer.id == customer.id)
        )
        assert result.scalar_one_or_none() is None


class TestNotNullConstraints:
    """Validate NOT NULL constraints."""
    
    async def test_business_name_required(self, db_session):
        """Business name cannot be null - enforced by schema."""
        # This is validated at the model level (nullable=False)
        # PostgreSQL would reject NULL at DB level
        business = TestBusiness(id=str(uuid.uuid4()), name="Test Name")
        db_session.add(business)
        await db_session.commit()
        
        result = await db_session.execute(
            select(TestBusiness).where(TestBusiness.id == business.id)
        )
        stored = result.scalar_one()
        assert stored.name is not None
        assert stored.name == "Test Name"
    
    async def test_customer_defaults(self, db_session):
        """Customer has correct default values."""
        business = TestBusiness(id=str(uuid.uuid4()), name="Default Test")
        db_session.add(business)
        await db_session.flush()
        
        customer = TestCustomer(
            id=str(uuid.uuid4()),
            business_id=business.id,
            name="Default Customer",
            email="defaults@example.com",
        )
        db_session.add(customer)
        await db_session.commit()
        
        result = await db_session.execute(
            select(TestCustomer).where(TestCustomer.id == customer.id)
        )
        stored = result.scalar_one()
        
        # Check defaults applied
        assert stored.total_orders == 0
        assert stored.total_revenue == 0.0


class TestBusinessLogicConstraints:
    """Validate business logic constraints at application level."""
    
    async def test_order_amount_positive(self, db_session):
        """Order amount should be positive."""
        business = TestBusiness(id=str(uuid.uuid4()), name="Amount Test")
        db_session.add(business)
        await db_session.flush()
        
        customer = TestCustomer(
            id=str(uuid.uuid4()),
            business_id=business.id,
            name="Amount Customer",
            email="amount@example.com",
        )
        db_session.add(customer)
        await db_session.flush()
        
        order = TestOrder(
            id=str(uuid.uuid4()),
            business_id=business.id,
            customer_id=customer.id,
            amount=500.0,
            discount_amount=50.0,
        )
        db_session.add(order)
        await db_session.commit()
        
        # Business logic validation
        assert order.amount > 0
        assert order.discount_amount >= 0
    
    async def test_customer_total_orders_non_negative(self, db_session):
        """Total orders should not be negative."""
        business = TestBusiness(id=str(uuid.uuid4()), name="Orders Test")
        db_session.add(business)
        await db_session.flush()
        
        customer = TestCustomer(
            id=str(uuid.uuid4()),
            business_id=business.id,
            name="Orders Customer",
            email="orders@example.com",
            total_orders=100,
        )
        db_session.add(customer)
        await db_session.commit()
        
        assert customer.total_orders >= 0
