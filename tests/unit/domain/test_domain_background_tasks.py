"""Tests for background_tasks.py (backend/domain/common/background_tasks.py).

Background task manager with retries and reliability.
"""
import pytest
from datetime import datetime, timezone
from unittest.mock import MagicMock, AsyncMock, AsyncMock

from backend.domain.common.background_tasks import (
    TaskPriority,
    TaskStatus,
    BackgroundTaskConfig,
    BackgroundTask,
)


@pytest.mark.unit
def test_task_priority_enum():
    """Test TaskPriority enum values."""
    assert TaskPriority.HIGH.value == 1
    assert TaskPriority.MEDIUM.value == 2
    assert TaskPriority.LOW.value == 3


@pytest.mark.unit
def test_task_status_enum():
    """Test TaskStatus enum values."""
    assert TaskStatus.PENDING.value == "pending"
    assert TaskStatus.RUNNING.value == "running"
    assert TaskStatus.COMPLETED.value == "completed"
    assert TaskStatus.FAILED.value == "failed"
    assert TaskStatus.RETRYING.value == "retrying"


@pytest.mark.unit
def test_background_task_config_defaults():
    """Test BackgroundTaskConfig default values."""
    config = BackgroundTaskConfig()
    
    assert config.max_concurrent == 10
    assert config.default_max_retries == 3
    assert config.default_retry_delay == 5
    assert config.stop_timeout_seconds == 30.0
    assert config.test_mode is False


@pytest.mark.unit
def test_background_task_config_custom():
    """Test BackgroundTaskConfig with custom values."""
    config = BackgroundTaskConfig(
        max_concurrent=20,
        default_max_retries=5,
        test_mode=True
    )
    
    assert config.max_concurrent == 20
    assert config.default_max_retries == 5
    assert config.test_mode is True


@pytest.mark.unit
def test_background_task_creation():
    """Test BackgroundTask creation."""
    async def dummy_coro():
        return "done"
    
    task = BackgroundTask(
        task_id="task-123",
        name="test_task",
        coro_factory=dummy_coro,
        priority=TaskPriority.HIGH,
        max_retries=3,
        retry_delay=5,
        status=TaskStatus.PENDING,
        created_at=datetime.now(timezone.utc)
    )
    
    assert task.task_id == "task-123"
    assert task.name == "test_task"
    assert task.priority == TaskPriority.HIGH
    assert task.status == TaskStatus.PENDING


@pytest.mark.unit
def test_background_task_with_optional_fields():
    """Test BackgroundTask with optional datetime fields."""
    async def dummy_coro():
        return "done"
    
    now = datetime.now(timezone.utc)
    task = BackgroundTask(
        task_id="task-456",
        name="test_task",
        coro_factory=dummy_coro,
        priority=TaskPriority.MEDIUM,
        max_retries=3,
        retry_delay=5,
        status=TaskStatus.RUNNING,
        created_at=now,
        started_at=now,
        completed_at=now
    )
    
    assert task.started_at == now
    assert task.completed_at == now
