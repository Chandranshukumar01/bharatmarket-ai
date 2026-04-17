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
from typing import Annotated
from typing import Callable
from typing import ClassVar

MutantDict = Annotated[dict[str, Callable], "Mutant"] # type: ignore


def _mutmut_trampoline(orig, mutants, call_args, call_kwargs, self_arg = None): # type: ignore
    """Forward call to original or mutated function, depending on the environment"""
    import os # type: ignore
    mutant_under_test = os.environ['MUTANT_UNDER_TEST'] # type: ignore
    if mutant_under_test == 'fail': # type: ignore
        from mutmut.__main__ import MutmutProgrammaticFailException # type: ignore
        raise MutmutProgrammaticFailException('Failed programmatically')       # type: ignore
    elif mutant_under_test == 'stats': # type: ignore
        from mutmut.__main__ import record_trampoline_hit # type: ignore
        record_trampoline_hit(orig.__module__ + '.' + orig.__name__) # type: ignore
        # (for class methods, orig is bound and thus does not need the explicit self argument)
        result = orig(*call_args, **call_kwargs) # type: ignore
        return result # type: ignore
    prefix = orig.__module__ + '.' + orig.__name__ + '__mutmut_' # type: ignore
    if not mutant_under_test.startswith(prefix): # type: ignore
        result = orig(*call_args, **call_kwargs) # type: ignore
        return result # type: ignore
    mutant_name = mutant_under_test.rpartition('.')[-1] # type: ignore
    if self_arg is not None: # type: ignore
        # call to a class method where self is not bound
        result = mutants[mutant_name](self_arg, *call_args, **call_kwargs) # type: ignore
    else:
        result = mutants[mutant_name](*call_args, **call_kwargs) # type: ignore
    return result # type: ignore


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
        args = []# type: ignore
        kwargs = {}# type: ignore
        return _mutmut_trampoline(object.__getattribute__(self, 'xǁSupervisorǁ__init____mutmut_orig'), object.__getattribute__(self, 'xǁSupervisorǁ__init____mutmut_mutants'), args, kwargs, self)
    
    def xǁSupervisorǁ__init____mutmut_orig(self):
        self._tasks: Set[asyncio.Task] = set()
        self._shutdown: bool = False
    
    def xǁSupervisorǁ__init____mutmut_1(self):
        self._tasks: Set[asyncio.Task] = None
        self._shutdown: bool = False
    
    def xǁSupervisorǁ__init____mutmut_2(self):
        self._tasks: Set[asyncio.Task] = set()
        self._shutdown: bool = None
    
    def xǁSupervisorǁ__init____mutmut_3(self):
        self._tasks: Set[asyncio.Task] = set()
        self._shutdown: bool = True
    
    xǁSupervisorǁ__init____mutmut_mutants : ClassVar[MutantDict] = { # type: ignore
    'xǁSupervisorǁ__init____mutmut_1': xǁSupervisorǁ__init____mutmut_1, 
        'xǁSupervisorǁ__init____mutmut_2': xǁSupervisorǁ__init____mutmut_2, 
        'xǁSupervisorǁ__init____mutmut_3': xǁSupervisorǁ__init____mutmut_3
    }
    xǁSupervisorǁ__init____mutmut_orig.__name__ = 'xǁSupervisorǁ__init__'
    
    def spawn(self, coro, name: Optional[str] = None) -> asyncio.Task:
        args = [coro, name]# type: ignore
        kwargs = {}# type: ignore
        return _mutmut_trampoline(object.__getattribute__(self, 'xǁSupervisorǁspawn__mutmut_orig'), object.__getattribute__(self, 'xǁSupervisorǁspawn__mutmut_mutants'), args, kwargs, self)
    
    def xǁSupervisorǁspawn__mutmut_orig(self, coro, name: Optional[str] = None) -> asyncio.Task:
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
    
    def xǁSupervisorǁspawn__mutmut_1(self, coro, name: Optional[str] = None) -> asyncio.Task:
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
            raise RuntimeError(None)
        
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
    
    def xǁSupervisorǁspawn__mutmut_2(self, coro, name: Optional[str] = None) -> asyncio.Task:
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
            raise RuntimeError("XXCannot spawn tasks during shutdownXX")
        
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
    
    def xǁSupervisorǁspawn__mutmut_3(self, coro, name: Optional[str] = None) -> asyncio.Task:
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
            raise RuntimeError("cannot spawn tasks during shutdown")
        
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
    
    def xǁSupervisorǁspawn__mutmut_4(self, coro, name: Optional[str] = None) -> asyncio.Task:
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
            raise RuntimeError("CANNOT SPAWN TASKS DURING SHUTDOWN")
        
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
    
    def xǁSupervisorǁspawn__mutmut_5(self, coro, name: Optional[str] = None) -> asyncio.Task:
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
        
        task = None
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
    
    def xǁSupervisorǁspawn__mutmut_6(self, coro, name: Optional[str] = None) -> asyncio.Task:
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
        
        task = asyncio.create_task(None, name=name)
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
    
    def xǁSupervisorǁspawn__mutmut_7(self, coro, name: Optional[str] = None) -> asyncio.Task:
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
        
        task = asyncio.create_task(coro, name=None)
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
    
    def xǁSupervisorǁspawn__mutmut_8(self, coro, name: Optional[str] = None) -> asyncio.Task:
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
        
        task = asyncio.create_task(name=name)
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
    
    def xǁSupervisorǁspawn__mutmut_9(self, coro, name: Optional[str] = None) -> asyncio.Task:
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
        
        task = asyncio.create_task(coro, )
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
    
    def xǁSupervisorǁspawn__mutmut_10(self, coro, name: Optional[str] = None) -> asyncio.Task:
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
        self._tasks.add(None)
        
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
    
    def xǁSupervisorǁspawn__mutmut_11(self, coro, name: Optional[str] = None) -> asyncio.Task:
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
            self._tasks.discard(None)
            
            # Log exceptions for observability
            try:
                exc = t.exception()
                if exc and not isinstance(exc, asyncio.CancelledError):
                    logger.error(f"Task {t.get_name()} failed: {exc}")
            except asyncio.CancelledError:
                pass  # Expected during shutdown
        
        task.add_done_callback(cleanup)
        return task
    
    def xǁSupervisorǁspawn__mutmut_12(self, coro, name: Optional[str] = None) -> asyncio.Task:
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
                exc = None
                if exc and not isinstance(exc, asyncio.CancelledError):
                    logger.error(f"Task {t.get_name()} failed: {exc}")
            except asyncio.CancelledError:
                pass  # Expected during shutdown
        
        task.add_done_callback(cleanup)
        return task
    
    def xǁSupervisorǁspawn__mutmut_13(self, coro, name: Optional[str] = None) -> asyncio.Task:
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
                if exc or not isinstance(exc, asyncio.CancelledError):
                    logger.error(f"Task {t.get_name()} failed: {exc}")
            except asyncio.CancelledError:
                pass  # Expected during shutdown
        
        task.add_done_callback(cleanup)
        return task
    
    def xǁSupervisorǁspawn__mutmut_14(self, coro, name: Optional[str] = None) -> asyncio.Task:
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
                if exc and isinstance(exc, asyncio.CancelledError):
                    logger.error(f"Task {t.get_name()} failed: {exc}")
            except asyncio.CancelledError:
                pass  # Expected during shutdown
        
        task.add_done_callback(cleanup)
        return task
    
    def xǁSupervisorǁspawn__mutmut_15(self, coro, name: Optional[str] = None) -> asyncio.Task:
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
                    logger.error(None)
            except asyncio.CancelledError:
                pass  # Expected during shutdown
        
        task.add_done_callback(cleanup)
        return task
    
    def xǁSupervisorǁspawn__mutmut_16(self, coro, name: Optional[str] = None) -> asyncio.Task:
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
        
        task.add_done_callback(None)
        return task
    
    xǁSupervisorǁspawn__mutmut_mutants : ClassVar[MutantDict] = { # type: ignore
    'xǁSupervisorǁspawn__mutmut_1': xǁSupervisorǁspawn__mutmut_1, 
        'xǁSupervisorǁspawn__mutmut_2': xǁSupervisorǁspawn__mutmut_2, 
        'xǁSupervisorǁspawn__mutmut_3': xǁSupervisorǁspawn__mutmut_3, 
        'xǁSupervisorǁspawn__mutmut_4': xǁSupervisorǁspawn__mutmut_4, 
        'xǁSupervisorǁspawn__mutmut_5': xǁSupervisorǁspawn__mutmut_5, 
        'xǁSupervisorǁspawn__mutmut_6': xǁSupervisorǁspawn__mutmut_6, 
        'xǁSupervisorǁspawn__mutmut_7': xǁSupervisorǁspawn__mutmut_7, 
        'xǁSupervisorǁspawn__mutmut_8': xǁSupervisorǁspawn__mutmut_8, 
        'xǁSupervisorǁspawn__mutmut_9': xǁSupervisorǁspawn__mutmut_9, 
        'xǁSupervisorǁspawn__mutmut_10': xǁSupervisorǁspawn__mutmut_10, 
        'xǁSupervisorǁspawn__mutmut_11': xǁSupervisorǁspawn__mutmut_11, 
        'xǁSupervisorǁspawn__mutmut_12': xǁSupervisorǁspawn__mutmut_12, 
        'xǁSupervisorǁspawn__mutmut_13': xǁSupervisorǁspawn__mutmut_13, 
        'xǁSupervisorǁspawn__mutmut_14': xǁSupervisorǁspawn__mutmut_14, 
        'xǁSupervisorǁspawn__mutmut_15': xǁSupervisorǁspawn__mutmut_15, 
        'xǁSupervisorǁspawn__mutmut_16': xǁSupervisorǁspawn__mutmut_16
    }
    xǁSupervisorǁspawn__mutmut_orig.__name__ = 'xǁSupervisorǁspawn'
    
    async def shutdown(self, timeout: float = 5.0) -> None:
        args = [timeout]# type: ignore
        kwargs = {}# type: ignore
        return await _mutmut_trampoline(object.__getattribute__(self, 'xǁSupervisorǁshutdown__mutmut_orig'), object.__getattribute__(self, 'xǁSupervisorǁshutdown__mutmut_mutants'), args, kwargs, self)
    
    async def xǁSupervisorǁshutdown__mutmut_orig(self, timeout: float = 5.0) -> None:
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
    
    async def xǁSupervisorǁshutdown__mutmut_1(self, timeout: float = 6.0) -> None:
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
    
    async def xǁSupervisorǁshutdown__mutmut_2(self, timeout: float = 5.0) -> None:
        """Cancel all tasks and wait for cleanup.
        
        This is the critical difference from fire-and-forget:
        all tasks are guaranteed to be cancelled and awaited.
        
        Args:
            timeout: Maximum seconds to wait for task completion
        """
        self._shutdown = None
        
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
    
    async def xǁSupervisorǁshutdown__mutmut_3(self, timeout: float = 5.0) -> None:
        """Cancel all tasks and wait for cleanup.
        
        This is the critical difference from fire-and-forget:
        all tasks are guaranteed to be cancelled and awaited.
        
        Args:
            timeout: Maximum seconds to wait for task completion
        """
        self._shutdown = False
        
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
    
    async def xǁSupervisorǁshutdown__mutmut_4(self, timeout: float = 5.0) -> None:
        """Cancel all tasks and wait for cleanup.
        
        This is the critical difference from fire-and-forget:
        all tasks are guaranteed to be cancelled and awaited.
        
        Args:
            timeout: Maximum seconds to wait for task completion
        """
        self._shutdown = True
        
        if self._tasks:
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
    
    async def xǁSupervisorǁshutdown__mutmut_5(self, timeout: float = 5.0) -> None:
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
        pending = None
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
    
    async def xǁSupervisorǁshutdown__mutmut_6(self, timeout: float = 5.0) -> None:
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
        pending = [t for t in self._tasks if t.done()]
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
    
    async def xǁSupervisorǁshutdown__mutmut_7(self, timeout: float = 5.0) -> None:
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
                    None,
                    timeout=timeout
                )
            except asyncio.TimeoutError:
                logger.warning(f"Supervisor shutdown timed out with {len(pending)} tasks")
        
        self._tasks.clear()
    
    async def xǁSupervisorǁshutdown__mutmut_8(self, timeout: float = 5.0) -> None:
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
                    timeout=None
                )
            except asyncio.TimeoutError:
                logger.warning(f"Supervisor shutdown timed out with {len(pending)} tasks")
        
        self._tasks.clear()
    
    async def xǁSupervisorǁshutdown__mutmut_9(self, timeout: float = 5.0) -> None:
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
                    timeout=timeout
                )
            except asyncio.TimeoutError:
                logger.warning(f"Supervisor shutdown timed out with {len(pending)} tasks")
        
        self._tasks.clear()
    
    async def xǁSupervisorǁshutdown__mutmut_10(self, timeout: float = 5.0) -> None:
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
                    )
            except asyncio.TimeoutError:
                logger.warning(f"Supervisor shutdown timed out with {len(pending)} tasks")
        
        self._tasks.clear()
    
    async def xǁSupervisorǁshutdown__mutmut_11(self, timeout: float = 5.0) -> None:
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
                    asyncio.gather(*pending, return_exceptions=None),
                    timeout=timeout
                )
            except asyncio.TimeoutError:
                logger.warning(f"Supervisor shutdown timed out with {len(pending)} tasks")
        
        self._tasks.clear()
    
    async def xǁSupervisorǁshutdown__mutmut_12(self, timeout: float = 5.0) -> None:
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
                    asyncio.gather(return_exceptions=True),
                    timeout=timeout
                )
            except asyncio.TimeoutError:
                logger.warning(f"Supervisor shutdown timed out with {len(pending)} tasks")
        
        self._tasks.clear()
    
    async def xǁSupervisorǁshutdown__mutmut_13(self, timeout: float = 5.0) -> None:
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
                    asyncio.gather(*pending, ),
                    timeout=timeout
                )
            except asyncio.TimeoutError:
                logger.warning(f"Supervisor shutdown timed out with {len(pending)} tasks")
        
        self._tasks.clear()
    
    async def xǁSupervisorǁshutdown__mutmut_14(self, timeout: float = 5.0) -> None:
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
                    asyncio.gather(*pending, return_exceptions=False),
                    timeout=timeout
                )
            except asyncio.TimeoutError:
                logger.warning(f"Supervisor shutdown timed out with {len(pending)} tasks")
        
        self._tasks.clear()
    
    async def xǁSupervisorǁshutdown__mutmut_15(self, timeout: float = 5.0) -> None:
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
                logger.warning(None)
        
        self._tasks.clear()
    
    xǁSupervisorǁshutdown__mutmut_mutants : ClassVar[MutantDict] = { # type: ignore
    'xǁSupervisorǁshutdown__mutmut_1': xǁSupervisorǁshutdown__mutmut_1, 
        'xǁSupervisorǁshutdown__mutmut_2': xǁSupervisorǁshutdown__mutmut_2, 
        'xǁSupervisorǁshutdown__mutmut_3': xǁSupervisorǁshutdown__mutmut_3, 
        'xǁSupervisorǁshutdown__mutmut_4': xǁSupervisorǁshutdown__mutmut_4, 
        'xǁSupervisorǁshutdown__mutmut_5': xǁSupervisorǁshutdown__mutmut_5, 
        'xǁSupervisorǁshutdown__mutmut_6': xǁSupervisorǁshutdown__mutmut_6, 
        'xǁSupervisorǁshutdown__mutmut_7': xǁSupervisorǁshutdown__mutmut_7, 
        'xǁSupervisorǁshutdown__mutmut_8': xǁSupervisorǁshutdown__mutmut_8, 
        'xǁSupervisorǁshutdown__mutmut_9': xǁSupervisorǁshutdown__mutmut_9, 
        'xǁSupervisorǁshutdown__mutmut_10': xǁSupervisorǁshutdown__mutmut_10, 
        'xǁSupervisorǁshutdown__mutmut_11': xǁSupervisorǁshutdown__mutmut_11, 
        'xǁSupervisorǁshutdown__mutmut_12': xǁSupervisorǁshutdown__mutmut_12, 
        'xǁSupervisorǁshutdown__mutmut_13': xǁSupervisorǁshutdown__mutmut_13, 
        'xǁSupervisorǁshutdown__mutmut_14': xǁSupervisorǁshutdown__mutmut_14, 
        'xǁSupervisorǁshutdown__mutmut_15': xǁSupervisorǁshutdown__mutmut_15
    }
    xǁSupervisorǁshutdown__mutmut_orig.__name__ = 'xǁSupervisorǁshutdown'
    
    def task_count(self) -> int:
        """Return number of active tasks (for monitoring)."""
        return len([t for t in self._tasks if not t.done()])
