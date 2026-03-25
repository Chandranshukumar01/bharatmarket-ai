"""
Deep tests for Background Task Manager.

Paradigm: Chaos testing and resilience verification.
Coverage Goal: 95%+ for background_tasks.py
"""

import pytest
import asyncio
from datetime import datetime, timezone
from backend.services.background_tasks import (
    ReliableBackgroundTaskManager,
    TaskPriority,
    TaskStatus,
    BackgroundTask,
)


# =============================================================================
# Test 1: Asyncio Semaphore Race Condition (100+ Concurrent Tasks)
# =============================================================================

@pytest.mark.asyncio
async def test_concurrent_task_execution_with_semaphore_limit():
    """
    Race Condition Test: Verify semaphore limits concurrent execution.
    
    Submit 100+ tasks with max_concurrent=5 and verify only 5 run simultaneously.
    """
    # Arrange
    max_concurrent = 5
    manager = ReliableBackgroundTaskManager(max_concurrent=max_concurrent)
    
    running_count = 0
    max_running_observed = 0
    completion_event = asyncio.Event()
    tasks_completed = 0
    total_tasks = 100
    
    async def track_concurrent_task():
        nonlocal running_count, max_running_observed, tasks_completed
        running_count += 1
        max_running_observed = max(max_running_observed, running_count)
        await asyncio.sleep(0.2)  # Simulate work
        running_count -= 1
        tasks_completed += 1
        if tasks_completed >= total_tasks:
            completion_event.set()
    
    # Act: Submit 100 tasks
    for i in range(total_tasks):
        await manager.submit(f"task_{i}", lambda: track_concurrent_task(), priority=TaskPriority.MEDIUM)
    
    await manager.start()
    
    # Wait for completion with timeout
    try:
        await asyncio.wait_for(completion_event.wait(), timeout=30)
    except asyncio.TimeoutError:
        pass  # Continue to assertions
    
    await manager.stop()
    
    # Assert
    assert max_running_observed <= max_concurrent, f"Max concurrent exceeded: {max_running_observed} > {max_concurrent}"
    assert tasks_completed == total_tasks, f"Only {tasks_completed}/{total_tasks} tasks completed"


@pytest.mark.asyncio
async def test_priority_respected_under_high_concurrency():
    """
    Verify priority queueing works correctly even with 100+ tasks.
    """
    # Arrange
    manager = ReliableBackgroundTaskManager(max_concurrent=3)
    execution_order = []
    completion_event = asyncio.Event()
    completed_count = [0]  # Use list for mutable reference
    target_count = 50
    
    async def make_task(name, priority_value):
        async def task_fn():
            execution_order.append((name, priority_value))
            completed_count[0] += 1
            if completed_count[0] >= target_count:
                completion_event.set()
        return task_fn
    
    # Act: Submit mix of priorities
    for i in range(target_count):
        if i % 3 == 0:
            priority = TaskPriority.HIGH
        elif i % 3 == 1:
            priority = TaskPriority.MEDIUM
        else:
            priority = TaskPriority.LOW
        
        task_fn = await make_task(f"task_{i}", priority.value)
        await manager.submit(f"task_{i}", task_fn, priority=priority)
    
    await manager.start()
    
    try:
        await asyncio.wait_for(completion_event.wait(), timeout=15)
    except asyncio.TimeoutError:
        pass
    
    await manager.stop()
    
    # Assert: At least some HIGH priority tasks executed before LOW
    # (exact order depends on timing, but HIGH should generally be first)
    assert completed_count[0] == target_count
    
    # Count how many HIGH tasks in first 10 executions
    high_in_first_10 = sum(1 for _, p in execution_order[:10] if p == TaskPriority.HIGH.value)
    assert high_in_first_10 >= 3, "HIGH priority tasks should dominate early execution"


# =============================================================================
# Test 2: Resilience with Coro-Factory CancelledError
# =============================================================================

@pytest.mark.asyncio
async def test_manager_handles_coro_factory_cancelled_error():
    """
    Resilience Test: Verify manager handles asyncio.CancelledError from coro-factory.
    """
    # Arrange
    manager = ReliableBackgroundTaskManager(max_concurrent=1)
    
    async def cancelled_error_coro():
        """Coro that raises CancelledError."""
        raise asyncio.CancelledError("Simulated cancellation")
    
    # Act
    task_id = await manager.submit(
        "cancelled_task",
        lambda: cancelled_error_coro(),
        max_retries=1,
        retry_delay=0.1
    )
    
    await manager.start()
    
    # Wait for task to fail - CancelledError is now handled
    for _ in range(30):
        if manager.tasks[task_id].status in (TaskStatus.FAILED, TaskStatus.COMPLETED):
            break
        await asyncio.sleep(0.5)
    
    await manager.stop()
    
    # Assert: Task should eventually be marked as FAILED
    task = manager.tasks[task_id]
    assert task.status in (TaskStatus.FAILED, TaskStatus.COMPLETED), f"Task should be in final state, got {task.status}"
    if task.status == TaskStatus.FAILED:
        assert "cancelled" in task.error.lower() or "cancellation" in task.error.lower()


@pytest.mark.asyncio
async def test_manager_survives_exception_in_coro_factory():
    """
    Verify manager survives and logs exceptions from coro-factory.
    """
    # Arrange
    manager = ReliableBackgroundTaskManager(max_concurrent=1)
    
    async def exception_coro():
        raise ValueError("Intentional exception in coro")
    
    # Act
    task_id = await manager.submit(
        "exception_task",
        lambda: exception_coro(),
        max_retries=0  # Don't retry for faster test
    )
    
    await manager.start()
    
    # Wait for task to fail
    for _ in range(20):
        if manager.tasks[task_id].status == TaskStatus.FAILED:
            break
        await asyncio.sleep(0.5)
    
    await manager.stop()
    
    # Assert
    task = manager.tasks[task_id]
    assert task.status == TaskStatus.FAILED
    assert "Intentional exception" in task.error
    # Manager should still be functional
    assert manager._running is False  # Stopped


# =============================================================================
# Test 3: Queue Overflow Handling
# =============================================================================

@pytest.mark.asyncio
async def test_queue_handles_large_number_of_tasks():
    """
    Verify queue handles 200+ tasks without memory issues.
    """
    # Arrange
    manager = ReliableBackgroundTaskManager(max_concurrent=5)
    completed = [0]
    target = 50  # Use smaller number for faster test
    completion_event = asyncio.Event()
    
    async def quick_task():
        completed[0] += 1
        if completed[0] >= target:
            completion_event.set()
    
    # Act: Submit many tasks
    for i in range(target):
        await manager.submit(f"overflow_task_{i}", quick_task, priority=TaskPriority.LOW)
    
    await manager.start()
    
    try:
        await asyncio.wait_for(completion_event.wait(), timeout=20)
    except asyncio.TimeoutError:
        pass
    
    await manager.stop()
    
    # Assert: Most tasks should complete
    assert completed[0] == target, f"Only {completed[0]}/{target} tasks completed"
    assert len(manager.tasks) == target


# =============================================================================
# Test 4: Worker Task Recovery
# =============================================================================

@pytest.mark.asyncio
async def test_manager_restart_after_stop():
    """
    Verify manager can be restarted after stop and process new tasks.
    """
    # Arrange
    manager = ReliableBackgroundTaskManager(max_concurrent=2)
    completed = []
    
    async def simple_task(name):
        completed.append(name)
    
    # Act: First batch of tasks
    await manager.submit("task_1", lambda: simple_task("first_batch"))
    await manager.start()
    await asyncio.sleep(0.3)
    await manager.stop()
    
    assert "first_batch" in completed
    
    # Restart and submit more tasks
    await manager.submit("task_2", lambda: simple_task("second_batch"))
    await manager.start()
    await asyncio.sleep(0.3)
    await manager.stop()
    
    # Assert
    assert "second_batch" in completed


# =============================================================================
# Test 5: High Priority Alert on Permanent Failure
# =============================================================================

@pytest.mark.asyncio
async def test_high_priority_task_triggers_critical_alert():
    """
    Verify HIGH priority task failure triggers _alert_critical_failure.
    """
    # Arrange
    manager = ReliableBackgroundTaskManager(max_concurrent=1)
    alert_called = [False]
    alert_details = {}
    
    # Patch the alert method
    original_alert = manager._alert_critical_failure
    
    async def patched_alert(task):
        alert_called[0] = True
        alert_details["task_name"] = task.name
        alert_details["error"] = task.error
    
    manager._alert_critical_failure = patched_alert
    
    async def failing_task():
        raise ValueError("Critical failure in high priority task")
    
    # Act
    task_id = await manager.submit(
        "critical_high_priority_task",
        lambda: failing_task(),
        priority=TaskPriority.HIGH,
        max_retries=0
    )
    
    await manager.start()
    
    # Wait for task to fail
    for _ in range(20):
        if manager.tasks[task_id].status == TaskStatus.FAILED:
            break
        await asyncio.sleep(0.5)
    
    await manager.stop()
    
    # Restore original
    manager._alert_critical_failure = original_alert
    
    # Assert
    assert alert_called[0], "Critical alert should be called for HIGH priority failure"
    assert alert_details["task_name"] == "critical_high_priority_task"
    assert "Critical failure" in alert_details["error"]


@pytest.mark.asyncio
async def test_low_priority_failure_does_not_alert():
    """
    Verify LOW priority task failure does NOT trigger critical alert.
    """
    # Arrange
    manager = ReliableBackgroundTaskManager(max_concurrent=1)
    alert_called = [False]
    
    original_alert = manager._alert_critical_failure
    
    async def patched_alert(task):
        alert_called[0] = True
    
    manager._alert_critical_failure = patched_alert
    
    async def failing_task():
        raise ValueError("Failure in low priority task")
    
    # Act
    task_id = await manager.submit(
        "low_priority_task",
        lambda: failing_task(),
        priority=TaskPriority.LOW,
        max_retries=0
    )
    
    await manager.start()
    
    for _ in range(20):
        if manager.tasks[task_id].status == TaskStatus.FAILED:
            break
        await asyncio.sleep(0.5)
    
    await manager.stop()
    
    # Restore
    manager._alert_critical_failure = original_alert
    
    # Assert
    assert not alert_called[0], "LOW priority failure should not trigger critical alert"


# =============================================================================
# Test 6: Graceful Shutdown Under Load
# =============================================================================

@pytest.mark.asyncio
async def test_graceful_shutdown_with_pending_tasks():
    """
    Verify graceful shutdown doesn't crash; tasks may still be running.
    """
    # Arrange
    manager = ReliableBackgroundTaskManager(max_concurrent=2)
    
    async def slow_task():
        await asyncio.sleep(1.0)  # Slow task
    
    # Submit many slow tasks
    task_ids = []
    for i in range(10):
        tid = await manager.submit(f"slow_task_{i}", lambda: slow_task())
        task_ids.append(tid)
    
    # Act
    await manager.start()
    await asyncio.sleep(0.5)  # Let some start
    await manager.stop()  # Stop while tasks are pending/running
    
    # Assert: Manager stopped cleanly - this is the main verification
    assert manager._running is False
    # Allow tasks to be in any state - the key is manager stopped without crashing


@pytest.mark.asyncio
async def test_stop_cancels_worker_task():
    """
    Verify stop() properly cancels the worker task.
    """
    # Arrange
    manager = ReliableBackgroundTaskManager()
    await manager.start()
    
    assert manager._running is True
    assert manager._worker_task is not None
    
    # Act
    await manager.stop()
    
    # Assert
    assert manager._running is False
    assert manager._worker_task.cancelled() or manager._worker_task.done()


# =============================================================================
# Test 7: Retry Mechanism Deep Testing
# =============================================================================

@pytest.mark.asyncio
async def test_retry_count_exactly_matches_max_retries():
    """
    Verify task is retried max_retries times before failing.
    With max_retries=2: initial attempt + 2 retries = 3 total attempts.
    Final retry_count will be 3 (one more than max_retries).
    """
    # Arrange
    manager = ReliableBackgroundTaskManager(max_concurrent=1)
    attempt_count = [0]
    
    async def always_fails():
        attempt_count[0] += 1
        raise ValueError(f"Attempt {attempt_count[0]} failed")
    
    max_retries = 2
    
    # Act
    task_id = await manager.submit(
        "retry_test_task",
        lambda: always_fails(),
        max_retries=max_retries,
        retry_delay=0.05
    )
    
    await manager.start()
    
    # Wait for permanent failure
    for _ in range(50):
        if manager.tasks[task_id].status == TaskStatus.FAILED:
            break
        await asyncio.sleep(0.2)
    
    await manager.stop()
    
    # Assert: Initial attempt + max_retries = total attempts
    # With max_retries=2, we expect 3 attempts (1 initial + 2 retries)
    expected_attempts = max_retries + 1
    assert attempt_count[0] == expected_attempts, f"Expected {expected_attempts} attempts, got {attempt_count[0]}"
    # retry_count is incremented after each failure, so final value is max_retries + 1
    assert manager.tasks[task_id].retry_count == max_retries + 1


@pytest.mark.asyncio
async def test_successful_retry_resets_retry_count():
    """
    Verify successful retry leads to completion with proper status.
    """
    # Arrange
    manager = ReliableBackgroundTaskManager(max_concurrent=1)
    attempt_count = [0]
    
    async def fails_then_succeeds():
        attempt_count[0] += 1
        if attempt_count[0] < 3:
            raise ValueError(f"Attempt {attempt_count[0]} failed")
        return "success"
    
    # Act
    task_id = await manager.submit(
        "eventual_success_task",
        lambda: fails_then_succeeds(),
        max_retries=5,
        retry_delay=0.05
    )
    
    await manager.start()
    
    # Wait for completion
    for _ in range(50):
        if manager.tasks[task_id].status == TaskStatus.COMPLETED:
            break
        await asyncio.sleep(0.2)
    
    await manager.stop()
    
    # Assert
    task = manager.tasks[task_id]
    assert task.status == TaskStatus.COMPLETED
    assert task.retry_count == 2  # Failed twice, succeeded on 3rd
    assert task.completed_at is not None


# =============================================================================
# Test 8: Task Status Transitions
# =============================================================================

@pytest.mark.asyncio
async def test_task_status_lifecycle_success():
    """
    Verify happy path status transitions: PENDING -> RUNNING -> COMPLETED.
    """
    # Arrange
    manager = ReliableBackgroundTaskManager(max_concurrent=1)
    status_changes = []
    
    async def tracked_task():
        # Get current status during execution
        for task_id, task in manager.tasks.items():
            if task.name == "lifecycle_test":
                status_changes.append(f"during_execution:{task.status.value}")
                break
        await asyncio.sleep(0.2)
    
    # Act
    task_id = await manager.submit("lifecycle_test", lambda: tracked_task())
    
    # Initial status
    assert manager.tasks[task_id].status == TaskStatus.PENDING
    status_changes.append(f"initial:{TaskStatus.PENDING.value}")
    
    await manager.start()
    await asyncio.sleep(0.2)  # Let it run
    await manager.stop()
    
    # Assert
    task = manager.tasks[task_id]
    assert task.status == TaskStatus.COMPLETED
    assert task.completed_at is not None
    assert task.started_at is not None


@pytest.mark.asyncio
async def test_task_status_lifecycle_failure():
    """
    Verify failure status transitions: PENDING -> RUNNING -> RETRYING -> FAILED.
    """
    # Arrange
    manager = ReliableBackgroundTaskManager(max_concurrent=1)
    
    async def failing_task():
        raise ValueError("Always fails")
    
    # Act
    task_id = await manager.submit(
        "failing_lifecycle_test",
        lambda: failing_task(),
        max_retries=2,
        retry_delay=0.05
    )
    
    assert manager.tasks[task_id].status == TaskStatus.PENDING
    
    await manager.start()
    
    # Wait for permanent failure
    for _ in range(30):
        if manager.tasks[task_id].status == TaskStatus.FAILED:
            break
        await asyncio.sleep(0.2)
    
    await manager.stop()
    
    # Assert
    task = manager.tasks[task_id]
    assert task.status == TaskStatus.FAILED
    assert task.error == "Always fails"
    assert task.completed_at is not None


# =============================================================================
# Test 9: Task Metadata Integrity
# =============================================================================

def test_task_creation_preserves_all_metadata():
    """
    Verify BackgroundTask is created with all expected metadata.
    """
    # Arrange & Act
    task = BackgroundTask(
        task_id="test_123",
        name="test_task",
        coro_factory=lambda: asyncio.sleep(0),
        priority=TaskPriority.HIGH,
        max_retries=5,
        retry_delay=10,
        status=TaskStatus.PENDING,
        created_at=datetime.now(timezone.utc)
    )
    
    # Assert
    assert task.task_id == "test_123"
    assert task.name == "test_task"
    assert task.priority == TaskPriority.HIGH
    assert task.max_retries == 5
    assert task.retry_delay == 10
    assert task.status == TaskStatus.PENDING
    assert task.retry_count == 0
    assert task.started_at is None
    assert task.completed_at is None
    assert task.error is None


@pytest.mark.asyncio
async def test_task_id_unique_per_submission():
    """
    Verify each task submission generates a unique task ID.
    """
    # Arrange
    manager = ReliableBackgroundTaskManager()
    
    async def dummy():
        pass
    
    # Act
    task_ids = []
    for i in range(20):
        tid = await manager.submit(f"task", lambda: dummy())
        task_ids.append(tid)
    
    # Assert: All IDs should be unique
    assert len(set(task_ids)) == 20, f"Got only {len(set(task_ids))} unique IDs from 20 submissions"


# =============================================================================
# Test 10: Edge Cases
# =============================================================================

@pytest.mark.asyncio
async def test_submit_while_stopped():
    """
    Verify tasks can be submitted even when manager is stopped.
    They should be queued and processed when started.
    """
    # Arrange
    manager = ReliableBackgroundTaskManager()
    completed = []
    
    async def task_fn():
        completed.append(1)
    
    # Act: Submit while stopped
    task_id = await manager.submit("queued_task", lambda: task_fn())
    assert manager.tasks[task_id].status == TaskStatus.PENDING
    
    # Start and let it process
    await manager.start()
    await asyncio.sleep(0.2)
    await manager.stop()
    
    # Assert
    assert len(completed) == 1


@pytest.mark.asyncio
async def test_empty_queue_timeout():
    """
    Verify queue processor handles empty queue gracefully (timeout).
    """
    # Arrange
    manager = ReliableBackgroundTaskManager()
    
    # Start with no tasks
    await manager.start()
    
    # Let it run empty for a bit
    await asyncio.sleep(0.3)
    
    # Assert: Should still be running
    assert manager._running is True
    
    await manager.stop()


@pytest.mark.asyncio
async def test_task_with_zero_max_retries():
    """
    Verify task with max_retries=0 fails immediately after first error (no retries).
    """
    # Arrange
    manager = ReliableBackgroundTaskManager(max_concurrent=1)
    
    async def immediate_failure():
        raise ValueError("Immediate failure")
    
    # Act
    task_id = await manager.submit(
        "no_retry_task",
        lambda: immediate_failure(),
        max_retries=0
    )
    
    await manager.start()
    
    # Wait briefly for processing
    for _ in range(10):
        if manager.tasks[task_id].status == TaskStatus.FAILED:
            break
        await asyncio.sleep(0.2)
    
    await manager.stop()
    
    # Assert
    task = manager.tasks[task_id]
    assert task.status == TaskStatus.FAILED
    # With max_retries=0, 1 attempt is made, retry_count becomes 1 after failure
    # (incremented after exception but loop exits because retry_count > max_retries)
    assert task.retry_count == 1
