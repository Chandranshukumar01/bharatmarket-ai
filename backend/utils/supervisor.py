"""Supervisor - Application-scoped structured concurrency for background tasks.

2026 Industrial-grade implementation providing a managed boundary for:
- Background jobs
- Cache cleanup (async_singleflight purge)
- Event consumers
- Long-running tasks

Unlike TaskGroup (which blocks until all tasks complete), Supervisor allows
fire-and-forget semantics WITH guaranteed cleanup on application shutdown.

Key difference from Phase 2:
- Phase 2: Global registry (tracks but doesn't enforce ownership)
- Phase 3: Supervisor is an owned resource with explicit lifecycle
"""

import asyncio
import logging
from typing import Set, Optional

logger = logging.getLogger(__name__)


class Supervisor:
    """Manages application-scoped background tasks with guaranteed cleanup.
    
    Provides the missing piece between:
    - TaskGroup (request-scoped, blocking)
    - Fire-and-forget (untracked, leaks)
    
    Usage:
        # Startup (lifespan)
        supervisor = Supervisor()
        
        # Spawn background work
        supervisor.spawn(background_job())
        
        # Shutdown (guaranteed cleanup)
        await supervisor.shutdown()
    """
    
    def __init__(self):
        self._tasks: Set[asyncio.Task] = set()
        self._shutdown: bool = False
    
    def spawn(self, coro, name: Optional[str] = None) -> asyncio.Task:
        """Spawn a background task with lifecycle ownership.
        
        Args:
            coro: Coroutine to run as background task
            name: Optional task name for debugging
            
        Returns:
            The created task (owned by this supervisor)
            
        Raises:
            RuntimeError: If supervisor is already shutting down
        """
        if self._shutdown:
            raise RuntimeError("Cannot spawn tasks during shutdown")
        
        task = asyncio.create_task(coro, name=name)
        self._tasks.add(task)
        
        def cleanup(t: asyncio.Task) -> None:
            self._tasks.discard(t)
            
            # Log exceptions for observability
            try:
                exc = t.exception()
                if exc and not isinstance(exc, asyncio.CancelledError):
                    logger.error(f"Task {t.get_name()} failed: {exc}")
            except asyncio.CancelledError:
                pass  # Expected during shutdown
        
        task.add_done_callback(cleanup)
        return task
    
    async def shutdown(self, timeout: float = 5.0) -> None:
        """Cancel all tasks and wait for cleanup.
        
        This is the critical difference from fire-and-forget:
        all tasks are guaranteed to be cancelled and awaited.
        
        Args:
            timeout: Maximum seconds to wait for task completion
        """
        self._shutdown = True
        
        if not self._tasks:
            return
        
        # Cancel all pending tasks
        pending = [t for t in self._tasks if not t.done()]
        for task in pending:
            task.cancel()
        
        # Wait for all tasks to complete (with timeout)
        if pending:
            try:
                await asyncio.wait_for(
                    asyncio.gather(*pending, return_exceptions=True),
                    timeout=timeout
                )
            except asyncio.TimeoutError:
                logger.warning(f"Supervisor shutdown timed out with {len(pending)} tasks")
        
        self._tasks.clear()
    
    def task_count(self) -> int:
        """Return number of active tasks (for monitoring)."""
        return len([t for t in self._tasks if not t.done()])
