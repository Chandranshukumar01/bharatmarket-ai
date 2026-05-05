"""Tests for thread execution decorator.

BEHAVIOR: _run_in_thread decorator execution
LINE BUDGET: ≤150 lines | TEST BUDGET: ≤10 tests
"""

import pytest
import warnings
from unittest.mock import AsyncMock


class TestThreadDecoratorSuccess:
    """Thread decorator executes sync functions in thread pool."""

    @pytest.mark.asyncio
    async def test_run_in_thread_executes_sync_function(self):
        """BEHAVIOR_ID: PERS_050
        Sync function runs in thread pool and returns result."""
        import warnings
        from apps.backend.core.persistence.service import _run_in_thread

        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)
            @_run_in_thread
            def sync_add(x, y):
                return x + y

            result = await sync_add(5, 3)

        assert result == 8

    @pytest.mark.asyncio
    async def test_run_in_thread_preserves_multiple_args(self):
        """BEHAVIOR_ID: PERS_051
        Multiple positional args passed correctly to function."""
        import warnings
        from apps.backend.core.persistence.service import _run_in_thread

        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)
            @_run_in_thread
            def sync_func(a, b, c):
                return f"{a}-{b}-{c}"

            result = await sync_func(1, 2, "test")

        assert result == "1-2-test"


class TestThreadDecoratorExceptions:
    """Thread decorator propagates exceptions correctly."""

    @pytest.mark.asyncio
    async def test_run_in_thread_propagates_exceptions(self):
        """BEHAVIOR_ID: PERS_052
        Exceptions from sync function are propagated to caller."""
        import warnings
        from apps.backend.core.persistence.service import _run_in_thread

        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)
            @_run_in_thread
            def sync_raise():
                raise ValueError("Test error")

            with pytest.raises(ValueError, match="Test error"):
                await sync_raise()

    @pytest.mark.asyncio
    async def test_run_in_thread_propagates_runtime_error(self):
        """BEHAVIOR_ID: PERS_053
        RuntimeError is propagated correctly."""
        import warnings
        from apps.backend.core.persistence.service import _run_in_thread

        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)
            @_run_in_thread
            def sync_runtime_error():
                raise RuntimeError("Runtime problem")

            with pytest.raises(RuntimeError, match="Runtime problem"):
                await sync_runtime_error()
