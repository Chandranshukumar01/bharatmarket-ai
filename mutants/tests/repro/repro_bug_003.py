import asyncio
import logging
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from backend.services.background_tasks import (
    ReliableBackgroundTaskManager,
    TaskPriority,
    TaskStatus,
)

# Configure logging to see the background error
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)


async def flaky_task():
    """A task that fails once then succeeds."""
    if not hasattr(flaky_task, "call_count"):
        flaky_task.call_count = 0

    flaky_task.call_count += 1
    logger.debug(f"Executing flaky_task: attempt {flaky_task.call_count}")

    if flaky_task.call_count == 1:
        raise Exception("First attempt fails intentionally")
    return "success"


async def main():
    manager = ReliableBackgroundTaskManager(max_concurrent=1)
    await manager.start()

    print("\n--- Starting Repro for BUG-003 ---")

    task_id = await manager.submit(
        name="flaky_test",
        coro_factory=lambda: flaky_task(),
        priority=TaskPriority.MEDIUM,
        max_retries=2,
        retry_delay=1,  # 1 second delay
    )

    # Wait for the task to finish (should take ~1.2s total)
    # We wait 5s to be safe and observe the hang if it happens
    timeout = 5
    start_time = asyncio.get_running_loop().time()

    while (asyncio.get_running_loop().time() - start_time) < timeout:
        task = manager.tasks.get(task_id)
        if task and task.status == TaskStatus.COMPLETED:
            print(
                f"SUCCESS: Task reached COMPLETED in {asyncio.get_running_loop().time() - start_time:.2f}s"
            )
            break
        await asyncio.sleep(0.5)
    else:
        task = manager.tasks.get(task_id)
        print(
            f"FAILURE: Repro Toggled. Task status remains: {task.status if task else 'not found'}"
        )
        if task and task.error:
            print(f"Last Error: {task.error}")

    await manager.stop()
    print("--- Repro Finished ---\n")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
