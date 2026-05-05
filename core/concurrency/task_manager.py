"""
Structured Concurrency Task Manager

The ONLY authorized way to create background tasks in this codebase.

RULE: Any asyncio.create_task() outside this file = ARCHITECTURE VIOLATION
SOURCE: memory/ARCHITECTURE_RULES.json async_rules.structured_concurrency
"""

import asyncio
import logging
from collections.abc import Callable

logger = logging.getLogger(__name__)


class TaskManager:
    """
    Managed task execution with lifecycle tracking.

    Prevents orphan tasks by:
    1. Tracking all created tasks
    2. Auto-cleanup on completion
    3. Bulk cancellation on shutdown
    """

    def __init__(self):
        self._tasks: set[asyncio.Task] = set()
        self._running = False

    def create(
        self,
        coro,
        name: str | None = None,
        on_complete: Callable | None = None,
        on_error: Callable | None = None,
    ) -> asyncio.Task:
        """
        Create a managed background task.

        Args:
            coro: Coroutine to execute
            name: Task name for debugging
            on_complete: Callback(task) when task completes successfully
            on_error: Callback(task, exception) when task fails

        Returns:
            asyncio.Task: The created task (already tracked)
        """
        task = asyncio.create_task(coro, name=name)
        self._tasks.add(task)

        def _cleanup(t: asyncio.Task):
            self._tasks.discard(t)

            if t.done() and not t.cancelled():
                exc = t.exception()
                if exc:
                    logger.error(f"Task '{name}' failed: {exc}")
                    if on_error:
                        try:
                            on_error(t, exc)
                        except Exception:
                            pass
                else:
                    if on_complete:
                        try:
                            on_complete(t)
                        except Exception:
                            pass

        task.add_done_callback(_cleanup)
        return task

    async def cancel_all(self, wait: bool = True):
        """Cancel all tracked tasks."""
        for task in list(self._tasks):
            if not task.done():
                task.cancel()

        if wait and self._tasks:
            await asyncio.gather(*self._tasks, return_exceptions=True)

    def get_active_tasks(self) -> set[asyncio.Task]:
        """Return currently tracked non-completed tasks."""
        return {t for t in self._tasks if not t.done()}

    @property
    def task_count(self) -> int:
        return len(self._tasks)


# Global instance for application-wide task management
_task_manager: TaskManager | None = None


def get_task_manager() -> TaskManager:
    """Get or create global TaskManager instance."""
    global _task_manager
    if _task_manager is None:
        _task_manager = TaskManager()
    return _task_manager


class TaskGroupContext:
    """
    Wrapper around asyncio.TaskGroup for structured concurrency.

    Use when you need to run multiple tasks concurrently and wait for all.
    """

    def __init__(self):
        self._tg: asyncio.TaskGroup | None = None

    async def __aenter__(self):
        self._tg = asyncio.TaskGroup()
        return await self._tg.__aenter__()

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        return await self._tg.__aexit__(exc_type, exc_val, exc_tb)


# Convenience function for fire-and-forget with tracking
def spawn_task(coro, name: str | None = None) -> asyncio.Task:
    """
    Spawn a background task with automatic lifecycle management.

    This is the ONLY authorized way to create fire-and-forget tasks.
    """
    return get_task_manager().create(coro, name=name)
