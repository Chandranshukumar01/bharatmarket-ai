"""P0 Critical: Supervisor prevents background task leaks.

Failure modes:
- Task spawn during shutdown → undefined behavior
- Task exception not logged → silent failures
- Shutdown timeout → zombie tasks
- No cleanup callback → memory leak
"""

import pytest
import asyncio
from unittest.mock import patch


class TestSupervisorCriticalPaths:
    """Test supervisor lifecycle management."""

    @pytest.mark.asyncio
    async def test_supervisor_spawns_task(self):
        from backend.utils.supervisor import Supervisor

        """P0: Should spawn background task and track it."""
        supervisor = Supervisor()

        async def background_work():
            await asyncio.sleep(0.1)
            return "done"

        task = supervisor.spawn(background_work(), name="test_task")

        assert task in supervisor._tasks, "Task should be tracked"
        assert supervisor.task_count() == 1, "Active task count should be 1"

        # Wait for completion
        await task
        assert supervisor.task_count() == 0, "Task count should be 0 after completion"

    @pytest.mark.asyncio
    async def test_supervisor_raises_on_spawn_during_shutdown(self):
        """P0: Should prevent task spawn during shutdown.

        Tests line 59-60 - critical for clean shutdown.
        """
        from backend.utils.supervisor import Supervisor

        supervisor = Supervisor()

        # Initiate shutdown
        supervisor._shutdown = True

        with pytest.raises(RuntimeError, match="Cannot spawn tasks during shutdown"):
            supervisor.spawn(asyncio.sleep(0.1))

    @pytest.mark.asyncio
    async def test_supervisor_logs_task_exception(self):
        """P0: Should log task exceptions for observability.

        Tests line 69-72 - silent failures are production killers.
        """
        from backend.utils.supervisor import Supervisor

        supervisor = Supervisor()

        async def failing_task():
            raise ValueError("Task failed!")

        with patch("backend.utils.supervisor.logger") as mock_logger:
            task = supervisor.spawn(failing_task(), name="failing_task")

            # Wait for task to complete and callback to fire
            await asyncio.sleep(0.1)

            mock_logger.error.assert_called_once()
            assert "Task failing_task failed" in mock_logger.error.call_args[0][0]

    @pytest.mark.asyncio
    async def test_supervisor_shuts_down_cleanly(self):
        """P0: Should cancel and await all tasks on shutdown.

        Tests line 79-108 - unclean shutdowns cause resource leaks.
        """
        from backend.utils.supervisor import Supervisor

        supervisor = Supervisor()

        async def long_task():
            await asyncio.sleep(100)  # Long sleep to force cancellation

        task = supervisor.spawn(long_task(), name="long_task")
        assert supervisor.task_count() == 1

        # Shutdown should cancel the task
        await supervisor.shutdown(timeout=1.0)

        # Task should be cancelled
        assert task.cancelled() or task.done(), "Task should be cancelled or done"
        assert supervisor.task_count() == 0, "All tasks should be cleared"

    @pytest.mark.asyncio
    async def test_supervisor_shutdown_timeout_warning(self):
        """P0: Should handle timeout when tasks don't finish in time.

        Tests line 105-106.
        """
        from backend.utils.supervisor import Supervisor

        supervisor = Supervisor()

        async def stuck_task():
            # Task that takes forever - will timeout
            await asyncio.sleep(100)

        supervisor.spawn(stuck_task(), name="stuck_task")

        # Shutdown with very short timeout - should complete without hanging
        await supervisor.shutdown(timeout=0.1)

        # Supervisor should have cleared tasks even with timeout
        assert supervisor.task_count() == 0, "Tasks should be cleared after shutdown"

    @pytest.mark.asyncio
    async def test_supervisor_ignores_cancelled_error_in_callback(self):
        """P1: Should not log CancelledError as failure.

        Tests line 73-74 - expected behavior during shutdown.
        """
        from backend.utils.supervisor import Supervisor

        supervisor = Supervisor()

        async def cancelled_task():
            raise asyncio.CancelledError()  # Simulate shutdown cancellation

        with patch("backend.utils.supervisor.logger") as mock_logger:
            task = supervisor.spawn(cancelled_task())
            await asyncio.sleep(0.1)

            # Should NOT log error for CancelledError
            mock_logger.error.assert_not_called()


class TestSupervisorConcurrency:
    """Test supervisor under concurrent load."""

    @pytest.mark.asyncio
    async def test_supervisor_handles_many_tasks(self):
        """P1: Should handle 100+ concurrent tasks."""
        from backend.utils.supervisor import Supervisor

        supervisor = Supervisor()

        async def quick_task(n):
            await asyncio.sleep(0.01)
            return n

        # Spawn 100 tasks
        tasks = [supervisor.spawn(quick_task(i)) for i in range(100)]

        assert supervisor.task_count() == 100, "Should track all 100 tasks"

        # Wait for all
        await asyncio.gather(*tasks, return_exceptions=True)

        await supervisor.shutdown()
        assert supervisor.task_count() == 0
