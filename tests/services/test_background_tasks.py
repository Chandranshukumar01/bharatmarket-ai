"""Unit tests for Reliable Background Task Manager."""

import pytest
import asyncio
from datetime import datetime, timezone
import uuid

from apps.backend.services.background_tasks import (
    ReliableBackgroundTaskManager,
    TaskPriority,
    TaskStatus
)


@pytest.mark.asyncio
async def test_start_stop():
    """Test start and stop functionality."""
    mgr = ReliableBackgroundTaskManager()
    mgr._test_mode = True
    assert not mgr._running
    
    await mgr.start()
    assert mgr._running
    assert mgr._worker_task is not None
    # Small sleep to ensure task loop starts
    await asyncio.sleep(0.05)
    assert not mgr._worker_task.done()
    
    await mgr.stop()
    assert not mgr._running
    assert mgr._worker_task.done()


@pytest.mark.asyncio
async def test_successful_task_execution():
    """Test executing a task successfully."""
    manager = ReliableBackgroundTaskManager(max_concurrent=2)
    manager._test_mode = True
    execution_flag = False
    
    async def fast_task():
        nonlocal execution_flag
        execution_flag = True
        return "done"
    
    # Act
    await manager.start()
    task_id = await manager.submit("test_task", lambda: fast_task())
    
    # Wait for completion
    await manager.wait_for_task(task_id)
    
    task = manager.tasks[task_id]
    assert task.status == TaskStatus.COMPLETED
    assert execution_flag
    assert task.completed_at is not None
    assert task.error is None
    
    await manager.stop()


@pytest.mark.asyncio
async def test_task_with_retries_fail_then_success():
    """Test a task that fails once then succeeds on retry."""
    manager = ReliableBackgroundTaskManager(max_concurrent=1)
    manager._test_mode = True
    attempts = 0
    
    async def flaky_task():
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise ValueError("First attempt fails")
        return "success"
    
    # Act
    await manager.start()
    task_id = await manager.submit(
        "flaky_task", 
        lambda: flaky_task(), 
        max_retries=2, 
        retry_delay=0.1
    )
    
    # Wait for completion (needs time for retry)
    await manager.wait_for_task(task_id)
    
    task = manager.tasks[task_id]
    assert task.status == TaskStatus.COMPLETED
    assert task.retry_count == 1  # 1 failure before success
    assert attempts == 2
    
    await manager.stop()


@pytest.mark.asyncio
async def test_task_permanent_failure():
    """Test a task that fails until max retries exceeded."""
    manager = ReliableBackgroundTaskManager(max_concurrent=1)
    manager._test_mode = True
    
    async def always_fails():
        raise RuntimeError("Definitive failure")
    
    # Act
    await manager.start()
    task_id = await manager.submit(
        "failing_task", 
        lambda: always_fails(), 
        max_retries=1, 
        retry_delay=0.1
    )
    
    # Wait for permanent failure
    await manager.wait_for_task(task_id)
    
    task = manager.tasks[task_id]
    assert task.status == TaskStatus.FAILED
    assert task.retry_count == 2  # 1 initial + 1 retry = 2 attempts
    assert task.error == "Definitive failure"
    
    await manager.stop()


@pytest.mark.asyncio
async def test_priority_queueing():
    """Test that priority is respected in the queue."""
    # We use max_concurrent=1 to ensure serial processing where priority matters
    manager = ReliableBackgroundTaskManager(max_concurrent=1)
    manager._test_mode = True
    execution_order = []
    
    async def task_fn(name):
        # Heavy task to block the single worker
        await asyncio.sleep(0.1)
        execution_order.append(name)
    
    # Act
    # 1. Submit a slow task to fill the worker
    await manager.submit("slow", lambda: task_fn("slow"), priority=TaskPriority.MEDIUM)
    
    # 2. Start it so it occupies the worker
    await manager.start()
    await asyncio.sleep(0.02) # Ensure 'slow' is popped
    
    # 3. Submit MEDIUM then HIGH then LOW while worker is busy
    await manager.submit("medium", lambda: task_fn("medium"), priority=TaskPriority.MEDIUM)
    await manager.submit("high", lambda: task_fn("high"), priority=TaskPriority.HIGH)
    task_id_low = await manager.submit("low", lambda: task_fn("low"), priority=TaskPriority.LOW)
    
    # Wait for all to finish, low is lowest priority and will finish last
    await manager.wait_for_task(task_id_low)
    await manager.stop()
    
    # Assert
    # First: HIGH priority tasks pop first. Then MEDIUM items pop stably ordered by logical submission logic.
    assert execution_order == ["high", "slow", "medium", "low"]


@pytest.mark.asyncio
async def test_high_priority_alert_logging(caplog):
    """Test that critical failures trigger special logging."""
    manager = ReliableBackgroundTaskManager(max_concurrent=1)
    manager._test_mode = True
    
    async def critical_fail():
        raise ValueError("Critical error")
        
    await manager.start()
    # High priority task
    task_id = await manager.submit(
        "critical_task", 
        lambda: critical_fail(), 
        priority=TaskPriority.HIGH, 
        max_retries=0
    )
    
    # Wait for failure
    await manager.wait_for_task(task_id)
    await manager.stop()
    
    # Check if 'CRITICAL' was logged
    assert any("CRITICAL" in record.message for record in caplog.records)
    assert any("critical_task" in record.message for record in caplog.records)
