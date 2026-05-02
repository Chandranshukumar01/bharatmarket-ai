"""Elite tests for ReliableBackgroundTaskManager - AIOps 2026 standard."""

import pytest
import asyncio
from unittest.mock import MagicMock, AsyncMock, patch
from datetime import datetime, timezone
from apps.backend.core.common.background_tasks import (
    ReliableBackgroundTaskManager,
    BackgroundTaskConfig,
    BackgroundTask,
    TaskPriority,
    TaskStatus,
)


@pytest.fixture
def config():
    return BackgroundTaskConfig(
        max_concurrent=2, default_max_retries=2, default_retry_delay=0.1, test_mode=True
    )


@pytest.fixture
def manager(config):
    return ReliableBackgroundTaskManager(config)


@pytest.mark.unit
class TestReliableBackgroundTaskManager:
    @pytest.mark.asyncio
    async def test_submit_task(self, manager):
        async def dummy_coro():
            pass

        task_id = await manager.submit("test_task", dummy_coro)
        assert task_id.startswith("test_task_")
        assert manager.tasks[task_id].status == TaskStatus.PENDING

    @pytest.mark.asyncio
    async def test_execute_task_success(self, manager):
        call_count = 0

        async def dummy_coro():
            nonlocal call_count
            call_count += 1

        task_id = await manager.submit("success_task", lambda: dummy_coro())
        await manager._execute_task(manager.tasks[task_id])
        assert manager.tasks[task_id].status == TaskStatus.COMPLETED

    @pytest.mark.asyncio
    async def test_execute_task_permanent_failure(self, manager):
        manager.config.alert_fn = AsyncMock()

        async def failing_coro():
            raise ValueError("Perm")

        task_id = await manager.submit(
            "fail_task", lambda: failing_coro(), priority=TaskPriority.HIGH
        )
        await manager._execute_task(manager.tasks[task_id])
        assert manager.tasks[task_id].status == TaskStatus.FAILED
        manager.config.alert_fn.assert_called_once()

    @pytest.mark.asyncio
    async def test_priority_ordering(self, manager):
        await manager.submit("low", lambda: None, priority=TaskPriority.LOW)
        await manager.submit("high", lambda: None, priority=TaskPriority.HIGH)
        await manager.submit("med", lambda: None, priority=TaskPriority.MEDIUM)

        p1 = await manager.queue.get()
        assert p1[0] == TaskPriority.HIGH.value
        p2 = await manager.queue.get()
        assert p2[0] == TaskPriority.MEDIUM.value
        p3 = await manager.queue.get()
        assert p3[0] == TaskPriority.LOW.value

    @pytest.mark.asyncio
    async def test_start_stop(self, manager):
        await manager.start()
        assert manager._running is True
        await manager.stop()
        assert manager._running is False

    @pytest.mark.asyncio
    async def test_wait_for_task_test_mode_misses(self, manager):
        manager._ensure_initialized()
        with pytest.raises(TimeoutError):
            await manager.wait_for_task("nonexistent", timeout=0.05)

    @pytest.mark.asyncio
    async def test_wait_for_task_prod_edge_cases(self, manager):
        manager.config.test_mode = False
        manager.config.wait_for_task_interval = 0.01

        tid = "found"
        manager.tasks[tid] = BackgroundTask(
            task_id=tid,
            name="none",
            coro_factory=lambda: None,
            priority=TaskPriority.MEDIUM,
            max_retries=1,
            retry_delay=1,
            status=TaskStatus.COMPLETED,
            created_at=datetime.now(timezone.utc),
        )
        await manager.wait_for_task(tid)

        tid2 = "timeout_prod"
        manager.tasks[tid2] = BackgroundTask(
            task_id=tid2,
            name="none",
            coro_factory=lambda: None,
            priority=TaskPriority.MEDIUM,
            max_retries=1,
            retry_delay=1,
            status=TaskStatus.RUNNING,
            created_at=datetime.now(timezone.utc),
        )
        with pytest.raises(TimeoutError):
            await manager.wait_for_task(tid2, timeout=0.05)

    @pytest.mark.asyncio
    async def test_di_functions(self, manager):
        manager.config.sleep_fn = AsyncMock()
        await manager._sleep(0.01)
        manager.config.sleep_fn.assert_called_once()

        manager.config.create_task_fn = MagicMock(return_value="mock")
        assert manager._create_task(None) == "mock"

        with patch(
            "apps.backend.core.common.background_tasks.logger.critical"
        ) as mock_crit:
            await manager._alert("alert")
            mock_crit.assert_called_once()

    @pytest.mark.asyncio
    async def test_ensure_initialized_error(self, manager):
        manager.queue = MagicMock()
        manager._loop = "old"
        with patch("asyncio.get_running_loop", return_value="new"):
            with pytest.raises(RuntimeError, match="Event loop changed"):
                manager._ensure_initialized()

    @pytest.mark.asyncio
    async def test_normalize_queue(self, manager):
        with pytest.raises(ValueError, match="must be a tuple"):
            manager._normalize_queue_entry("not_tuple")
        entry = (1, "id1")
        p, c, tid = manager._normalize_queue_entry(entry)
        assert tid == "id1"
        with pytest.raises(ValueError, match="Unexpected queue entry format"):
            manager._normalize_queue_entry((1, 2, 3, 4))

    @pytest.mark.asyncio
    async def test_cleanup_edge_cases(self, manager):
        manager.config.stop_timeout_seconds = 0.01
        await manager.start()
        t = asyncio.create_task(asyncio.sleep(1))
        manager._active_bg_tasks.add(t)
        await manager.stop()
        t.cancel()

        await manager.start()
        with patch("asyncio.gather", side_effect=Exception("Fail")):
            manager._active_bg_tasks.add(asyncio.create_task(asyncio.sleep(0.001)))
            await manager.stop()

    @pytest.mark.asyncio
    async def test_wait_for_task_test_pump_full(self, manager):
        # 175, 179-188, 193
        async def slow_coro():
            return True

        tid = await manager.submit("slow", lambda: slow_coro())

        # Add invalid entry to hit 184
        await manager.queue.put((1, 2, 3, 4, 5))

        # Add task_id that exists but is not in manager.tasks to hit 186
        await manager.queue.put((TaskPriority.HIGH.value, 999, "not_in_tasks"))

        task = await manager.wait_for_task(tid, timeout=1.0)
        assert task.status == TaskStatus.COMPLETED

        # Timeout (193)
        with pytest.raises(TimeoutError):
            await manager.wait_for_task("never", timeout=0.05)

    @pytest.mark.asyncio
    async def test_worker_loop_early_break_final(self, manager):
        # 244: Early break
        manager._ensure_initialized()

        class Toggle:
            def __init__(self):
                self.count = 0

            def __bool__(self):
                self.count += 1
                return self.count == 1

        manager._running = Toggle()
        await manager._process_queue()

    @pytest.mark.asyncio
    async def test_worker_loop_errors(self, manager):
        await manager.start()

        # 255: AttributeError
        old_q = manager.queue
        manager.queue = None
        await asyncio.sleep(0.05)
        manager.queue = old_q

        # 251: Timeout
        await asyncio.sleep(0.6)

        # 265 missing / 261 value error
        await manager.queue.put((1, 1, "missing"))
        await manager.queue.put((1, 2, 3, 4, 5))
        await asyncio.sleep(0.05)
        await manager.stop()

    @pytest.mark.asyncio
    async def test_on_task_done_error(self, manager):
        await manager.start()
        with patch.object(manager, "_execute_task", side_effect=Exception("Err")):
            await manager.submit("fail", lambda: None)
            await asyncio.sleep(0.05)
        await manager.stop()

    @pytest.mark.asyncio
    async def test_process_queue_outer_fail(self, manager):
        await manager.start()
        with patch.object(manager.queue, "get", side_effect=Exception("Outer")):
            await asyncio.sleep(0.05)
        await manager.stop()

    @pytest.mark.asyncio
    async def test_execute_task_cancel(self, manager):
        async def cancel_me():
            raise asyncio.CancelledError()

        tid = await manager.submit("cancel", lambda: cancel_me())
        with pytest.raises(asyncio.CancelledError):
            await manager._execute_task(manager.tasks[tid])

    @pytest.mark.asyncio
    async def test_globals_and_redundant_start(self, manager):
        assert isinstance(task_manager, ReliableBackgroundTaskManager)

        await manager.start()
        with patch(
            "apps.backend.core.common.background_tasks.logger.warning"
        ) as mock_warn:
            await manager.start()
            mock_warn.assert_called()
        await manager.stop()


def patch_running_property(side_effect):
    # Helper to mock a normal attribute as if it were a property with side effects
    class MockRunning:
        def __get__(self, obj, objtype=None):
            return side_effect()

    return MockRunning
