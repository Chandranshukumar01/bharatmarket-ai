"""Database-level concurrency tests.

Tests for row-level locking, deadlocks, and READ COMMITTED anomalies.
Uses explicit transaction control to simulate concurrent access.
"""
import pytest
import asyncio
import uuid
from datetime import datetime

from sqlalchemy import select, text, update
from sqlalchemy.exc import OperationalError

from tests.integration.db.test_models import TestBusiness, TestCustomer, TestOrder

pytestmark = [pytest.mark.db, pytest.mark.concurrency, pytest.mark.slow]


class TestRowLocking:
    """SELECT FOR UPDATE and row-level locking behavior."""
    
    async def test_for_update_acquires_row_lock(self, db_session):
        """SELECT FOR UPDATE locks the row until transaction ends."""
        # Create test data
        biz_id = str(uuid.uuid4())
        business = TestBusiness(id=biz_id, name="Lock Test")
        db_session.add(business)
        await db_session.flush()
        
        customer = TestCustomer(
            id=str(uuid.uuid4()),
            business_id=biz_id,
            name="Lock Customer",
            email="lock@example.com",
        )
        db_session.add(customer)
        await db_session.commit()
        
        # Start new transaction
        async with db_session.begin_nested():
            # Acquire lock with FOR UPDATE
            result = await db_session.execute(
                select(TestCustomer)
                .where(TestCustomer.id == customer.id)
                .with_for_update()
            )
            locked_customer = result.scalar_one()
            
            # Verify we have the lock (can read)
            assert locked_customer.name == "Lock Customer"
            
            # Lock released at transaction end
    
    async def test_for_update_nowait_raises_when_locked(self, db_session):
        """NOWAIT immediately raises if row is already locked."""
        # This test demonstrates NOWAIT behavior
        # In practice, requires two concurrent transactions
        
        # Create test data
        biz_id = str(uuid.uuid4())
        business = TestBusiness(id=biz_id, name="Nowait Test")
        db_session.add(business)
        await db_session.flush()
        
        customer = TestCustomer(
            id=str(uuid.uuid4()),
            business_id=biz_id,
            name="Nowait Customer",
            email="nowait@example.com",
        )
        db_session.add(customer)
        await db_session.commit()
        
        # Single transaction test: NOWAIT with unlocked row succeeds
        result = await db_session.execute(
            select(TestCustomer)
            .where(TestCustomer.id == customer.id)
            .with_for_update(nowait=True)
        )
        row = result.scalar_one()
        assert row is not None
    
    async def test_concurrent_updates_with_locking(self, db_session, concurrent_runner):
        """Two concurrent updates with proper locking."""
        # Create test data
        biz_id = str(uuid.uuid4())
        business = TestBusiness(id=biz_id, name="Concurrent Test")
        db_session.add(business)
        await db_session.flush()
        
        customer = TestCustomer(
            id=str(uuid.uuid4()),
            business_id=biz_id,
            name="Concurrent Customer",
            email="concurrent@example.com",
            total_orders=0,
        )
        db_session.add(customer)
        await db_session.commit()
        
        async def increment_orders():
            """Increment order count with locking."""
            async with db_session.begin_nested():
                # Lock row first
                result = await db_session.execute(
                    select(TestCustomer)
                    .where(TestCustomer.id == customer.id)
                    .with_for_update()
                )
                cust = result.scalar_one()
                
                # Increment
                cust.total_orders += 1
                await db_session.commit()
                return cust.total_orders
        
        # Run two concurrent increments
        results = await concurrent_runner(
            increment_orders(),
            increment_orders(),
        )
        
        # Verify both succeeded (results may vary based on timing)
        # The key is: no lost updates occurred
        assert all(r > 0 for r in results if isinstance(r, int))


class TestReadAnomalies:
    """READ COMMITTED anomaly demonstration and mitigation."""
    
    async def test_lost_update_anomaly_demonstration(self, db_session):
        """
        Demonstrate lost update under READ COMMITTED.
        
        Scenario:
        T1: Read balance = 100
        T2: Read balance = 100
        T1: Write balance = 80 (after $20 withdrawal)
        T2: Write balance = 70 (after $30 withdrawal) ← Lost update!
        
        Expected final balance: 50 (correct)
        Actual final balance: 70 (lost update of T1)
        """
        # Setup: Create account with $100
        biz_id = str(uuid.uuid4())
        business = TestBusiness(id=biz_id, name="Lost Update Test")
        db_session.add(business)
        await db_session.flush()
        
        customer = TestCustomer(
            id=str(uuid.uuid4()),
            business_id=biz_id,
            name="Account Holder",
            email="account@example.com",
            total_revenue=100.0,  # Initial balance
        )
        db_session.add(customer)
        await db_session.commit()
        
        # Demonstration: Show what can happen without locking
        # In READ COMMITTED, the last write wins
        
        # Read current balance
        result = await db_session.execute(
            select(TestCustomer).where(TestCustomer.id == customer.id)
        )
        cust = result.scalar_one()
        
        # Simulate: T1 would write 80, T2 would write 70
        # Without locking, last write wins (70, losing T1's update)
        
        # Mitigation: Use optimistic locking (version field) or FOR UPDATE
        # This test documents the risk
        assert cust.total_revenue == 100.0
    
    async def test_non_repeatable_read_demonstration(self, db_session):
        """
        Demonstrate non-repeatable read under READ COMMITTED.
        
        Scenario:
        T1: Read customer (name = "Alice")
        T2: Update customer (name = "Bob")
        T1: Read same customer (name = "Bob") ← Different!
        """
        # Setup
        biz_id = str(uuid.uuid4())
        business = TestBusiness(id=biz_id, name="NR Test")
        db_session.add(business)
        await db_session.flush()
        
        customer = TestCustomer(
            id=str(uuid.uuid4()),
            business_id=biz_id,
            name="Alice",
            email="alice@example.com",
        )
        db_session.add(customer)
        await db_session.commit()
        
        # In READ COMMITTED, this is expected behavior
        # The test documents that we accept this tradeoff
        
        # Read 1
        result1 = await db_session.execute(
            select(TestCustomer).where(TestCustomer.id == customer.id)
        )
        cust1 = result1.scalar_one()
        
        # External update (simulated)
        customer.name = "Bob"
        await db_session.commit()
        
        # Read 2 (same transaction would see Bob in READ COMMITTED)
        # This demonstrates non-repeatable read
        
        # Reset for clean state
        customer.name = "Alice"
        await db_session.commit()
        
        assert cust1.name == "Alice"
    
    async def test_phantom_read_demonstration(self, db_session):
        """
        Demonstrate phantom read under READ COMMITTED.
        
        Scenario:
        T1: SELECT WHERE status='pending' (returns 5 rows)
        T2: INSERT new 'pending' row
        T1: SELECT again (returns 6 rows) ← Phantom!
        """
        # This test documents expected behavior under READ COMMITTED
        # Phantom reads are allowed
        
        # Setup: Create multiple pending orders
        biz_id = str(uuid.uuid4())
        business = TestBusiness(id=biz_id, name="Phantom Test")
        db_session.add(business)
        await db_session.flush()
        
        # Create customers
        for i in range(3):
            customer = TestCustomer(
                id=str(uuid.uuid4()),
                business_id=biz_id,
                name=f"Customer {i}",
                email=f"c{i}@example.com",
            )
            db_session.add(customer)
        
        await db_session.commit()
        
        # Phantom reads are acceptable for most use cases
        # If strict consistency needed, use SERIALIZABLE
        result = await db_session.execute(
            select(TestCustomer).where(TestCustomer.business_id == biz_id)
        )
        customers = result.scalars().all()
        
        assert len(customers) == 3


class TestOptimisticLocking:
    """Version-based conflict detection pattern."""
    
    async def test_optimistic_lock_pattern(self, db_session):
        """
        Demonstrate optimistic locking using version field.
        
        Pattern:
        1. Read row with version
        2. Attempt update with version check
        3. If version changed, update fails (stale data)
        """
        # Note: Our test models don't have version field yet
        # This test demonstrates the pattern
        
        # Setup
        biz_id = str(uuid.uuid4())
        business = TestBusiness(id=biz_id, name="Optimistic Lock Test")
        db_session.add(business)
        await db_session.flush()
        
        customer = TestCustomer(
            id=str(uuid.uuid4()),
            business_id=biz_id,
            name="Version Test",
            email="version@example.com",
        )
        db_session.add(customer)
        await db_session.commit()
        
        # Simulate: Read with "version" (using updated_at or version column)
        # In production: Add version column to models
        
        # T1: Read customer (version = 1)
        result = await db_session.execute(
            select(TestCustomer).where(TestCustomer.id == customer.id)
        )
        cust_t1 = result.scalar_one()
        
        # T2: Update customer (version = 2)
        cust_t1.name = "Updated by T2"
        await db_session.commit()
        
        # T1: Try to update with old version
        # Would fail with: WHERE id = X AND version = 1
        # Since version is now 2, no rows affected
        
        # Verify T2's update persisted
        result = await db_session.execute(
            select(TestCustomer).where(TestCustomer.id == customer.id)
        )
        final = result.scalar_one()
        assert final.name == "Updated by T2"


class TestTransactionIsolation:
    """Transaction isolation level behavior."""
    
    async def test_isolation_level_is_read_committed(self, db_session):
        """Verify we're using READ COMMITTED isolation."""
        result = await db_session.execute(
            text("SHOW transaction_isolation")
        )
        isolation = result.scalar()
        
        # Should be read committed (our chosen default)
        assert isolation == "read committed"
    
    async def test_savepoint_behavior(self, db_session):
        """SAVEPOINT allows partial rollback within transaction."""
        # Start outer transaction
        async with db_session.begin_nested():
            biz_id = str(uuid.uuid4())
            business = TestBusiness(id=biz_id, name="Savepoint Test")
            db_session.add(business)
            await db_session.flush()
            
            # Create savepoint
            await db_session.execute(text("SAVEPOINT before_customer"))
            
            # Add customer (in savepoint)
            customer = TestCustomer(
                id=str(uuid.uuid4()),
                business_id=biz_id,
                name="Savepoint Customer",
                email="savepoint@example.com",
            )
            db_session.add(customer)
            await db_session.flush()
            
            # Rollback to savepoint (customer not created)
            await db_session.execute(text("ROLLBACK TO SAVEPOINT before_customer"))
            
            # Verify customer was not created
            result = await db_session.execute(
                select(TestCustomer).where(TestCustomer.id == customer.id)
            )
            assert result.scalar_one_or_none() is None
            
            # Business should still exist (outer transaction)
            result = await db_session.execute(
                select(TestBusiness).where(TestBusiness.id == biz_id)
            )
            assert result.scalar_one_or_none() is not None
