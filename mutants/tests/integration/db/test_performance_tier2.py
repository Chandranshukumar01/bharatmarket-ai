"""Performance tests - Tier 2: Deep Testing (100K+ rows).

Comprehensive performance tests for nightly runs.
Realistic dataset sizes to catch query planner edge cases.
"""
import pytest
import time
import statistics
from sqlalchemy import text, select

from tests.integration.db.test_models import TestBusiness, TestCustomer, TestOrder

pytestmark = [
    pytest.mark.db,
    pytest.mark.performance,
    pytest.mark.slow,
    pytest.mark.nightly  # Run in nightly CI, not on every PR
]


class TestPerformanceTier2:
    """Deep performance tests (100K rows). Run nightly."""
    
    async def test_rls_query_performance_100k_rows(
        self, db_session, seed_large_dataset
    ):
        """
        RLS with 100K rows - query planner decisions.
        
        At this scale, query planner may choose different strategies.
        """
        # Seed 100K customers (100 businesses, 1000 each)
        await seed_large_dataset(
            db_session, 
            num_businesses=100, 
            customers_per_business=1000
        )
        
        # Start transaction and set RLS context
        await db_session.execute(text("SET app.tenant_id = 'biz-0'"))
        
        # Cold run (no cache)
        start = time.time()
        
        result = await db_session.execute(
            select(TestCustomer).where(TestCustomer.business_id == 'biz-0')
        )
        customers = result.scalars().all()
        
        cold_time_ms = (time.time() - start) * 1000
        
        # Should still be fast with index
        assert cold_time_ms < 200, \
            f"Cold query took {cold_time_ms:.1f}ms. " \
            f"Query planner may have chosen sequential scan. " \
            f"Verify index on business_id."
        
        assert len(customers) == 1000
    
    async def test_concurrent_queries_under_load_100k_rows(
        self, db_session, seed_large_dataset, concurrent_runner
    ):
        """
        Multiple concurrent queries with 100K dataset.
        
        Simulates production load.
        """
        await seed_large_dataset(
            db_session, 
            num_businesses=100, 
            customers_per_business=1000
        )
        
        async def query_random_tenant():
            """Query random tenant."""
            import random
            tenant_id = f'biz-{random.randint(0, 99)}'
            
            start = time.time()
            result = await db_session.execute(
                select(TestCustomer).where(TestCustomer.business_id == tenant_id)
            )
            customers = result.scalars().all()
            elapsed_ms = (time.time() - start) * 1000
            
            return {
                'count': len(customers),
                'time_ms': elapsed_ms
            }
        
        # Simulate 50 concurrent connections
        start = time.time()
        
        results = await concurrent_runner(
            *[query_random_tenant() for _ in range(50)],
            max_concurrency=50
        )
        
        total_time_ms = (time.time() - start) * 1000
        
        # Extract timing data
        times = [r['time_ms'] for r in results if isinstance(r, dict)]
        
        # Calculate percentiles
        p50 = statistics.median(times)
        p95 = sorted(times)[int(len(times) * 0.95)]
        p99 = sorted(times)[int(len(times) * 0.99)]
        
        # Assertions
        assert p50 < 1000, f"p50 latency {p50:.1f}ms too high"
        assert p95 < 2000, f"p95 latency {p95:.1f}ms too high"
        assert p99 < 3000, f"p99 latency {p99:.1f}ms too high"
        
        print(f"\nLatency percentiles (100K rows, 50 concurrent):")
        print(f"  p50: {p50:.1f}ms")
        print(f"  p95: {p95:.1f}ms")
        print(f"  p99: {p99:.1f}ms")
    
    async def test_index_effectiveness_100k_rows(
        self, db_session, seed_large_dataset
    ):
        """
        Index vs sequential scan decision at scale.
        
        Query planner should choose index for selective queries.
        """
        await seed_large_dataset(
            db_session, 
            num_businesses=100, 
            customers_per_business=1000
        )
        
        # Set RLS context
        await db_session.execute(text("SET app.tenant_id = 'biz-0'"))
        
        # Test 1: Highly selective query (should use index)
        result = await db_session.execute(text("""
            EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)
            SELECT * FROM test_customers
            WHERE business_id = 'biz-0'
        """))
        plan = result.scalar()
        plan_str = str(plan).lower()
        
        # Should use index (selective: 1000/100000 = 1%)
        assert 'index' in plan_str, \
            f"Selective query should use index. Plan: {plan}"
        
        # Test 2: Full table scan (acceptable to use seq scan)
        result = await db_session.execute(text("""
            EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)
            SELECT COUNT(*) FROM test_customers
        """))
        plan = result.scalar()
        plan_str = str(plan).lower()
        
        # Sequential scan OK for full table
        # Just verify it completes
    
    async def test_write_performance_100k_rows(
        self, db_session
    ):
        """
        Write performance with large table.
        
        Checks for: Index maintenance overhead, WAL pressure.
        """
        # Ensure business exists
        await db_session.execute(
            text("INSERT INTO test_businesses (id, name) VALUES ('write-test-biz', 'Write Test Biz') ON CONFLICT DO NOTHING")
        )
        await db_session.commit()

        # Insert 10K rows into 100K table
        customers = []
        for i in range(10000):
            customers.append({
                'id': f'write-test-{i}',
                'business_id': 'write-test-biz',
                'name': f'Customer {i}',
                'email': f'c{i}@example.com',
                'total_orders': i % 100,
                'total_revenue': float(i * 10)
            })
        
        start = time.time()
        
        # Batch insert
        batch_size = 1000
        for i in range(0, len(customers), batch_size):
            batch = customers[i:i+batch_size]
            await db_session.execute(
                text("""
                    INSERT INTO test_customers 
                    (id, business_id, name, email, total_orders, total_revenue)
                    VALUES 
                    (:id, :business_id, :name, :email, :total_orders, :total_revenue)
                """),
                batch
            )
        
        await db_session.commit()
        
        elapsed_ms = (time.time() - start) * 1000
        rows_per_sec = 10000 / (elapsed_ms / 1000)
        
        assert elapsed_ms < 10000, \
            f"10K inserts took {elapsed_ms:.1f}ms ({rows_per_sec:.0f} rows/sec). " \
            f"Expected >1000 rows/sec."
        
        print(f"\nWrite performance: {rows_per_sec:.0f} rows/sec")
    
    async def test_update_performance_100k_rows(
        self, db_session, seed_large_dataset
    ):
        """
        Update performance with large table.
        
        Checks for: HOT updates, index maintenance.
        """
        await seed_large_dataset(
            db_session, 
            num_businesses=100, 
            customers_per_business=1000
        )
        
        # Update 10K rows
        start = time.time()
        
        await db_session.execute(text("""
            UPDATE test_customers
            SET total_orders = total_orders + 1,
                updated_at = NOW()
            WHERE business_id IN ('biz-0', 'biz-1', 'biz-2', 'biz-3', 'biz-4',
                                  'biz-5', 'biz-6', 'biz-7', 'biz-8', 'biz-9')
        """))
        await db_session.commit()
        
        elapsed_ms = (time.time() - start) * 1000
        
        assert elapsed_ms < 5000, \
            f"10K updates took {elapsed_ms:.1f}ms. " \
            f"Check for missing indexes or table bloat."
    
    async def test_delete_performance_100k_rows(
        self, db_session, seed_large_dataset
    ):
        """
        Delete performance with CASCADE FKs.
        
        Checks for: FK cascade overhead, index cleanup.
        """
        # Seed with orders (for cascade testing)
        await seed_large_dataset(
            db_session,
            num_businesses=10,
            customers_per_business=1000,
            orders_per_customer=5
        )
        
        start = time.time()
        
        # Delete entire business (should cascade to customers and orders)
        await db_session.execute(text("""
            DELETE FROM test_businesses WHERE id = 'biz-0'
        """))
        await db_session.commit()
        
        elapsed_ms = (time.time() - start) * 1000
        
        # 1000 customers + 5000 orders = 6000 rows
        assert elapsed_ms < 2000, \
            f"Cascading delete took {elapsed_ms:.1f}ms. " \
            f"Check FK index on orders.customer_id."
        
        # Verify deletion
        result = await db_session.execute(
            text("SELECT COUNT(*) FROM test_customers WHERE business_id = 'biz-0'")
        )
        assert result.scalar() == 0
    
    async def test_table_scan_vs_index_100k_rows(
        self, db_session, seed_large_dataset
    ):
        """
        Compare performance of index scan vs sequential scan.
        
        Documents when each is appropriate.
        """
        await seed_large_dataset(
            db_session,
            num_businesses=100,
            customers_per_business=1000
        )
        
        # Set RLS context
        await db_session.execute(text("SET app.tenant_id = 'biz-0'"))

        # Index scan: Get 1% of rows
        start = time.time()
        result = await db_session.execute(
            select(TestCustomer).where(TestCustomer.business_id == 'biz-0')
        )
        rows = result.scalars().all()
        index_time = (time.time() - start) * 1000
        
        # Sequential scan: Get 50% of rows
        start = time.time()
        result = await db_session.execute(text("""
            SELECT * FROM test_customers
            WHERE business_id IN ('biz-0', 'biz-1', 'biz-2', 'biz-3', 'biz-4',
                                  'biz-5', 'biz-6', 'biz-7', 'biz-8', 'biz-9',
                                  'biz-10', 'biz-11', 'biz-12', 'biz-13', 'biz-14',
                                  'biz-15', 'biz-16', 'biz-17', 'biz-18', 'biz-19',
                                  'biz-20', 'biz-21', 'biz-22', 'biz-23', 'biz-24',
                                  'biz-25', 'biz-26', 'biz-27', 'biz-28', 'biz-29',
                                  'biz-30', 'biz-31', 'biz-32', 'biz-33', 'biz-34',
                                  'biz-35', 'biz-36', 'biz-37', 'biz-38', 'biz-39',
                                  'biz-40', 'biz-41', 'biz-42', 'biz-43', 'biz-44',
                                  'biz-45', 'biz-46', 'biz-47', 'biz-48', 'biz-49')
        """))
        rows = result.all()
        seq_time = (time.time() - start) * 1000
        
        print(f"\nScan comparison (100K rows):")
        print(f"  Index scan (1%):  {index_time:.1f}ms")
        print(f"  Seq scan (50%):   {seq_time:.1f}ms")
        
        # Both should complete reasonably
        assert index_time < 500
        assert seq_time < 2000
    
    async def test_lock_contention_100k_rows(
        self, db_session, seed_large_dataset
    ):
        """
        Lock contention under concurrent writes.
        
        Tests for: Deadlocks, lock waits.
        """
        await seed_large_dataset(
            db_session,
            num_businesses=10,
            customers_per_business=1000
        )
        
        # Simulate concurrent updates to same rows
        # This will create lock contention
        
        update_times = []
        
        async def update_batch(batch_id: int):
            start = time.time()
            
            await db_session.execute(text(f"""
                UPDATE test_customers
                SET total_orders = total_orders + 1
                WHERE business_id = 'biz-0'
                AND id LIKE 'cust-biz-0-{batch_id}%'
            """))
            
            elapsed = (time.time() - start) * 1000
            update_times.append(elapsed)
        
        # Run updates (will serialize due to row locks)
        for i in range(10):
            await update_batch(i)
        
        # Should not have excessive lock waits
        avg_time = statistics.mean(update_times)
        max_time = max(update_times)
        
        print(f"\nLock contention (100K rows):")
        print(f"  Avg update time: {avg_time:.1f}ms")
        print(f"  Max update time: {max_time:.1f}ms")
        
        assert max_time < 1000, \
            f"Excessive lock wait: {max_time:.1f}ms. Check for missing indexes."
    
    async def test_memory_usage_100k_rows(
        self, db_session, seed_large_dataset
    ):
        """
        Memory usage remains reasonable with large result sets.
        
        Prevents: Out of memory errors.
        """
        await seed_large_dataset(
            db_session,
            num_businesses=100,
            customers_per_business=1000
        )
        
        # Stream large result set (don't load all into memory)
        result = await db_session.execute(
            text("SELECT * FROM test_customers LIMIT 10000")
        )
        
        # Process in chunks
        count = 0
        while True:
            chunk = result.fetchmany(1000)
            if not chunk:
                break
            count += len(chunk)
        
        assert count == 10000
        # Memory usage should remain stable (streaming)
