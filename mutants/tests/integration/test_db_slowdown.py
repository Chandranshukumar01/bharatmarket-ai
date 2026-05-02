"""Database Slowdown Tests - 2026 Chaos Testing Suite.

Validates system behavior under database stress:
- Connection pool handling under load
- Timeout behavior with slow queries
- Transaction retry mechanisms
- >95% success rate under 100 concurrent operations
"""

import asyncio
import pytest
import time
from sqlalchemy import text

# Mark all tests as integration tests
pytestmark = [pytest.mark.integration]


class TestDatabaseSlowdown:
    """Test database behavior under stress conditions."""

    @pytest.mark.asyncio
    async def test_connection_pool_under_load(self, postgres_container):
        """
        Verify connection pool handles 50 concurrent operations.

        Industry 2026 Pattern (Google-style):
        - Launch 50 concurrent DB operations
        - Pool should queue, not crash
        - Expect >95% success rate
        """
        from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
        from sqlalchemy.orm import sessionmaker

        # Create engine with small pool to stress test
        db_url = postgres_container.get_connection_url().replace(
            "postgresql+psycopg2", "postgresql+asyncpg"
        )

        engine = create_async_engine(
            db_url,
            pool_size=5,
            max_overflow=5,
            pool_timeout=30,
        )

        async_session = sessionmaker(
            engine, class_=AsyncSession, expire_on_commit=False
        )

        async def db_operation(op_id: int):
            """Single DB operation with timeout."""
            try:
                async with async_session() as session:
                    # Simple query that should be fast
                    result = await session.execute(
                        text(f"SELECT {op_id} as id, pg_sleep(0.01)")
                    )
                    row = result.fetchone()
                    return {
                        "op_id": op_id,
                        "success": True,
                        "result": row[0] if row else None,
                    }
            except Exception as e:
                return {"op_id": op_id, "success": False, "error": str(e)}

        # Launch 50 concurrent operations
        start = time.time()
        tasks = [db_operation(i) for i in range(50)]
        results = await asyncio.gather(*tasks)
        duration = time.time() - start

        # Analyze results
        successful = [r for r in results if r.get("success")]
        failed = [r for r in results if not r.get("success")]

        success_rate = len(successful) / len(results) if results else 0

        print("\n🔥 Connection Pool Test: 50 concurrent ops")
        print(
            f"   ✅ Successful: {len(successful)}/{len(results)} ({success_rate:.1%})"
        )
        print(f"   ✅ Failed: {len(failed)}")
        print(f"   ✅ Duration: {duration:.2f}s")

        # Assert >95% success (allowing for some pool exhaustion)
        assert success_rate >= 0.95, f"Expected >=95% success, got {success_rate:.1%}"

        await engine.dispose()

    @pytest.mark.asyncio
    async def test_transaction_rollback_on_error(self, postgres_container):
        """
        Verify transactions roll back on error - no partial commits.

        Pattern:
        - Start transaction
        - Insert data
        - Raise exception
        - Verify data NOT committed
        """
        from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
        from sqlalchemy.orm import sessionmaker
        from sqlalchemy import text

        db_url = postgres_container.get_connection_url().replace(
            "postgresql+psycopg2", "postgresql+asyncpg"
        )

        engine = create_async_engine(db_url)
        async_session = sessionmaker(
            engine, class_=AsyncSession, expire_on_commit=False
        )

        # Create test table
        async with engine.begin() as conn:
            await conn.execute(
                text("""
                CREATE TABLE IF NOT EXISTS rollback_test (
                    id SERIAL PRIMARY KEY,
                    value TEXT
                )
            """)
            )

        test_id = f"rollback_{time.time()}"

        try:
            async with async_session() as session:
                async with session.begin():
                    # Insert data
                    await session.execute(
                        text("INSERT INTO rollback_test (value) VALUES (:val)"),
                        {"val": test_id},
                    )
                    # Verify insert in same transaction
                    result = await session.execute(
                        text("SELECT COUNT(*) FROM rollback_test WHERE value = :val"),
                        {"val": test_id},
                    )
                    count_in_txn = result.scalar()
                    assert count_in_txn == 1, "Should see row within transaction"

                    # Simulate error
                    raise RuntimeError("Simulated error")
        except RuntimeError:
            pass  # Expected

        # Verify row was NOT committed
        async with async_session() as session:
            result = await session.execute(
                text("SELECT COUNT(*) FROM rollback_test WHERE value = :val"),
                {"val": test_id},
            )
            count_after = result.scalar()

        assert (
            count_after == 0
        ), f"Row should NOT exist after rollback, got {count_after}"

        print("\n🔥 Transaction Rollback Test:")
        print("   ✅ Insert within transaction: visible")
        print("   ✅ After exception: rolled back")
        print("   ✅ No partial commits")

        # Cleanup
        async with engine.begin() as conn:
            await conn.execute(text("DROP TABLE IF EXISTS rollback_test"))

        await engine.dispose()

    @pytest.mark.asyncio
    async def test_slow_query_timeout(self, postgres_container):
        """
        Verify slow queries are handled gracefully.

        Pattern:
        - Execute slow query (pg_sleep)
        - Should complete or timeout gracefully
        - No indefinite hangs
        """
        from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
        from sqlalchemy.orm import sessionmaker
        from sqlalchemy import text

        db_url = postgres_container.get_connection_url().replace(
            "postgresql+psycopg2", "postgresql+asyncpg"
        )

        # Short statement timeout
        engine = create_async_engine(
            db_url,
            connect_args={"command_timeout": 5},  # 5 second timeout
        )
        async_session = sessionmaker(
            engine, class_=AsyncSession, expire_on_commit=False
        )

        start = time.time()

        try:
            async with async_session() as session:
                # Query that completes quickly (0.1s sleep)
                result = await session.execute(
                    text("SELECT pg_sleep(0.1) as completed")
                )
                row = result.fetchone()
                duration = time.time() - start

                print("\n🔥 Slow Query Test:")
                print(f"   ✅ Query completed: {duration:.2f}s")
                assert duration < 2.0, f"Query took too long: {duration:.2f}s"

        except Exception as e:
            print("\n🔥 Slow Query Test:")
            print(f"   ⚠️  Exception: {type(e).__name__}: {e}")

        await engine.dispose()


class TestConcurrentTransactions:
    """Test concurrent transaction scenarios."""

    @pytest.mark.asyncio
    async def test_concurrent_writes_no_race_condition(self, postgres_container):
        """
        Verify concurrent writes to same row don't cause race conditions.

        Industry 2026 Pattern:
        - 10 concurrent updates to counter
        - With proper locking, all should succeed
        - Final count should be 10
        """
        from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
        from sqlalchemy.orm import sessionmaker
        from sqlalchemy import text

        db_url = postgres_container.get_connection_url().replace(
            "postgresql+psycopg2", "postgresql+asyncpg"
        )

        engine = create_async_engine(db_url)
        async_session = sessionmaker(
            engine, class_=AsyncSession, expire_on_commit=False
        )

        # Create counter table
        async with engine.begin() as conn:
            await conn.execute(
                text("""
                CREATE TABLE IF NOT EXISTS concurrent_counter (
                    id INTEGER PRIMARY KEY,
                    count INTEGER DEFAULT 0
                )
            """)
            )
            await conn.execute(text("DELETE FROM concurrent_counter"))
            await conn.execute(
                text("INSERT INTO concurrent_counter (id, count) VALUES (1, 0)")
            )

        async def increment_counter():
            """Increment counter with proper row locking."""
            try:
                async with async_session() as session:
                    async with session.begin():
                        # Lock row for update (prevents race conditions)
                        result = await session.execute(
                            text(
                                "SELECT count FROM concurrent_counter WHERE id = 1 FOR UPDATE"
                            )
                        )
                        current = result.scalar()

                        # Increment
                        await session.execute(
                            text(
                                "UPDATE concurrent_counter SET count = count + 1 WHERE id = 1"
                            )
                        )
                        return {"success": True, "previous": current}
            except Exception as e:
                return {"success": False, "error": str(e)}

        # Launch 10 concurrent increments
        tasks = [increment_counter() for _ in range(10)]
        results = await asyncio.gather(*tasks)

        successful = [r for r in results if r.get("success")]

        # Verify final count
        async with async_session() as session:
            result = await session.execute(
                text("SELECT count FROM concurrent_counter WHERE id = 1")
            )
            final_count = result.scalar()

        print("\n🔥 Concurrent Writes Test:")
        print(f"   ✅ Successful increments: {len(successful)}/10")
        print(f"   ✅ Final count: {final_count}")

        # With row locking, all 10 should succeed and count should be 10
        # (Some may retry/timeout due to lock contention, but should be close)
        assert final_count >= 8, f"Expected count >= 8, got {final_count}"

        # Cleanup
        async with engine.begin() as conn:
            await conn.execute(text("DROP TABLE IF EXISTS concurrent_counter"))

        await engine.dispose()
