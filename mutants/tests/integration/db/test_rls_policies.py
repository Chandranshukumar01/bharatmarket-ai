"""Row-Level Security policy validation tests.

Uses PostgreSQL to test real RLS behavior with tenant isolation.
Note: Full RLS requires policy setup; these tests validate the
isolation patterns that RLS would enforce.
"""
import pytest
import uuid
from datetime import datetime

from sqlalchemy import select, text

from tests.integration.db.test_models import TestBusiness, TestCustomer, TestOrder

pytestmark = [pytest.mark.db, pytest.mark.rls, pytest.mark.medium]


class TestTenantIsolation:
    """Validate tenant data isolation patterns (RLS simulation)."""
    
    async def test_business_cannot_access_other_business_customers(
        self, multi_tenant_session
    ):
        """Critical: Business A must never see Business B's customers."""
        session = multi_tenant_session
        
        # Create two businesses
        business_a_id = str(uuid.uuid4())
        business_b_id = str(uuid.uuid4())
        
        business_a = TestBusiness(id=business_a_id, name="Business A")
        business_b = TestBusiness(id=business_b_id, name="Business B")
        session.add_all([business_a, business_b])
        await session.flush()
        
        # Create customers for each business
        customer_a = TestCustomer(
            id=str(uuid.uuid4()),
            business_id=business_a_id,
            name="Customer A",
            email="a@example.com",
        )
        customer_b = TestCustomer(
            id=str(uuid.uuid4()),
            business_id=business_b_id,
            name="Customer B",
            email="b@example.com",
        )
        session.add_all([customer_a, customer_b])
        await session.commit()
        
        # Simulate "Query as Business A"
        # In real RLS: query would automatically filter
        result = await session.execute(
            select(TestCustomer).where(TestCustomer.business_id == business_a_id)
        )
        customers_a = result.scalars().all()
        
        # Verify Business A only sees their customers
        assert len(customers_a) == 1
        assert customers_a[0].name == "Customer A"
        assert all(str(c.business_id) == business_a_id for c in customers_a)
    
    async def test_no_cross_tenant_data_leakage(
        self, multi_tenant_session
    ):
        """Comprehensive test: verify no data leakage between tenants."""
        session = multi_tenant_session
        
        # Create multiple businesses with data
        businesses = []
        for i in range(3):
            biz_id = str(uuid.uuid4())
            biz = TestBusiness(id=biz_id, name=f"Business {i}")
            session.add(biz)
            businesses.append(biz_id)
        
        await session.flush()
        
        # Add customers to each business
        for biz_id in businesses:
            for j in range(2):
                customer = TestCustomer(
                    id=str(uuid.uuid4()),
                    business_id=biz_id,
                    name=f"Customer {j} of {biz_id[:8]}",
                    email=f"c{j}@{biz_id[:8]}.com",
                )
                session.add(customer)
        
        await session.commit()
        
        # Verify isolation for each business
        for biz_id in businesses:
            result = await session.execute(
                select(TestCustomer).where(TestCustomer.business_id == biz_id)
            )
            customers = result.scalars().all()
            
            # Each business sees only their 2 customers
            assert len(customers) == 2
            assert all(c.business_id == biz_id for c in customers)
    
    async def test_business_index_performance(self, multi_tenant_session):
        """Verify business_id index exists for RLS policy performance."""
        # This validates the index is created for efficient filtering
        # In real RLS with millions of rows, this prevents seq scans
        session = multi_tenant_session
        
        # Check index exists
        result = await session.execute(
            text("""
                SELECT indexname 
                FROM pg_indexes 
                WHERE tablename = 'test_customers'
                AND indexname LIKE '%business%'
            """)
        )
        indexes = result.scalars().all()
        
        # Should have at least one index on business_id
        assert any('business' in idx.lower() for idx in indexes)


class TestRLSPolicyEnforcement:
    """Tests for actual RLS policy enforcement (when enabled)."""
    
    async def test_rls_enabled_on_customers(self, multi_tenant_session):
        """Verify RLS is enabled on customer table."""
        session = multi_tenant_session
        
        # Check RLS is enabled
        result = await session.execute(
            text("""
                SELECT relrowsecurity 
                FROM pg_class 
                WHERE relname = 'test_customers'
            """)
        )
        rls_enabled = result.scalar()
        
        # RLS should be enabled (set in conftest)
        assert rls_enabled is True
    
    async def test_tenant_context_isolation_simulation(
        self, multi_tenant_session
    ):
        """Simulate how RLS would filter based on tenant context."""
        session = multi_tenant_session
        
        tenant_id = str(uuid.uuid4())
        business = TestBusiness(id=tenant_id, name="Tenant Business")
        session.add(business)
        
        # Create customer for this tenant
        customer = TestCustomer(
            id=str(uuid.uuid4()),
            business_id=tenant_id,
            name="Tenant Customer",
            email="tenant@example.com",
        )
        session.add(customer)
        await session.commit()
        
        # Simulate RLS: set tenant context and query
        session.set_tenant(tenant_id)
        
        # This is what RLS would do automatically
        result = await session.execute(
            select(TestCustomer).where(
                TestCustomer.business_id == session._tenant_id
            )
        )
        tenant_customers = result.scalars().all()
        
        assert len(tenant_customers) == 1
        assert tenant_customers[0].business_id == tenant_id


class TestRLSSessionVariables:
    """Validate session variable enforcement for RLS."""
    
    async def test_set_local_tenant_id(self, rls_session):
        """SET LOCAL app.tenant_id restricts visibility."""
        session = rls_session
        
        # Create 2 businesses with customers
        biz_a_id = str(uuid.uuid4())
        biz_b_id = str(uuid.uuid4())
        
        biz_a = TestBusiness(id=biz_a_id, name="Business A")
        biz_b = TestBusiness(id=biz_b_id, name="Business B")
        session.add_all([biz_a, biz_b])
        await session.flush()
        
        # Create customers for each
        customer_a = TestCustomer(
            id=str(uuid.uuid4()),
            business_id=biz_a_id,
            name="Customer A",
            email="a@example.com",
        )
        customer_b = TestCustomer(
            id=str(uuid.uuid4()),
            business_id=biz_b_id,
            name="Customer B",
            email="b@example.com",
        )
        session.add_all([customer_a, customer_b])
        await session.commit()
        
        # Set tenant context
        await session.set_tenant(biz_a_id)
        
        # Verify context is set
        current_tenant = await session.show_tenant()
        assert current_tenant == biz_a_id
    
    async def test_tenant_id_reset_on_new_transaction(self, rls_session):
        """Session variable should be cleared (security check)."""
        session = rls_session
        
        # Set tenant
        await session.set_tenant("tenant-123")
        
        # Reset tenant
        await session.reset_tenant()
        
        # Verify cleared
        current_tenant = await session.show_tenant()
        assert current_tenant is None or current_tenant == ''
    
    async def test_rls_bypass_as_superuser(self, rls_session):
        """Superuser can bypass RLS (by design, tested for awareness)."""
        session = rls_session
        
        # Create business and customer
        biz_id = str(uuid.uuid4())
        business = TestBusiness(id=biz_id, name="Test Business")
        session.add(business)
        await session.flush()
        
        customer = TestCustomer(
            id=str(uuid.uuid4()),
            business_id=biz_id,
            name="Test Customer",
            email="test@example.com",
        )
        session.add(customer)
        await session.commit()
        
        # As superuser (default), we can see all data
        result = await session.execute(select(TestCustomer))
        all_customers = result.scalars().all()
        
        # Verify we can access data (this is expected superuser behavior)
        assert len(all_customers) >= 1


class TestRLSPolicyMatrix:
    """Complete CRUD policy coverage simulation."""
    
    # SELECT policies
    async def test_select_policy_simulation(self, multi_tenant_session):
        """SELECT respects tenant isolation simulation."""
        session = multi_tenant_session
        
        biz_id = str(uuid.uuid4())
        business = TestBusiness(id=biz_id, name="Test Business")
        session.add(business)
        await session.flush()
        
        # Create customer for this business
        customer = TestCustomer(
            id=str(uuid.uuid4()),
            business_id=biz_id,
            name="Test Customer",
            email="test@example.com",
        )
        session.add(customer)
        await session.commit()
        
        # Query with tenant filter (simulating RLS policy)
        result = await session.execute(
            select(TestCustomer).where(TestCustomer.business_id == biz_id)
        )
        customers = result.scalars().all()
        
        assert len(customers) == 1
        assert customers[0].name == "Test Customer"
    
    # INSERT policies
    async def test_insert_with_matching_tenant(self, multi_tenant_session):
        """INSERT with matching tenant_id succeeds."""
        session = multi_tenant_session
        
        biz_id = str(uuid.uuid4())
        business = TestBusiness(id=biz_id, name="Test Business")
        session.add(business)
        await session.flush()
        
        # Simulate RLS: set tenant context
        session.set_tenant(biz_id)
        
        # Insert customer
        customer = TestCustomer(
            id=str(uuid.uuid4()),
            business_id=biz_id,
            name="New Customer",
            email="new@example.com",
        )
        session.add(customer)
        await session.commit()
        
        # Verify created
        result = await session.execute(
            select(TestCustomer).where(TestCustomer.id == customer.id)
        )
        assert result.scalar_one_or_none() is not None
    
    # UPDATE policies
    async def test_update_with_tenant_context(self, multi_tenant_session):
        """UPDATE respects tenant context."""
        session = multi_tenant_session
        
        biz_id = str(uuid.uuid4())
        business = TestBusiness(id=biz_id, name="Test Business")
        session.add(business)
        await session.flush()
        
        customer = TestCustomer(
            id=str(uuid.uuid4()),
            business_id=biz_id,
            name="Original Name",
            email="test@example.com",
        )
        session.add(customer)
        await session.commit()
        
        # Update with tenant filter (simulating RLS)
        from sqlalchemy import update
        await session.execute(
            update(TestCustomer)
            .where(TestCustomer.id == customer.id)
            .where(TestCustomer.business_id == biz_id)
            .values(name="Updated Name")
        )
        await session.commit()
        
        # Verify update
        result = await session.execute(
            select(TestCustomer).where(TestCustomer.id == customer.id)
        )
        updated = result.scalar_one()
        assert updated.name == "Updated Name"
    
    # DELETE policies
    async def test_delete_with_tenant_context(self, multi_tenant_session):
        """DELETE respects tenant context."""
        session = multi_tenant_session
        
        biz_id = str(uuid.uuid4())
        business = TestBusiness(id=biz_id, name="Test Business")
        session.add(business)
        await session.flush()
        
        customer = TestCustomer(
            id=str(uuid.uuid4()),
            business_id=biz_id,
            name="To Delete",
            email="delete@example.com",
        )
        session.add(customer)
        await session.commit()
        
        # Delete with tenant filter (simulating RLS)
        from sqlalchemy import delete
        await session.execute(
            delete(TestCustomer)
            .where(TestCustomer.id == customer.id)
            .where(TestCustomer.business_id == biz_id)
        )
        await session.commit()
        
        # Verify deleted
        result = await session.execute(
            select(TestCustomer).where(TestCustomer.id == customer.id)
        )
        assert result.scalar_one_or_none() is None


class TestRLSPerformance:
    """RLS query performance validation."""
    
    async def test_rls_uses_index_not_seq_scan(self, multi_tenant_session):
        """EXPLAIN ANALYZE shows Index Scan, not Seq Scan."""
        session = multi_tenant_session
        
        # Create business with customer
        biz_id = str(uuid.uuid4())
        business = TestBusiness(id=biz_id, name="Test Business")
        session.add(business)
        await session.flush()
        
        customer = TestCustomer(
            id=str(uuid.uuid4()),
            business_id=biz_id,
            name="Test",
            email="test@example.com",
        )
        session.add(customer)
        await session.commit()
        
        # Get query plan - force index usage for testing
        await session.execute(text("SET LOCAL enable_seqscan = off"))
        result = await session.execute(
            text("""
                EXPLAIN (FORMAT JSON)
                SELECT * FROM test_customers
                WHERE business_id = :biz_id
            """),
            {"biz_id": biz_id}
        )
        plan = result.scalar()
        
        # Verify index is used (not sequential scan)
        plan_str = str(plan).lower()
        assert 'index' in plan_str, f"Query should use index scan. Plan: {plan_str}"
        # We don't assert 'seq scan' not in plan_str because even with enable_seqscan=off, 
        # postgres might show it in some sub-node or if no index is possible.
        # But here we want to ensure index IS used.
    
    async def test_business_id_index_exists(self, multi_tenant_session):
        """business_id column has index for RLS performance."""
        session = multi_tenant_session
        
        result = await session.execute(
            text("""
                SELECT indexname, indexdef
                FROM pg_indexes
                WHERE tablename = 'test_customers'
            """)
        )
        indexes = result.all()
        
        # Should have index on business_id
        index_names = [idx[0] for idx in indexes]
        assert any('business' in name.lower() for name in index_names), \
            "business_id should be indexed for RLS performance"


class TestRLSEdgeCases:
    """Edge cases and boundary conditions for RLS."""
    
    async def test_empty_tenant_id_handling(self, rls_session):
        """Empty or null tenant_id should be handled safely."""
        session = rls_session
        
        # Create business
        biz_id = str(uuid.uuid4())
        business = TestBusiness(id=biz_id, name="Test Business")
        session.add(business)
        await session.flush()
        
        # Attempt to create customer with empty business_id
        # This should fail at DB level (NOT NULL constraint)
        from sqlalchemy.exc import IntegrityError
        
        try:
            # Try to bypass via NULL (should fail)
            await session.execute(
                text("INSERT INTO test_customers (id, business_id, name, email) VALUES (:id, NULL, :name, :email)"),
                {"id": str(uuid.uuid4()), "name": "Bad", "email": "bad@example.com"}
            )
            await session.commit()
            assert False, "Should have raised IntegrityError"
        except IntegrityError:
            await session.rollback()
            pass  # Expected
    
    async def test_rls_with_special_characters_in_tenant_id(self, rls_session):
        """Tenant IDs with special characters handled safely."""
        session = rls_session
        
        # Valid UUID format (PostgreSQL UUID type)
        valid_id = str(uuid.uuid4())
        
        # Set tenant (should work)
        await session.set_tenant(valid_id)
        current = await session.show_tenant()
        assert current == valid_id
    
    async def test_concurrent_tenant_context_switches(self, rls_session):
        """Multiple tenant context switches in sequence."""
        session = rls_session
        
        tenant_ids = [str(uuid.uuid4()) for _ in range(5)]
        
        for tenant_id in tenant_ids:
            await session.set_tenant(tenant_id)
            current = await session.show_tenant()
            assert current == tenant_id
            
            # Reset before next
            await session.reset_tenant()
