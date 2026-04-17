"""2026 Structured Concurrency: Background Task Manager.

Replaces untracked asyncio.create_task() with lifecycle-managed tasks.
Ensures all background tasks are tracked, cancellable, and exceptions are logged.
"""
import asyncio
import logging
from typing import Set, Optional, Callable, Any

logger = logging.getLogger(__name__)


class TaskManager:
    """Manages background tasks with proper lifecycle and cleanup.
    
    # 2026 Structured Concurrency: Background Task Manager.
#
# Replaces untracked asyncio.create_task() with lifecycle-managed tasks.
# Ensures all background tasks are tracked, cancellable, and exceptions are logged.
#
# Usage:
#   from backend.utils.task_manager import TaskManager
#   from fastapi import Request
#   
#   # Access via FastAPI state (dependency injection):
#   task_manager = request.app.state.task_manager
#   task = task_manager.create_task(coro, name="my_task")
#
# Note: Global singleton removed - use dependency injection for proper lifecycle management.    """
    
    def __init__(self):
        self._tasks: Set[asyncio.Task] = set()
        self._lock = asyncio.Lock()
    
    def create_task(
        self,
        coro,
        name: Optional[str] = None,
        on_done: Optional[Callable[[asyncio.Task], Any]] = None
    ) -> asyncio.Task:
        """Create a tracked background task.
        
        Args:
            coro: Coroutine to run as task
            name: Task name for debugging
            on_done: Optional callback when task completes
            
        Returns:
            The created asyncio.Task
        """
        task = asyncio.create_task(coro, name=name)
        self._tasks.add(task)
        
        def cleanup(t):
            self._tasks.discard(t)
            
            # Log exceptions
            try:
                exc = t.exception()
                if exc:
                    logger.error(f"Task {t.get_name()} failed: {exc}")
            except asyncio.CancelledError:
                logger.debug(f"Task {t.get_name()} was cancelled")
                raise  # 2026 FIX: Must re-raise CancelledError to propagate cancellation
            except Exception as e:
                logger.error(f"Task {t.get_name()} cleanup error: {e}")
            
            # Call user callback
            if on_done:
                try:
                    on_done(t)
                except Exception as e:
                    logger.error(f"Task cleanup callback error: {e}")
        
        task.add_done_callback(cleanup)
        return task
    
    async def cancel_all(self, timeout: float = 5.0):
        """Cancel all tracked tasks with timeout.
        
        Args:
            timeout: Seconds to wait for tasks to cancel
        """
        if not self._tasks:
            return
            
        # Request cancellation for all running tasks
        for task in list(self._tasks):
            if not task.done():
                task.cancel()
        
        # Wait for completion with timeout
        done, pending = await asyncio.wait(
            self._tasks,
            timeout=timeout,
            return_when=asyncio.ALL_COMPLETED
        )
        
        # Log any tasks that didn't cancel in time
        for task in pending:
            logger.warning(f"Task {task.get_name()} did not cancel in time")
        
        self._tasks.clear()
    
    def get_active_tasks(self) -> Set[asyncio.Task]:
        """Get currently running tasks."""
        return {t for t in self._tasks if not t.done()}
    
    def is_task_running(self, name: str) -> bool:
        """Check if a task with given name is currently running."""
        return any(
            t.get_name() == name and not t.done()
            for t in self._tasks
        )


# Note: No global singleton - use FastAPI app.state.task_manager via dependency injection
