"""Strict Async Testing Guard - Enforces async correctness at test boundary.

2026 REFACTOR: Prevents async leaks, unawaited coroutines, and AsyncMock misuse.

USAGE:
    # In conftest.py or at top of test file:
    from tests.unit._strict_async_guard import (
        assert_all_awaited,
        assert_async_mock_used,
        assert_no_pending_tasks,
        AsyncTestCase,
        strict_async_fixture,
    )

RULES ENFORCED:
    1. All coroutines must be awaited or scheduled via TaskManager
    2. AsyncMock must be properly configured and awaited
    3. No leaked tasks after test completion
    4. Event loop must be clean between tests
"""

import asyncio
import inspect
import sys
from typing import Any, Optional
from unittest.mock import AsyncMock, MagicMock
import warnings
import pytest


def assert_all_awaited(obj: Any, context: str = "") -> None:
    """Assert that object is not an unawaited coroutine.
    
    Args:
        obj: Object to check
        context: Additional context for error message
        
    Raises:
        AssertionError: If obj is an unawaited coroutine
    """
    if inspect.iscoroutine(obj):
        # Try to clean up by closing the coroutine
        try:
            obj.close()
        except Exception:
            pass
        raise AssertionError(
            f"❌ Coroutine was not awaited{f' in {context}' if context else ''}.\n"
            f"   Object: {obj}\n"
            f"   Fix: Add 'await' or use 'asyncio.create_task()' with tracking."
        )
    
    # Check for coroutine methods that weren't called with await
    if hasattr(obj, '__await__') and not asyncio.isfuture(obj):
        if not isinstance(obj, (asyncio.Task, asyncio.Future)):
            raise AssertionError(
                f"❌ Awaitable object not properly awaited{f' in {context}' if context else ''}.\n"
                f"   Type: {type(obj)}\n"
                f"   Fix: Use 'await' before the async call."
            )


def assert_async_mock_used(mock: Any, must_be_awaited: bool = True) -> None:
    """Assert that AsyncMock is properly configured and used.
    
    Args:
        mock: Mock object to check
        must_be_awaited: If True, require that mock was actually awaited
        
    Raises:
        AssertionError: If mock is not proper AsyncMock or wasn't awaited
    """
    if not isinstance(mock, AsyncMock):
        if isinstance(mock, MagicMock):
            raise AssertionError(
                f"❌ Using MagicMock for async function. Use AsyncMock instead.\n"
                f"   Mock: {mock}\n"
                f"   Fix: Replace MagicMock(return_value=...) with AsyncMock(return_value=...)"
            )
        raise AssertionError(
            f"❌ Not an AsyncMock.\n"
            f"   Type: {type(mock)}\n"
            f"   Fix: Use unittest.mock.AsyncMock"
        )
    
    if must_be_awaited and hasattr(mock, 'await_count'):
        if mock.await_count == 0 and mock.call_count > 0:
            raise AssertionError(
                f"❌ AsyncMock was called but NOT awaited.\n"
                f"   call_count={mock.call_count}, await_count={mock.await_count}\n"
                f"   Fix: Add 'await' before the mock call in your test."
            )


def assert_no_pending_tasks(loop: Optional[asyncio.AbstractEventLoop] = None) -> None:
    """Assert that no async tasks are pending/leaked.
    
    Args:
        loop: Event loop to check (defaults to running loop)
        
    Raises:
        AssertionError: If there are pending tasks
    """
    if loop is None:
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            # No loop running - that's fine
            return
    
    pending = [t for t in asyncio.all_tasks(loop) if not t.done()]
    
    if pending:
        # Cancel pending tasks to clean up
        for task in pending:
            task.cancel()
        
        # Wait briefly for cancellation to complete
        if pending:
            try:
                loop.run_until_complete(asyncio.wait(pending, timeout=1.0))
            except Exception:
                pass
        
        task_info = [f"  - {t.get_name()}: {t.get_coro()}" for t in pending]
        raise AssertionError(
            f"❌ Leaked {len(pending)} async task(s):\n" + "\n".join(task_info) + 
            "\n   Fix: Ensure all tasks complete or are cancelled in test teardown."
        )


def assert_no_unawaited_coroutines() -> None:
    """Check for unawaited coroutines using Python's warning system.
    
    Raises:
        AssertionError: If RuntimeWarning about coroutines was triggered
    """
    # Force collection of garbage to trigger any pending coroutine warnings
    import gc
    gc.collect()
    
    # Check for warnings that were raised
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        gc.collect()
        
        for warning in w:
            if issubclass(warning.category, RuntimeWarning):
                msg = str(warning.message)
                if "coroutine" in msg.lower() and "awaited" in msg.lower():
                    raise AssertionError(
                        f"❌ RuntimeWarning: {msg}\n"
                        f"   Fix: Add 'await' to the coroutine call or use asyncio.create_task()"
                    )


class AsyncTestCase:
    """Base class for async tests with built-in guards.
    
    Example:
        class MyTest(AsyncTestCase):
            async def test_async_function(self):
                result = await my_async_func()
                self.assert_async_properly_awaited(result)
    """
    
    def setup_method(self) -> None:
        """Setup with clean event loop state."""
        self._loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self._loop)
    
    def teardown_method(self) -> None:
        """Teardown with leak detection."""
        try:
            assert_no_pending_tasks(self._loop)
        finally:
            # Clean up loop
            if self._loop.is_running():
                self._loop.stop()
            if not self._loop.is_closed():
                self._loop.close()
            asyncio.set_event_loop(None)
    
    def assert_async_properly_awaited(self, result: Any, context: str = "") -> None:
        """Assert that async result was properly handled."""
        assert_all_awaited(result, context)
    
    def assert_mock_is_async(self, mock: Any) -> None:
        """Assert that mock is AsyncMock and properly used."""
        assert_async_mock_used(mock)


@pytest.fixture
def strict_async_fixture():
    """Pytest fixture that enforces async cleanliness.
    
    Usage:
        @pytest.mark.usefixtures("strict_async_fixture")
        async def test_something():
            # Any leaked tasks or unawaited coroutines will fail the test
            pass
    """
    # Pre-test: ensure clean state
    loop = asyncio.get_event_loop()
    
    yield
    
    # Post-test: check for leaks
    assert_no_pending_tasks(loop)
    assert_no_unawaited_coroutines()


def patch_async_for_test(
    target: str,
    return_value: Any = None,
    side_effect: Any = None,
) -> AsyncMock:
    """Create a properly configured AsyncMock for patching async functions.
    
    Args:
        target: Path to the async function to patch
        return_value: Value the async function should return
        side_effect: Side effect (exception or callable)
        
    Returns:
        Configured AsyncMock ready for use
        
    Example:
        mock = patch_async_for_test(
            "my_module.my_async_func",
            return_value={"data": "test"}
        )
        with patch(target, mock):
            result = await my_async_func()
            mock.assert_awaited_once()
    """
    mock = AsyncMock()
    
    if side_effect is not None:
        mock.side_effect = side_effect
    elif return_value is not None:
        mock.return_value = return_value
    else:
        # Default: return None for void async functions
        mock.return_value = None
    
    return mock


# Pytest hook for global async leak detection
def pytest_runtest_teardown(item, nextitem):
    """Global teardown hook to catch async leaks in any test."""
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            pending = [t for t in asyncio.all_tasks(loop) if not t.done()]
            if pending:
                # Cancel and report
                for task in pending:
                    task.cancel()
                # Don't fail here to avoid interfering with other fixtures
                # Just log the warning
                print(f"\n⚠️  WARNING: {len(pending)} leaked task(s) in {item.nodeid}")
    except Exception:
        pass
