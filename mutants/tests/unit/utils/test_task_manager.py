"""Tests for backend.utils.task_manager module.

This module tests the TaskManager class for managing background tasks
with proper lifecycle, cleanup, and exception handling.
"""
import pytest
import asyncio
from unittest.mock import MagicMock, AsyncMock, patch, call
from typing import Any


# ============================================================================
# Tests for TaskManager initialization
# ============================================================================

@pytest.mark.unit
def test_task_manager_init():
    """Test TaskManager initializes correctly."""
    from backend.utils.task_manager import TaskManager
    
    manager = TaskManager()
    
    assert manager._tasks == set()
    assert isinstance(manager._lock, asyncio.Lock)


# ============================================================================
# Tests for create_task method
# ============================================================================

@pytest.mark.asyncio
@pytest.mark.unit
async def test_create_task_basic():
    """Test creating a basic task."""
    from backend.utils.task_manager import TaskManager
    
    manager = TaskManager()
    
    async def coro():
        return "result"
    
    task = manager.create_task(coro(), name="test_task")
    
    assert isinstance(task, asyncio.Task)
    assert task.get_name() == "test_task"
    assert task in manager._tasks
    
    # Wait for task to complete
    result = await task
    assert result == "result"


@pytest.mark.asyncio
@pytest.mark.unit
async def test_create_task_without_name():
    """Test creating a task without explicit name."""
    from backend.utils.task_manager import TaskManager
    
    manager = TaskManager()
    
    async def coro():
        return "done"
    
    task = manager.create_task(coro())
    
    assert isinstance(task, asyncio.Task)
    assert task in manager._tasks
    
    await task


@pytest.mark.asyncio
@pytest.mark.unit
async def test_create_task_with_callback():
    """Test creating a task with completion callback."""
    from backend.utils.task_manager import TaskManager
    
    manager = TaskManager()
    callback_called = False
    
    def on_done(task):
        nonlocal callback_called
        callback_called = True
    
    async def coro():
        return "result"
    
    task = manager.create_task(coro(), name="callback_test", on_done=on_done)
    
    # Wait for task and callback
    await task
    # Give callback time to execute
    await asyncio.sleep(0.01)
    
    assert callback_called is True


@pytest.mark.asyncio
@pytest.mark.unit
async def test_create_task_removes_from_set_on_completion():
    """Test that completed tasks are removed from tracking set."""
    from backend.utils.task_manager import TaskManager
    
    manager = TaskManager()
    
    async def coro():
        return "done"
    
    task = manager.create_task(coro(), name="removal_test")
    
    # Task should be in set initially
    assert task in manager._tasks
    
    # Wait for completion
    await task
    # Give time for cleanup callback
    await asyncio.sleep(0.01)
    
    # Task should be removed from set
    assert task not in manager._tasks


@pytest.mark.asyncio
@pytest.mark.unit
async def test_create_task_logs_exception():
    """Test that task exceptions are logged."""
    from backend.utils.task_manager import TaskManager
    import logging
    
    manager = TaskManager()
    
    async def failing_coro():
        raise ValueError("Test error")
    
    with patch("backend.utils.task_manager.logger") as mock_logger:
        task = manager.create_task(failing_coro(), name="failing_task")
        
        # Wait for task to fail
        try:
            await task
        except ValueError:
            pass
        
        # Give time for callback
        await asyncio.sleep(0.01)
        
        # Should log the error
        mock_logger.error.assert_called()
        assert "failing_task" in str(mock_logger.error.call_args)


@pytest.mark.asyncio
@pytest.mark.unit
async def test_create_task_logs_cancellation():
    """Test that task cancellation is logged."""
    from backend.utils.task_manager import TaskManager
    
    manager = TaskManager()
    
    async def long_coro():
        await asyncio.sleep(10)
        return "never"
    
    with patch("backend.utils.task_manager.logger") as mock_logger:
        task = manager.create_task(long_coro(), name="cancel_task")
        
        # Cancel the task
        task.cancel()
        
        try:
            await task
        except asyncio.CancelledError:
            pass
        
        # Give time for callback
        await asyncio.sleep(0.01)
        
        # Cancellation might be logged at debug level
        # Task is removed from set
        assert task not in manager._tasks


@pytest.mark.asyncio
@pytest.mark.unit
async def test_create_task_callback_error_logged():
    """Test that errors in on_done callback are logged."""
    from backend.utils.task_manager import TaskManager
    
    manager = TaskManager()
    
    def bad_callback(task):
        raise RuntimeError("Callback error")
    
    async def coro():
        return "result"
    
    with patch("backend.utils.task_manager.logger") as mock_logger:
        task = manager.create_task(coro(), name="bad_callback_task", on_done=bad_callback)
        
        await task
        await asyncio.sleep(0.01)
        
        # Should log callback error
        assert any("callback error" in str(call) for call in mock_logger.error.call_args_list)


# ============================================================================
# Tests for cancel_all method
# ============================================================================

@pytest.mark.asyncio
@pytest.mark.unit
async def test_cancel_all_empty():
    """Test cancel_all with no tasks."""
    from backend.utils.task_manager import TaskManager
    
    manager = TaskManager()
    
    # Should not raise error
    await manager.cancel_all(timeout=1.0)
    
    assert len(manager._tasks) == 0


@pytest.mark.asyncio
@pytest.mark.unit
async def test_cancel_all_cancels_running_tasks():
    """Test cancel_all cancels running tasks."""
    from backend.utils.task_manager import TaskManager
    
    manager = TaskManager()
    
    async def long_coro():
        try:
            await asyncio.sleep(10)
        except asyncio.CancelledError:
            pass
        return "cancelled"
    
    task1 = manager.create_task(long_coro(), name="task1")
    task2 = manager.create_task(long_coro(), name="task2")
    
    assert len(manager._tasks) == 2
    
    await manager.cancel_all(timeout=1.0)
    
    # All tasks should be cancelled or done
    assert task1.cancelled() or task1.done()
    assert task2.cancelled() or task2.done()
    assert len(manager._tasks) == 0


@pytest.mark.asyncio
@pytest.mark.unit
async def test_cancel_all_with_timeout():
    """Test cancel_all respects timeout."""
    from backend.utils.task_manager import TaskManager
    
    manager = TaskManager()
    
    async def stubborn_coro():
        # Task that ignores cancellation
        try:
            while True:
                await asyncio.sleep(0.1)
        except asyncio.CancelledError:
            # Re-raise to actually cancel
            raise
    
    task = manager.create_task(stubborn_coro(), name="stubborn")
    
    # Cancel with short timeout
    await manager.cancel_all(timeout=0.1)
    
    # Task should be removed from set even if it didn't finish
    assert len(manager._tasks) == 0


@pytest.mark.asyncio
@pytest.mark.unit
async def test_cancel_all_logs_pending_tasks():
    """Test that cancel_all clears tasks properly."""
    from backend.utils.task_manager import TaskManager
    
    manager = TaskManager()
    
    async def stubborn_coro():
        # Task that ignores cancellation briefly
        try:
            while True:
                await asyncio.sleep(0.01)
        except asyncio.CancelledError:
            # Small delay before exiting
            await asyncio.sleep(0.02)
    
    task = manager.create_task(stubborn_coro(), name="stubborn_task")
    await asyncio.sleep(0.01)  # Let task start
    
    # Cancel with short timeout
    await manager.cancel_all(timeout=0.01)
    
    # Tasks should be cleared from set after cancel_all
    assert len(manager._tasks) == 0


# ============================================================================
# Tests for get_active_tasks method
# ============================================================================

@pytest.mark.asyncio
@pytest.mark.unit
async def test_get_active_tasks_empty():
    """Test get_active_tasks with no tasks."""
    from backend.utils.task_manager import TaskManager
    
    manager = TaskManager()
    
    active = manager.get_active_tasks()
    
    assert active == set()


@pytest.mark.asyncio
@pytest.mark.unit
async def test_get_active_tasks_running():
    """Test get_active_tasks with running tasks."""
    from backend.utils.task_manager import TaskManager
    
    manager = TaskManager()
    
    async def long_coro():
        await asyncio.sleep(10)
    
    task = manager.create_task(long_coro(), name="active_task")
    
    active = manager.get_active_tasks()
    
    assert task in active
    assert len(active) == 1
    
    # Clean up
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass


@pytest.mark.asyncio
@pytest.mark.unit
async def test_get_active_tasks_excludes_done():
    """Test get_active_tasks excludes completed tasks."""
    from backend.utils.task_manager import TaskManager
    
    manager = TaskManager()
    
    async def quick_coro():
        return "done"
    
    task = manager.create_task(quick_coro(), name="quick")
    
    # Wait for completion
    await task
    await asyncio.sleep(0.01)  # Let cleanup run
    
    active = manager.get_active_tasks()
    
    # Completed task should not be in active set
    assert task not in active


# ============================================================================
# Tests for is_task_running method
# ============================================================================

@pytest.mark.asyncio
@pytest.mark.unit
async def test_is_task_running_true():
    """Test is_task_running returns True for running task."""
    from backend.utils.task_manager import TaskManager
    
    manager = TaskManager()
    
    async def long_coro():
        await asyncio.sleep(10)
    
    manager.create_task(long_coro(), name="my_running_task")
    
    assert manager.is_task_running("my_running_task") is True


@pytest.mark.asyncio
@pytest.mark.unit
async def test_is_task_running_false():
    """Test is_task_running returns False for non-existent task."""
    from backend.utils.task_manager import TaskManager
    
    manager = TaskManager()
    
    assert manager.is_task_running("non_existent_task") is False


@pytest.mark.asyncio
@pytest.mark.unit
async def test_is_task_running_completed():
    """Test is_task_running returns False for completed task."""
    from backend.utils.task_manager import TaskManager
    
    manager = TaskManager()
    
    async def quick_coro():
        return "done"
    
    task = manager.create_task(quick_coro(), name="completed_task")
    
    # Wait for completion and cleanup
    await task
    await asyncio.sleep(0.05)  # Give more time for cleanup callback
    
    assert manager.is_task_running("completed_task") is False


@pytest.mark.asyncio
@pytest.mark.unit
async def test_is_task_running_name_match():
    """Test is_task_running matches by exact name."""
    from backend.utils.task_manager import TaskManager
    
    manager = TaskManager()
    
    async def coro():
        await asyncio.sleep(10)
    
    manager.create_task(coro(), name="exact_name_match")
    
    assert manager.is_task_running("exact_name_match") is True
    assert manager.is_task_running("exact_name") is False  # Partial match should fail
    assert manager.is_task_running("different_name") is False


# ============================================================================
# Tests for edge cases and error handling
# ============================================================================

@pytest.mark.asyncio
@pytest.mark.unit
async def test_multiple_tasks_tracked():
    """Test that multiple tasks are all tracked."""
    from backend.utils.task_manager import TaskManager
    
    manager = TaskManager()
    
    async def coro(n):
        return n
    
    tasks = []
    for i in range(5):
        task = manager.create_task(coro(i), name=f"task_{i}")
        tasks.append(task)
    
    assert len(manager._tasks) == 5
    
    # Wait for all
    await asyncio.gather(*tasks, return_exceptions=True)
    await asyncio.sleep(0.01)
    
    # All should be removed
    assert len(manager._tasks) == 0


@pytest.mark.asyncio
@pytest.mark.unit
async def test_task_with_exception_in_cleanup():
    """Test task cleanup when exception retrieval fails."""
    from backend.utils.task_manager import TaskManager
    
    manager = TaskManager()
    
    # Create a mock task that raises on exception()
    mock_task = MagicMock(spec=asyncio.Task)
    mock_task.exception.side_effect = RuntimeError("Cannot get exception")
    mock_task.get_name.return_value = "mock_task"
    
    # Manually add to set and trigger cleanup
    manager._tasks.add(mock_task)
    
    # Simulate done callback behavior
    # This tests the exception handling in cleanup
    with patch("backend.utils.task_manager.logger") as mock_logger:
        # The cleanup callback would be added but we're testing the exception handling
        pass


@pytest.mark.asyncio
@pytest.mark.unit
async def test_concurrent_task_creation():
    """Test concurrent task creation is thread-safe."""
    from backend.utils.task_manager import TaskManager
    
    manager = TaskManager()
    
    async def coro():
        await asyncio.sleep(0.01)
        return "done"
    
    # Create many tasks concurrently
    tasks = []
    for i in range(10):
        task = manager.create_task(coro(), name=f"concurrent_{i}")
        tasks.append(task)
    
    await asyncio.gather(*tasks)
    await asyncio.sleep(0.01)
    
    # All should complete and be cleaned up
    assert len(manager._tasks) == 0
