"""TaskManager Middleware - Request-scoped structured concurrency.

2026 Industrial-grade implementation that ensures all async tasks spawned
within a request are properly tracked and cleaned up.

Replaces fire-and-forget patterns with guaranteed task lifecycle management.
"""

import asyncio
from typing import Set

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response


class TaskManager:
    """Manages background tasks with guaranteed cleanup per request.
    
    Ensures no task leaks out of request scope - critical for:
    - Async test isolation
    - Resource leak prevention
    - Clean shutdown
    
    Usage:
        # In endpoint
        task_manager = request.state.task_manager
        task_manager.spawn(background_task())
    """
    
    def __init__(self):
        self._tasks: Set[asyncio.Task] = set()
    
    def spawn(self, coro) -> asyncio.Task:
        """Spawn a tracked background task.
        
        Args:
            coro: Coroutine to run as background task
            
        Returns:
            The created task (tracked for cleanup)
        """
        task = asyncio.create_task(coro)
        self._tasks.add(task)
        
        def cleanup(t: asyncio.Task) -> None:
            self._tasks.discard(t)
        
        task.add_done_callback(cleanup)
        return task
    
    async def cancel_all(self, timeout: float = 5.0) -> None:
        """Cancel all tracked tasks with timeout.
        
        Called automatically at end of request.
        """
        if not self._tasks:
            return
            
        tasks = list(self._tasks)
        for task in tasks:
            if not task.done():
                task.cancel()
        
        # Wait for tasks to complete (with timeout)
        try:
            await asyncio.wait_for(
                asyncio.gather(*tasks, return_exceptions=True),
                timeout=timeout
            )
        except asyncio.TimeoutError:
            pass  # Some tasks didn't cancel cleanly
        
        self._tasks.clear()


class TaskManagerMiddleware:
    """Middleware that provides request-scoped TaskManager.
    
    Ensures all background tasks spawned during a request
    are cancelled when the response is sent.
    
    2026 Industrial ASGI Implementation: Pure ASGI to avoid BaseHTTPMiddleware overhead and hangs.
    """
    def __init__(self, app):
        self.app = app
    
    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
            
        # Initialize TaskManager in scope state
        if "state" not in scope:
            scope["state"] = {}
        
        task_manager = TaskManager()
        scope["state"]["task_manager"] = task_manager
        
        try:
            await self.app(scope, receive, send)
        finally:
            # Always cleanup tasks, even if exception occurred or connection closed
            await task_manager.cancel_all()


def get_task_manager(request: Request) -> TaskManager:
    """Get the request-scoped TaskManager.
    
    Usage in endpoint:
        from fastapi import Depends
        
        @app.get("/")
        async def endpoint(task_manager: TaskManager = Depends(get_task_manager)):
            task_manager.spawn(background_task())
    """
    return request.state.task_manager
