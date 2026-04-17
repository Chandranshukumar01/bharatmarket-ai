import asyncio
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime, timezone
from apps.backend.domain.common.background_tasks import (
    ReliableBackgroundTaskManager, 
    BackgroundTaskConfig, 
    TaskPriority, 
    TaskStatus
)

@pytest.mark.asyncio
class TestBackgroundTaskManagerIndustrial:
    """Industrial unit tests for ReliableBackgroundTaskManager."""

    async def test_retry_logic_execution(self):
        """Verify that tasks retry the correct number of times before failing."""
        # 1. Setup DI mocks
        sleep_mock = AsyncMock()
        config = BackgroundTaskConfig(
            default_max_retries=2,
            default_retry_delay=1,
            sleep_fn=sleep_mock,
            test_mode=True
        )
        manager = ReliableBackgroundTaskManager(config)
        
        # 2. Define a failing coro factory
        fail_count = 0
        async def failing_coro():
            nonlocal fail_count
            fail_count += 1
            raise ValueError("Intentional Failure")
        
        # 3. Submit and wait
        task_id = await manager.submit("retry_test", failing_coro, max_retries=2)
        task = await manager.wait_for_task(task_id)
        
        # 4. Assertions
        assert task.status == TaskStatus.FAILED
        assert task.retry_count == 3 # 0, 1, 2 retries completed
        assert fail_count == 3  # 1 initial + 2 retries
        assert sleep_mock.call_count == 2

    async def test_task_prioritization_order(self):
        """Verify that HIGH priority tasks are processed before LOW."""
        manager = ReliableBackgroundTaskManager(BackgroundTaskConfig(test_mode=True))
        
        executed_order = []
        async def make_coro(name):
            executed_order.append(name)
        
        # Submit in jumbled order
        # We don't start the worker so we can inspect the queue
        await manager.submit("low", lambda: make_coro("low"), priority=TaskPriority.LOW)
        high_id = await manager.submit("high", lambda: make_coro("high"), priority=TaskPriority.HIGH)
        await manager.submit("med", lambda: make_coro("med"), priority=TaskPriority.MEDIUM)
        
        # Trigger 'test_mode' pump
        await manager.wait_for_task(high_id, timeout=0.1)
        
        # In PriorityQueue, LOWEST numeric value is HIGHEST priority
        # HIGH(1), MEDIUM(2), LOW(3)
        assert executed_order[0] == "high"

    async def test_graceful_stop_cancels_worker(self):
        """Verify that stop() cancels the worker and waits for active tasks."""
        manager = ReliableBackgroundTaskManager(BackgroundTaskConfig(stop_timeout_seconds=0.1))
        await manager.start()
        
        assert manager._running is True
        worker = manager._worker_task
        
        await manager.stop()
        
        assert manager._running is False
        assert worker.cancelled() or worker.done()

    async def test_malformed_queue_entry_handling(self):
        """Verify robustness against corrupted queue entries (Liar's Signal defense)."""
        manager = ReliableBackgroundTaskManager()
        manager._ensure_initialized()
        
        # Push a bad entry manually
        await manager.queue.put("corrupted_entry")
        
        # Start and stop (worker should log error but not crash)
        await manager.start()
        await asyncio.sleep(0.1)
        await manager.stop()
        
        # Should not have crashed the manager

    async def test_event_loop_mismatch_detection(self):
        """Verify detection of event loop changes (detects bad test isolation)."""
        manager = ReliableBackgroundTaskManager()
        
        # Initialize in one loop
        manager._ensure_initialized()
        
        # Mock a different loop
        with patch("asyncio.get_running_loop", return_value=MagicMock()):
            with pytest.raises(RuntimeError, match="Event loop changed"):
                manager._ensure_initialized()

    async def test_critical_failure_alert(self):
        """Verify that HIGH priority permanent failures trigger alerts."""
        alert_mock = AsyncMock()
        config = BackgroundTaskConfig(alert_fn=alert_mock, test_mode=True)
        manager = ReliableBackgroundTaskManager(config)
        
        async def failing_coro():
            raise RuntimeError("CRITICAL")
            
        task_id = await manager.submit("high_risk", failing_coro, priority=TaskPriority.HIGH, max_retries=0)
        await manager.wait_for_task(task_id)
        
        assert alert_mock.call_count == 1
        assert "CRITICAL" in alert_mock.call_args[0][0]
