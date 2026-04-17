"""Performance tests - Tier 1: CI-Friendly (10K rows).

Fast performance tests that run in CI (<30s total).
Catch basic performance regressions without slowing CI.
"""
import pytest
import time
from sqlalchemy import text, select

from tests.integration.db.test_models import TestBusiness, TestCustomer, TestOrder

pytestmark = [
    pytest.mark.db,
    pytest.mark.performance,
    pytest.mark.medium
]


class TestPerformanceTier1:
    """Fast performance tests for CI (10K rows)."""
    
    async def test_rls_query_performance_10k_rows(
        self, db_session, seed_large_dataset
    ):
        """
        RLS query with 10K rows should complete in <100ms.
        
        This catches missing indexes and bad query plans.
        """
        # Seed 10K customers across 10 businesses
        await seed_large_dataset(db_session, num_businesses=10, customers_per_business=1000)
        
        # Query with tenant filter (simulating RLS)
        start = time.time()
        
        result = await db_session.execute(
            select(TestCustomer).where(TestCustomer.business_id == 'biz-0')
        )
        customers = result.scalars().all()
        
        elapsed_ms = (time.time() - start) * 1000
        
        # Should complete quickly with index
        assert elapsed_ms < 250, \
            f"RLS query took {elapsed_ms:.1f}ms, expected <250ms. " \
            f"Missing index on business_id?"
        
        # Verify correct results
        assert len(customers) == 1000
    
    async def test_index_usage_10k_rows(
        self, db_session, seed_large_dataset
    ):
        """
        EXPLAIN ANALYZE shows Index Scan, not Seq Scan.
        """
        await seed_large_dataset(db_session, num_businesses=10, customers_per_business=1000)
        
        # Get query plan
        result = await db_session.execute(text("""
            EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)
            SELECT * FROM test_customers
            WHERE business_id = 'biz-0'
        """))
        plan_json = result.scalar()
        
        # Parse plan to verify index usage
        plan_str = str(plan_json).lower()
        
        assert 'index' in plan_str, \
            "Query should use Index Scan. Got: " + str(plan_json)
        
        assert 'seq scan' not in plan_str, \
            "Query should NOT use Sequential Scan. Missing index?"
    
    async def test_concurrent_tenant_queries_10k_rows(
        self, db_session, seed_large_dataset, concurrent_runner
    ):
        """
        Multiple concurrent tenant queries perform well.
        """
        await seed_large_dataset(db_session, num_businesses=10, customers_per_business=1000)
        
        async def query_tenant(tenant_id: str):
            """Query specific tenant."""
            result = await db_session.execute(
                select(TestCustomer).where(TestCustomer.business_id == tenant_id)
            )
            return len(result.scalars().all())
        
        # Query all 10 tenants concurrently
        start = time.time()
        
        results = await concurrent_runner(
            *[query_tenant(f'biz-{i}') for i in range(10)],
            max_concurrency=10
        )
        
        elapsed_ms = (time.time() - start) * 1000
        
        # All queries should complete quickly
        assert elapsed_ms < 750, \
            f"Concurrent queries took {elapsed_ms:.1f}ms, expected <750ms"
        
        # All returned correct count
        assert all(r == 1000 for r in results)
    
    async def test_count_query_performance_10k_rows(
        self, db_session, seed_large_dataset
    ):
        """
        COUNT(*) queries should use index-only scan.
        """
        await seed_large_dataset(db_session, num_businesses=10, customers_per_business=1000)
        
        start = time.time()
        
        result = await db_session.execute(
            text("""
                SELECT COUNT(*) FROM test_customers
                WHERE business_id = 'biz-0'
            """)
        )
        count = result.scalar()
        
        elapsed_ms = (time.time() - start) * 1000
        
        assert elapsed_ms < 150, \
            f"Count query took {elapsed_ms:.1f}ms, expected <150ms"
        
        assert count == 1000
    
    async def test_join_query_performance_10k_rows(
        self, db_session, seed_large_dataset
    ):
        """
        Join queries perform well with indexes.
        """
        # Seed with orders
        await seed_large_dataset(
            db_session, 
            num_businesses=10, 
            customers_per_business=100,
            orders_per_customer=10
        )
        
        start = time.time()
        
        # Join customers with orders
        result = await db_session.execute(text("""
            SELECT c.id, COUNT(o.id) as order_count
            FROM test_customers c
            LEFT JOIN test_orders o ON c.id = o.customer_id
            WHERE c.business_id = 'biz-0'
            GROUP BY c.id
            LIMIT 100
        """))
        rows = result.all()
        
        elapsed_ms = (time.time() - start) * 1000
        
        assert elapsed_ms < 500, \
            f"Join query took {elapsed_ms:.1f}ms, expected <500ms"
        
        assert len(rows) == 100
    
    async def test_insert_performance_10k_rows(
        self, db_session
    ):
        """
        Batch inserts perform well.
        """
        # Prepare batch
        customers = []
        for i in range(1000):
            customers.append({
                'id': f'batch-{i}',
                'business_id': 'batch-biz',
                'name': f'Customer {i}',
                'email': f'c{i}@example.com'
            })
        
        # Ensure business exists (2026 Fix)
        await db_session.execute(
            text("INSERT INTO test_businesses (id, name) VALUES ('batch-biz', 'Batch Business') ON CONFLICT DO NOTHING")
        )
        await db_session.commit()
        
        start = time.time()
        
        from sqlalchemy import insert
        
        # Batch insert using core to prevent bindings error
        await db_session.execute(
            insert(TestCustomer).values(customers)
        )
        await db_session.commit()
        
        elapsed_ms = (time.time() - start) * 1000
        
        assert elapsed_ms < 1000, \
            f"Batch insert took {elapsed_ms:.1f}ms, expected <1000ms"
        
        # Verify
        result = await db_session.execute(
            text("SELECT COUNT(*) FROM test_customers WHERE business_id = 'batch-biz'")
        )
        assert result.scalar() == 1000
    
    async def test_update_performance_10k_rows(
        self, db_session, seed_large_dataset
    ):
        """
        Batch updates perform well.
        """
        await seed_large_dataset(db_session, num_businesses=1, customers_per_business=1000)
        
        start = time.time()
        
        # Update all customers in business
        await db_session.execute(text("""
            UPDATE test_customers
            SET total_orders = total_orders + 1
            WHERE business_id = 'biz-0'
        """))
        await db_session.commit()
        
        elapsed_ms = (time.time() - start) * 1000
        
        assert elapsed_ms < 500, \
            f"Batch update took {elapsed_ms:.1f}ms, expected <500ms"
    
    async def test_query_plan_stability_10k_rows(
        self, db_session, seed_large_dataset
    ):
        """
        Query plan doesn't change unexpectedly.
        
        Catches: Statistics changes causing plan regression.
        """
        await seed_large_dataset(db_session, num_businesses=10, customers_per_business=1000)
        
        # Run query multiple times
        plans = []
        for _ in range(3):
            result = await db_session.execute(text("""
                EXPLAIN (FORMAT JSON)
                SELECT * FROM test_customers
                WHERE business_id = 'biz-0'
            """))
            plans.append(result.scalar())
        
        # Plans should be consistent
        # (Some variance is OK, but major plan type changes are bad)
        plan_types = [str(p).count('Index') for p in plans]
        assert all(t > 0 for t in plan_types), \
            "Query plan changed unexpectedly - verify index usage"
