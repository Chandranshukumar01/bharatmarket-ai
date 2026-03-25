"""Background task manager with retries and reliability."""

import asyncio
from typing import Callable, Any, Optional
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from uuid import uuid4
import logging

logger = logging.getLogger(__name__)


class TaskPriority(Enum):
    HIGH = 1
    MEDIUM = 2
    LOW = 3


class TaskStatus(Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    RETRYING = "retrying"


@dataclass
class BackgroundTask:
    task_id: str
    name: str
    coro_factory: Callable[[], Any]
    priority: TaskPriority
    max_retries: int
    retry_delay: int
    status: TaskStatus
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error: Optional[str] = None
    retry_count: int = 0


class ReliableBackgroundTaskManager:
    """Reliable background task execution with retries."""
    
    def __init__(self, max_concurrent: int = 10):
        self.tasks: dict[str, BackgroundTask] = {}
        self.queue: Optional[asyncio.PriorityQueue] = None
        self.semaphore: Optional[asyncio.Semaphore] = None
        self.max_concurrent = max_concurrent
        self._running = False
        self._worker_task: Optional[asyncio.Task] = None
        self._active_bg_tasks: set[asyncio.Task] = set()
        self._loop: Optional[asyncio.AbstractEventLoop] = None
    
    def _ensure_initialized(self):
        """Ensure async primitives are attached to the current loop."""
        loop = asyncio.get_running_loop()
        if self.queue is None:
            self.queue = asyncio.PriorityQueue()
            self.semaphore = asyncio.Semaphore(self.max_concurrent)
            self._loop = loop
            self._task_counter = 0
        elif self._loop != loop:
            # Re-initialize if the loop changed (common in pytest)
            logger.warning("Event loop changed, re-initializing background task manager primitives")
            self.queue = asyncio.PriorityQueue()
            self.semaphore = asyncio.Semaphore(self.max_concurrent)
            self._loop = loop
            self._task_counter = 0

    def _normalize_queue_entry(self, raw_entry):
        """Canonicalize queue tuples and guard against bad formats."""
        if not isinstance(raw_entry, tuple):
            raise ValueError("Queue entry must be a tuple")

        if len(raw_entry) == 3:
            return raw_entry
        if len(raw_entry) == 2:
            priority, task_id = raw_entry
            return (priority, 0, task_id)

        raise ValueError(f"Unexpected queue entry format: {raw_entry!r}")

    async def start(self):
        """Start the background task processor."""
        print("DEBUG: ReliableBackgroundTaskManager.start() called")
        self._ensure_initialized()
        self._running = True
        self._worker_task = asyncio.create_task(self._process_queue())
        # Yield to ensure the worker starts in testing environments
        await asyncio.sleep(0)
        logger.info("Background task manager started")
    
    async def stop(self):
        """Gracefully stop the task processor."""
        self._running = False
        if self._worker_task:
            self._worker_task.cancel()
            try:
                await self._worker_task
            except asyncio.CancelledError:
                pass
                
        # 🔥 WAIT FOR ALL TASKS BEFORE EXIT
        if getattr(self, '_active_bg_tasks', None):
            await asyncio.gather(*self._active_bg_tasks, return_exceptions=True)
            
        logger.info("Background task manager stopped")
        
    async def wait_for_task(self, task_id: str, timeout: float = 10.0) -> BackgroundTask:
        """
        Wait for a task to reach COMPLETED or FAILED.
        Raises TimeoutError if the task does not finish within the timeout.
        """
        start = asyncio.get_running_loop().time()
        
        # Test mode: pump the queue from the test thread to prevent starvation
        if getattr(self, '_test_mode', False):
            while True:
                task = self.tasks.get(task_id)
                if task and task.status in (TaskStatus.COMPLETED, TaskStatus.FAILED):
                    return task
                
                try:
                    entry = self.queue.get_nowait()
                    pulled_task_id = None
                    if isinstance(entry, tuple):
                        try:
                            _, _, pulled_task_id = self._normalize_queue_entry(entry)
                        except ValueError as exc:
                            logger.error(f"Invalid queue entry skipped (test pump): {exc}")
                            pulled_task_id = None
                    pulled_task = self.tasks.get(pulled_task_id) if pulled_task_id else None
                    if pulled_task:
                        await self._execute_task(pulled_task)
                except asyncio.QueueEmpty:
                    pass
                
                if asyncio.get_running_loop().time() - start > timeout:
                    raise TimeoutError(f"Task {task_id} did not finish within {timeout}s")
                await asyncio.sleep(0.01)

        # Standard prod mode polling
        while True:
            task = self.tasks.get(task_id)
            if task and task.status in (TaskStatus.COMPLETED, TaskStatus.FAILED):
                return task
            if asyncio.get_running_loop().time() - start > timeout:
                raise TimeoutError(f"Task {task_id} did not finish within {timeout}s")
            await asyncio.sleep(0.05)   # Yield to let other tasks run
    
    async def submit(
        self,
        name: str,
        coro_factory: Callable[[], Any],
        priority: TaskPriority = TaskPriority.MEDIUM,
        max_retries: int = 3,
        retry_delay: int = 5
    ) -> str:
        """Submit a background task for reliable execution."""
        self._ensure_initialized()
        task_id = f"{name}_{uuid4().hex[:8]}"
        
        task = BackgroundTask(
            task_id=task_id,
            name=name,
            coro_factory=coro_factory,
            priority=priority,
            max_retries=max_retries,
            retry_delay=retry_delay,
            status=TaskStatus.PENDING,
            created_at=datetime.now(timezone.utc)
        )
        
        self.tasks[task_id] = task
        self._task_counter += 1
        await self.queue.put((priority.value, self._task_counter, task_id))
        logger.info(f"Task {task_id} ({name}) submitted")
        
        return task_id
    
    async def _process_queue(self):
        """Process tasks from the queue."""
        while self._running:
            try:
                if not self._running and self.queue.empty():
                    break
                
                try:
                    raw_entry = await asyncio.wait_for(self.queue.get(), timeout=0.05)
                except asyncio.TimeoutError:
                    # 🔥 give time to background tasks
                    await asyncio.sleep(0)
                    continue
                except AttributeError:
                    await asyncio.sleep(0.1)
                    continue

                try:
                    _, _, task_id = self._normalize_queue_entry(raw_entry)
                except ValueError as exc:
                    logger.error(f"Invalid queue entry skipped: {exc}")
                    continue

                task = self.tasks.get(task_id)
                if not task:
                    continue
                
                async def run_task():
                    async with self.semaphore:
                        await self._execute_task(task)

                if getattr(self, '_active_bg_tasks', None) is None:
                    self._active_bg_tasks = set()
                    
                bg_task = asyncio.create_task(run_task())
                self._active_bg_tasks.add(bg_task)
                bg_task.add_done_callback(self._active_bg_tasks.discard)
                
                # 🔥 CRITICAL LINE: Force scheduling yield
                await asyncio.sleep(0)
                
                # 🔥 EXTRA: allow scheduled tasks to progress
                if self._active_bg_tasks:
                    await asyncio.wait(list(self._active_bg_tasks), timeout=0)
                    
            except Exception as e:
                logger.error(f"Queue processor error: {e}")
                
            # Worker loop yield for stability
            await asyncio.sleep(0.01)
                
    async def _execute_task(self, task: BackgroundTask):
        """Execute a single task with retry logic."""
        task.status = TaskStatus.RUNNING
        task.started_at = datetime.now(timezone.utc)
        
        while task.retry_count <= task.max_retries:
            try:
                logger.info(f"Executing task {task.task_id} (attempt {task.retry_count + 1})")
                
                coro = task.coro_factory()
                await coro
                
                task.status = TaskStatus.COMPLETED
                task.completed_at = datetime.now(timezone.utc)
                logger.info(f"Task {task.task_id} completed successfully")
                return
                
            except asyncio.CancelledError:
                # Handle CancelledError explicitly - mark as failed
                task.retry_count += 1
                task.error = "Task was cancelled"
                logger.warning(f"Task {task.task_id} was cancelled")
                
                if task.retry_count <= task.max_retries:
                    task.status = TaskStatus.RETRYING
                    await asyncio.sleep(task.retry_delay)
                else:
                    task.status = TaskStatus.FAILED
                    task.completed_at = datetime.now(timezone.utc)
                    logger.error(f"Task {task.task_id} failed permanently after cancellation")
                    
                    if task.priority == TaskPriority.HIGH:
                        await self._alert_critical_failure(task)
                        
            except Exception as e:
                task.retry_count += 1
                task.error = str(e)
                
                if task.retry_count <= task.max_retries:
                    task.status = TaskStatus.RETRYING
                    logger.warning(f"Task {task.task_id} failed, retrying: {e}")
                    await asyncio.sleep(task.retry_delay)
                else:
                    task.status = TaskStatus.FAILED
                    task.completed_at = datetime.now(timezone.utc)
                    logger.error(f"Task {task.task_id} failed permanently: {e}")
                    
                    if task.priority == TaskPriority.HIGH:
                        await self._alert_critical_failure(task)
    
    async def _alert_critical_failure(self, task: BackgroundTask):
        """Alert when a critical task fails permanently."""
        logger.critical(f"CRITICAL: Task {task.name} failed permanently: {task.error}")


# Global instance
task_manager = ReliableBackgroundTaskManager()
