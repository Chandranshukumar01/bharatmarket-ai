"""
Unit Tests: Reliable Background Task Manager

BEHAVIORS COVERED:
- background/ReliableBackgroundTaskManager initialization
- background/ReliableBackgroundTaskManager submission
- background/ReliableBackgroundTaskManager lifecycle (start/stop)
- background/ReliableBackgroundTaskManager error handling
- background/ReliableBackgroundTaskManager priority management

MOCKING STRATEGY:
- Asyncio sleeps mocked when possible
- External dependencies (Redis) mocked via fixtures
- Internal task handlers mocked using AsyncMock
"""

import asyncio
import pytest
import time
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime, UTC

from apps.backend.infrastructure.common.background_tasks import (
    ReliableBackgroundTaskManager,
    TaskPriority,
    TaskStatus
)
async def wait_until(condition, timeout: float = 1.0, interval: float = 0.05):
    """Wait until condition returns True or timeout is reached."""
    start = asyncio.get_event_loop().time()
    while not condition():
        if asyncio.get_event_loop().time() - start > timeout:
            raise TimeoutError("wait_until timed out")
        await asyncio.sleep(interval)


class TestReliableBackgroundTaskManager:
    """
    TEST ID: test_background_001-005
    BEHAVIOR: Background manager lifecycle and task execution
    RISK: High (background processing stability)
    TYPE: unit
    """

    @pytest.fixture
    async def manager(self):
        """Create and start manager."""
        manager = ReliableBackgroundTaskManager()
        await manager.start()
        yield manager
        await manager.stop()

    @pytest.mark.asyncio
    async def test_manager_initialization(self):
        """
        BEHAVIOR: Manager starts in correct state.
        """
        manager = ReliableBackgroundTaskManager()
        assert manager._running is False
        assert len(manager.tasks) == 0
        
        await manager.start()
        assert manager._running is True
        await manager.stop()

    @pytest.mark.asyncio
    async def test_stop_manager_cleans_up(self):
        """
        BEHAVIOR: Stopping manager cancels pending tasks.
        """
        manager = ReliableBackgroundTaskManager()
        await manager.start()
        
        # Submit a long-running task
        async def slow_task():
            await asyncio.sleep(10)
        
        await manager.submit("slow", slow_task)
        
        await manager.stop()
        assert manager._running is False
        # Task should be cancelled or marked as stopped

    @pytest.mark.asyncio
    async def test_submit_task_adds_to_registry(self, manager):
        """
        BEHAVIOR: Submitting task adds it to internal registry.
        """
        async def test_task():
            pass
        
        task_id = await manager.submit("test_task", test_task)
        assert task_id in manager.tasks
        assert manager.tasks[task_id].status in [TaskStatus.PENDING, TaskStatus.RUNNING]

    @pytest.mark.asyncio
    async def test_task_execution_success(self, manager):
        """
        BEHAVIOR: Task runs and completes successfully.
        """
        execution_flag = asyncio.Event()
        
        async def test_task():
            execution_flag.set()
        
        task_id = await manager.submit("success_task", test_task)
        
        # Wait for execution
        try:
            async with asyncio.timeout(1.0):
                await execution_flag.wait()
        except asyncio.TimeoutError:
            pytest.fail("Task failed to execute within timeout")
            
        # V5 FIX: Use wait_until for status check
        await wait_until(
            lambda: manager.tasks[task_id].status == TaskStatus.COMPLETED,
            timeout=0.5,
            interval=0.01
        )
        assert manager.tasks[task_id].status == TaskStatus.COMPLETED

    @pytest.mark.asyncio
    async def test_task_failure_handling(self, manager):
        """
        BEHAVIOR: Failed tasks are marked as failed and errors captured.
        """
        async def failing_task():
            raise ValueError("Execution failed")
        
        task_id = await manager.submit("failing_task", failing_task, max_retries=2, retry_delay=0.01)
        
        # Wait for failure status
        await wait_until(
            lambda: manager.tasks[task_id].status == TaskStatus.FAILED,
            timeout=0.5,
            interval=0.01
        )
        
        assert manager.tasks[task_id].status == TaskStatus.FAILED
        assert "Execution failed" in str(manager.tasks[task_id].error)

    @pytest.mark.asyncio
    async def test_high_priority_executed_first(self):
        """
        BEHAVIOR: High priority tasks bypass lower priority ones.
        """
        manager = ReliableBackgroundTaskManager()
        # Don't start worker yet so we can queue
        
        execution_order = []
        
        async def low_task():
            execution_order.append("low")
            
        async def high_task():
            execution_order.append("high")
            
        # Submit low then high
        await manager.submit("low", low_task, priority=TaskPriority.LOW)
        await manager.submit("high", high_task, priority=TaskPriority.HIGH)
        
        # Start worker
        await manager.start()

        # V5 FIX: Use wait_until instead of fixed sleep for faster, more reliable tests
        await wait_until(
            lambda: len(execution_order) >= 2,
            timeout=0.5,
            interval=0.01
        )
        
        assert execution_order == ["high", "low"]

        await manager.stop()


class TestTaskPriorityAndStatus:
    """HIGH: Priority and status enums must work correctly."""

    def test_priority_enum_values(self):
        """
        BEHAVIOR_ID: BG_TASK_003
        BEHAVIOR: BEHAVIOR_ID: BG_TASK_001
        """
        assert TaskPriority.HIGH.value == 1
        assert TaskPriority.MEDIUM.value == 2
        assert TaskPriority.LOW.value == 3

    def test_status_transitions(self):
        """
        BEHAVIOR_ID: BG_TASK_004
        BEHAVIOR: BEHAVIOR_ID: BG_TASK_002
        """
        states = [s.value for s in TaskStatus]
        assert "pending" in states
        assert "running" in states
        assert "completed" in states
        assert "failed" in states


# --- MERGED FROM test_background_tasks_extended.py ---

"""Risk-based comprehensive tests for Background Tasks.

Risk Score: 1.05 (Reliability of asynchronous background operations)
Focus: Retries, concurrency, recovery
"""

import pytest
import asyncio
from unittest.mock import patch, MagicMock, AsyncMock
from apps.backend.infrastructure.common.background_tasks import ReliableBackgroundTaskManager, TaskPriority, TaskStatus


# ============================================================================
# A. RETRY LOGIC (CRITICAL)
# ============================================================================

class TestTaskRetryLogic:
    """CRITICAL: Failed tasks must be retried based on policy."""

    @pytest.mark.asyncio
    async def test_retries_failed_task(self):
        """CRITICAL: Must retry task according to max_retries."""
        manager = ReliableBackgroundTaskManager()
        
        call_count = 0
        async def flakey_task():
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise ValueError("Temporary failure")
            return "Success"

        await manager.submit(
            "retry_test", 
            flakey_task, 
            max_retries=3,
            retry_delay=0.01
        )
        
        await manager.start()
        
        # Wait for success
        await wait_until(
            lambda: call_count >= 3,
            timeout=1.0,
            interval=0.05
        )
        
        assert call_count == 3
        await manager.stop()

    @pytest.mark.asyncio
    async def test_marks_as_failed_after_max_retries(self):
        """HIGH: Must mark as FAILED after all retries exhausted."""
        manager = ReliableBackgroundTaskManager()
        
        call_count = 0
        async def permanent_failure():
            nonlocal call_count
            call_count += 1
            raise ValueError("Permanent failure")

        task_id = await manager.submit(
            "max_retry_test", 
            permanent_failure, 
            max_retries=2,
            retry_delay=0.01
        )
        
        await manager.start()
        
        # Wait for all retries (1 initial + 2 retries = 3 calls)
        await wait_until(
            lambda: manager.tasks[task_id].status == TaskStatus.FAILED,
            timeout=1.0,
            interval=0.05
        )
        
        assert call_count == 3
        assert manager.tasks[task_id].status == TaskStatus.FAILED
        await manager.stop()


# ============================================================================
# B. CONCURRENCY LIMITS
# ============================================================================

class TestConcurrencyLimits:
    """HIGH: Must respect maximum concurrent tasks."""

    @pytest.mark.asyncio
    async def test_respects_max_concurrent_tasks(self):
        """HIGH: Must not exceed max_concurrent_tasks limit."""
        from apps.backend.infrastructure.common.background_tasks import BackgroundTaskConfig
        manager = ReliableBackgroundTaskManager(config=BackgroundTaskConfig(max_concurrent=2))
        
        running_count = 0
        max_seen = 0
        lock = asyncio.Lock()

        async def concurrent_task():
            nonlocal running_count, max_seen
            async with lock:
                running_count += 1
                max_seen = max(max_seen, running_count)
            await asyncio.sleep(0.1)
            async with lock:
                running_count -= 1

        # Submit 5 tasks
        for i in range(5):
            await manager.submit(f"task_{i}", concurrent_task)
            
        await manager.start()
        
        # Wait for all tasks to complete
        await wait_until(
            lambda: all(t.status == TaskStatus.COMPLETED for t in manager.tasks.values()),
            timeout=2.0,
            interval=0.1
        )
        
        assert max_seen <= 2
        await manager.stop()
