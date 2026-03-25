import pytest
from datetime import datetime, timezone

from backend.services.background_tasks import (
    BackgroundTask,
    ReliableBackgroundTaskManager,
    TaskPriority,
    TaskStatus,
)


@pytest.mark.asyncio
async def test_legacy_and_modern_queue_entries_complete():
    """Legacy (priority, task_id) and modern (priority, counter, task_id) entries both run."""
    manager = ReliableBackgroundTaskManager(max_concurrent=1)
    manager._test_mode = True
    results = []

    async def legacy_work():
        results.append("legacy")
        return "legacy"

    async def modern_work():
        results.append("modern")
        return "modern"

    await manager.start()

    legacy_id = "legacy_entry_01"
    manager.tasks[legacy_id] = BackgroundTask(
        task_id=legacy_id,
        name="legacy",
        coro_factory=lambda: legacy_work(),
        priority=TaskPriority.MEDIUM,
        max_retries=0,
        retry_delay=0,
        status=TaskStatus.PENDING,
        created_at=datetime.now(timezone.utc),
    )
    await manager.queue.put((TaskPriority.MEDIUM.value, legacy_id))
    await manager.wait_for_task(legacy_id)

    modern_id = "modern_entry_01"
    manager.tasks[modern_id] = BackgroundTask(
        task_id=modern_id,
        name="modern",
        coro_factory=lambda: modern_work(),
        priority=TaskPriority.MEDIUM,
        max_retries=0,
        retry_delay=0,
        status=TaskStatus.PENDING,
        created_at=datetime.now(timezone.utc),
    )
    await manager.queue.put((TaskPriority.MEDIUM.value, 1, modern_id))
    await manager.wait_for_task(modern_id)

    await manager.stop()

    assert results == ["legacy", "modern"]
    assert manager.tasks[legacy_id].status == TaskStatus.COMPLETED
    assert manager.tasks[modern_id].status == TaskStatus.COMPLETED


@pytest.mark.asyncio
async def test_normalize_queue_entry_rejects_bad_lengths():
    manager = ReliableBackgroundTaskManager()
    manager._test_mode = True
    await manager.start()

    with pytest.raises(ValueError):
        manager._normalize_queue_entry((1,))

    with pytest.raises(ValueError):
        manager._normalize_queue_entry((1, 2, 3, 4))

    await manager.stop()
