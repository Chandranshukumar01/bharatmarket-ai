"""Tests for Supervisor - application-scoped structured concurrency."""

import asyncio
import pytest
from unittest.mock import patch


@pytest.mark.unit
@pytest.mark.real_sleep
class TestSupervisor:
    """Tests for Supervisor lifecycle and task management."""

    @pytest.mark.unit
    def test_supervisor_initialization(self):
        """Test supervisor initializes with empty task set."""
        from backend.utils.supervisor import Supervisor

        supervisor = Supervisor()

        assert supervisor._tasks == set()
        assert supervisor._shutdown is False
        assert supervisor.task_count() == 0

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_spawn_creates_task(self):
        """Test spawning a coroutine creates a tracked task."""
        from backend.utils.supervisor import Supervisor

        supervisor = Supervisor()

        async def dummy():
            await asyncio.sleep(0.01)

        task = supervisor.spawn(dummy())
        assert isinstance(task, asyncio.Task)
        assert supervisor.task_count() == 1

        await task
        await asyncio.sleep(0.01)  # let cleanup callback run
        assert supervisor.task_count() == 0

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_spawn_with_name(self):
        """Test spawning a task with an explicit name."""
        from backend.utils.supervisor import Supervisor

        supervisor = Supervisor()

        async def dummy():
            await asyncio.sleep(0.01)

        task = supervisor.spawn(dummy(), name="test-task")
        assert task.get_name() == "test-task"
        await task
        await asyncio.sleep(0.01)

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_spawn_after_shutdown_raises(self):
        """Test that spawning after shutdown raises RuntimeError."""
        from backend.utils.supervisor import Supervisor

        supervisor = Supervisor()
        await supervisor.shutdown()

        with pytest.raises(RuntimeError, match="shutdown"):
            supervisor.spawn(asyncio.sleep(1))

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_shutdown_cancels_pending(self):
        """Test shutdown cancels all pending tasks."""
        from backend.utils.supervisor import Supervisor

        supervisor = Supervisor()

        async def long_running():
            await asyncio.sleep(100)

        task = supervisor.spawn(long_running())
        assert supervisor.task_count() == 1

        await supervisor.shutdown(timeout=1.0)
        assert supervisor.task_count() == 0
        assert task.cancelled()

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_shutdown_empty_is_noop(self):
        """Test shutdown with no tasks is a no-op."""
        from backend.utils.supervisor import Supervisor

        supervisor = Supervisor()
        await supervisor.shutdown()
        assert supervisor._shutdown is True

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_task_exception_logged(self):
        """Test that task exceptions are logged."""
        from backend.utils.supervisor import Supervisor

        supervisor = Supervisor()

        async def failing():
            raise ValueError("boom")

        with patch("backend.utils.supervisor.logger") as mock_logger:
            task = supervisor.spawn(failing())
            await asyncio.sleep(0.05)  # let task fail and callback run

            mock_logger.error.assert_called()

        await supervisor.shutdown()

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_multiple_tasks_tracked(self):
        """Test multiple concurrent tasks are all tracked."""
        from backend.utils.supervisor import Supervisor

        supervisor = Supervisor()

        async def work():
            await asyncio.sleep(0.5)

        for _ in range(5):
            supervisor.spawn(work())

        assert supervisor.task_count() == 5

        await supervisor.shutdown(timeout=1.0)
        assert supervisor.task_count() == 0

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_completed_tasks_auto_discard(self):
        """Test completed tasks are automatically removed from the set."""
        from backend.utils.supervisor import Supervisor

        supervisor = Supervisor()

        async def quick():
            return 42

        supervisor.spawn(quick())
        await asyncio.sleep(0.05)

        assert supervisor.task_count() == 0
        await supervisor.shutdown()
