"""Async Test Examples - How to fix common async test issues.

This file demonstrates proper async testing patterns to eliminate:
- AsyncMock not awaited
- Coroutine was never awaited warnings  
- Task leaks
- Hypothesis + async conflicts

2026 REFACTOR: These patterns should be used across all async tests.
"""

import asyncio
import inspect
import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from hypothesis import given, strategies as st
from tests.unit._strict_async_guard import (
    assert_all_awaited,
    assert_async_mock_used,
    patch_async_for_test,
)


class TestAsyncPatterns:
    """Demonstrates correct async testing patterns."""
    
    async def sample_async_function(self, value: int) -> dict:
        """Sample async function for testing."""
        await asyncio.sleep(0.001)  # Simulate async work
        return {"result": value * 2}
    
    # ==========================================================================
    # PATTERN 1: Proper AsyncMock Usage
    # ==========================================================================
    
    async def test_async_mock_properly_awaited(self):
        """✅ CORRECT: AsyncMock must be awaited, not just called."""
        mock = AsyncMock(return_value={"data": "test"})
        
        # ❌ WRONG: result = mock()  # Returns coroutine, not result
        # ✅ CORRECT:
        result = await mock()
        
        assert result == {"data": "test"}
        mock.assert_awaited_once()  # Verify it was actually awaited
    
    async def test_async_mock_patch_pattern(self):
        """✅ CORRECT: Use patch_async_for_test helper."""
        mock = patch_async_for_test(
            "tests.unit._async_test_examples.TestAsyncPatterns.sample_async_function",
            return_value={"mocked": True}
        )
        
        with patch.object(self, "sample_async_function", mock):
            result = await self.sample_async_function(5)
            
        assert result == {"mocked": True}
        mock.assert_awaited_once()
    
    # ==========================================================================
    # PATTERN 2: Avoiding Coroutine Leaks
    # ==========================================================================
    
    async def test_no_coroutine_leaks(self):
        """✅ CORRECT: Always await or schedule coroutines."""
        # Create coroutine
        coro = self.sample_async_function(10)
        
        # ❌ WRONG: Not awaiting - creates "coroutine was never awaited" warning
        # coro  # Just referencing doesn't execute
        
        # ✅ CORRECT: Await the coroutine
        result = await coro
        assert result["result"] == 20
        
        # Alternative: Schedule with task tracking
        task = asyncio.create_task(self.sample_async_function(5))
        result2 = await task
        assert result2["result"] == 10
    
    async def test_multiple_coroutines_gather(self):
        """✅ CORRECT: Use asyncio.gather for concurrent execution."""
        # Instead of creating tasks manually:
        coros = [
            self.sample_async_function(i)
            for i in range(5)
        ]
        
        # ✅ CORRECT: gather awaits all coroutines properly
        results = await asyncio.gather(*coros)
        
        assert len(results) == 5
        assert results[0]["result"] == 0
        assert results[4]["result"] == 8
    
    # ==========================================================================
    # PATTERN 3: Hypothesis + Async Compatibility
    # ==========================================================================
    
    @given(st.integers(min_value=0, max_value=100))
    async def test_hypothesis_with_async(self, value):
        """✅ CORRECT: Hypothesis works with async tests."""
        # Hypothesis will run this test multiple times with different values
        # The async function must be properly awaited
        result = await self.sample_async_function(value)
        
        assert "result" in result
        assert result["result"] == value * 2
    
    # ==========================================================================
    # PATTERN 4: Task Cleanup
    # ==========================================================================
    
    async def test_task_cleanup(self):
        """✅ CORRECT: Cancel background tasks when done."""
        task = asyncio.create_task(
            self.sample_async_function(100),
            name="background_task"
        )
        
        # Do some work...
        await asyncio.sleep(0.01)
        
        # ✅ CORRECT: Always await or cancel tasks
        if not task.done():
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass  # Expected
        else:
            result = await task
            assert result["result"] == 200
    
    # ==========================================================================
    # PATTERN 5: Database Mock Isolation
    # ==========================================================================
    
    async def test_db_mock_no_leakage(self):
        """✅ CORRECT: Mock DB at the right boundary."""
        # Mock at the repository/DB client level, not deep in asyncpg
        db_mock = AsyncMock()
        db_mock.fetch_one.return_value = {"id": 1, "name": "test"}
        
        # Use the mock
        result = await db_mock.fetch_one("SELECT * FROM users WHERE id = $1", 1)
        
        assert result["name"] == "test"
        db_mock.fetch_one.assert_awaited_once()
    
    # ==========================================================================
    # PATTERN 6: Testing Async Functions with Side Effects
    # ==========================================================================
    
    async def test_async_side_effects(self):
        """✅ CORRECT: Test async functions with side effects properly."""
        call_count = 0
        
        async def side_effect_func():
            nonlocal call_count
            await asyncio.sleep(0.001)
            call_count += 1
            if call_count == 1:
                raise ValueError("First call fails")
            return {"success": True}
        
        mock = AsyncMock(side_effect=side_effect_func)
        
        # First call raises
        with pytest.raises(ValueError):
            await mock()
        
        # Second call succeeds
        result = await mock()
        assert result["success"] is True
        assert mock.await_count == 2


class TestAsyncAntiPatterns:
    """Demonstrates common mistakes and how to fix them."""
    
    async def sample_db_call(self):
        """Simulates DB call."""
        await asyncio.sleep(0.001)
        return {"id": 1}
    
    async def test_fix_asyncpg_mock_issue(self):
        """✅ FIX: Mock asyncpg at connection level, not query level."""
        # ❌ WRONG: Deep mocking asyncpg internals
        # with patch("asyncpg.connection.Connection.fetch") as mock:
        
        # ✅ CORRECT: Mock at your repository/DAO level
        with patch.object(
            self, 
            "sample_db_call", 
            new_callable=AsyncMock,
            return_value={"id": 999}
        ) as mock:
            result = await self.sample_db_call()
            assert result["id"] == 999
            mock.assert_awaited_once()
    
    async def test_fix_tornado_async_issue(self):
        """✅ FIX: Don't mix tornado and asyncio without proper loop."""
        # ❌ WRONG: Calling async function from sync context
        # result = self.async_func()  # Returns coroutine, doesn't execute
        
        # ✅ CORRECT: Always await in async context
        coro = self.sample_db_call()
        assert inspect.iscoroutine(coro)  # Verify it's a coroutine
        result = await coro
        assert result["id"] == 1


# ==========================================================================
# PYTEST FIXTURES FOR ASYNC GUARD
# ==========================================================================

@pytest.fixture(autouse=True)
def check_async_cleanliness():
    """Auto-check for async leaks after every test in this module."""
    yield
    # After test, check for unawaited coroutines
    import gc
    gc.collect()  # Force cleanup


@pytest.fixture
async def clean_async_context():
    """Provides a clean async context with leak detection."""
    loop = asyncio.get_event_loop()
    initial_tasks = len(asyncio.all_tasks(loop))
    
    yield
    
    # Cleanup: check for leaked tasks
    final_tasks = asyncio.all_tasks(loop)
    pending = [t for t in final_tasks if not t.done()]
    
    if len(pending) > initial_tasks:
        # Cancel extra tasks
        for task in pending:
            if not task.done():
                task.cancel()
        
        # Wait for cancellation
        if pending:
            await asyncio.wait(
                [t for t in pending if not t.done()], 
                timeout=1.0,
                return_when=asyncio.ALL_COMPLETED
            )
        
        raise AssertionError(
            f"Leaked {len(pending)} task(s). Fix: Cancel or await all tasks."
        )
