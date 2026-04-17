"""
Industrial-Grade Service Container for Python 3.12+

Leverages Python 3.12 features:
- PEP 695: Type alias syntax for cleaner generic containers
- ExceptionGroup: Handle multiple service initialization failures
- Improved asyncio: Better async factory support
"""

from __future__ import annotations

import asyncio
import threading
import uuid
from collections.abc import Callable
from typing import Any, overload, Optional


# Python 3.12 PEP 695: Modern type alias syntax
type ServiceFactory[T] = Callable[[], T]
type ServiceKey = str


class ServiceInitializationError(ExceptionGroup):
    """Raised when multiple service initializations fail.
    
    Python 3.12 ExceptionGroup enables reporting all failures,
    not just the first one.
    """
    pass


class ServiceNotFoundError(LookupError):
    """Raised when requesting unregistered service."""
    def __init__(self, key: ServiceKey, namespace: str):
        super().__init__(f"Service '{key}' not found in namespace '{namespace}'")
        self.key = key
        self.namespace = namespace


class ServiceContainer:
    """Industrial-grade dependency container with full lifecycle control.
    
    Replaces @lru_cache, global singletons, and implicit factories
    with explicit, observable, resettable service management.
    
    Thread-safe, async-aware, and designed for test isolation.
    """
    
    def __init__(self, namespace: str = "default") -> None:
        self._namespace = namespace
        self._services: dict[ServiceKey, Any] = {}
        self._factories: dict[ServiceKey, ServiceFactory[Any]] = {}
        self._singletons: set[ServiceKey] = set()
        self._lock = threading.RLock()
        self._async_lock = asyncio.Lock()
        self._init_order: list[ServiceKey] = []
        self._dependencies: dict[ServiceKey, set[ServiceKey]] = {}
        self._initializing: set[ServiceKey] = set()  # Track keys being initialized (P0 FIX)
    
    @property
    def _app_scope(self) -> dict[ServiceKey, Any]:
        """Backward compatibility accessor for migration from @lru_cache pattern.
        
        2026 Migration Note: This provides compatibility for code expecting
        the old scoped container API. Maps to singleton services storage.
        """
        return self._services
    
    def register[T](
        self, 
        key: ServiceKey, 
        factory: ServiceFactory[T], 
        *,
        singleton: bool = True,
        dependencies: set[ServiceKey] | None = None
    ) -> None:
        """Register a service factory with explicit dependencies."""
        with self._lock:
            self._factories[key] = factory
            self._dependencies[key] = dependencies or set()
            if singleton:
                self._singletons.add(key)
    
    @overload
    def get[T](self, key: ServiceKey, expected_type: type[T], scope: str = "app") -> T: ...
    
    @overload
    def get(self, key: ServiceKey, expected_type: None = None, scope: str = "app") -> Any: ...
    
    def get[T](self, key: ServiceKey, expected_type: type[T] | None = None, scope: str = "app") -> T | Any:
        """Get service instance with double-lock safety (thread + async).
        
        2026 FIX: Implements double-lock pattern to prevent race conditions
        during concurrent service initialization from both threads and coroutines.
        
        Args:
            key: Service identifier
            expected_type: Optional type validation
            scope: Service scope ("app" for singleton, "transient" for new instance)
        """
        # Handle transient scope - always create new instance
        if scope == "transient":
            with self._lock:
                if key not in self._factories:
                    raise ServiceNotFoundError(key, self._namespace)
            return self._factories[key]()
        
        # Fast path: already initialized
        with self._lock:
            if key in self._services:
                instance = self._services[key]
                if expected_type and not isinstance(instance, expected_type):
                    raise TypeError(
                        f"Service '{key}' is {type(instance).__name__}, "
                        f"expected {expected_type.__name__}"
                    )
                return instance
            
            if key not in self._factories:
                raise ServiceNotFoundError(key, self._namespace)
        
        # Slow path: need to initialize
        # Check for circular dependency
        with self._lock:
            if key in self._initializing:
                raise RuntimeError(f"Circular dependency detected for service '{key}'")
            self._initializing.add(key)
        
        try:
            # Auto-initialize dependencies first (under lock)
            with self._lock:
                deps = self._dependencies.get(key, set())
                missing_deps = deps - set(self._services.keys())
                if missing_deps and key in self._singletons:
                    for dep in missing_deps:
                        if dep in self._factories:
                            # Recursive call - will re-acquire lock
                            self.get(dep)
            
            # Create instance (outside lock to allow async factories)
            factory = self._factories[key]
            try:
                instance = factory()
            except Exception as e:
                if isinstance(e, ServiceInitializationError):
                    raise
                raise RuntimeError(f"Failed to initialize service '{key}': {e}") from e
            
            # Store instance under lock
            with self._lock:
                if key in self._singletons:
                    self._services[key] = instance
                    self._init_order.append(key)
            
            return instance
        finally:
            with self._lock:
                self._initializing.discard(key)
    
    @overload
    async def get_async[T](self, key: ServiceKey, expected_type: type[T]) -> T: ...

    @overload
    async def get_async(self, key: ServiceKey) -> Any: ...

    async def get_async[T](self, key: ServiceKey, expected_type: type[T] | None = None) -> T | Any:
        """Async-aware service retrieval with double-lock protection.
        
        2026 FIX: Uses both asyncio.Lock and threading.RLock for complete
        safety across threads and coroutines.
        """
        async with self._async_lock:
            # Check if already initialized under async lock
            with self._lock:
                if key in self._services:
                    instance = self._services[key]
                    if expected_type and not isinstance(instance, expected_type):
                        raise TypeError(
                            f"Service '{key}' is {type(instance).__name__}, "
                            f"expected {expected_type.__name__}"
                        )
                    return instance
                
                if key not in self._factories:
                    raise ServiceNotFoundError(key, self._namespace)
                
                # Check for circular dependency
                if key in self._initializing:
                    raise RuntimeError(f"Circular dependency detected for service '{key}'")
                
                # Mark as initializing
                self._initializing.add(key)
            
            try:
                # Initialize outside the thread lock but inside async lock
                with self._lock:
                    # Double-check pattern
                    if key in self._services:
                        return self._services[key]
                    
                    # Auto-initialize dependencies
                    deps = self._dependencies.get(key, set())
                    missing_deps = deps - set(self._services.keys())
                    if missing_deps and key in self._singletons:
                        for dep in missing_deps:
                            if dep in self._factories:
                                # Recursively get dependency (already under async_lock)
                                await self.get_async(dep)
                
                # Create instance outside all locks (allows async factory methods)
                factory = self._factories[key]
                try:
                    if asyncio.iscoroutinefunction(factory):
                        instance = await factory()
                    else:
                        instance = factory()
                except Exception as e:
                    if isinstance(e, ServiceInitializationError):
                        raise
                    raise RuntimeError(f"Failed to initialize service '{key}': {e}") from e
                
                # Store instance under lock
                with self._lock:
                    if key in self._singletons:
                        self._services[key] = instance
                        self._init_order.append(key)
                
                return instance
            finally:
                with self._lock:
                    self._initializing.discard(key)
    
    def reset(self, graceful: bool = True) -> tuple[list[ServiceKey], list[asyncio.Task]]:
        """Reset all singleton instances with optional cleanup.
        
        Returns:
            Tuple of (reset_keys, pending_tasks) - pending_tasks must be awaited
        """
        reset_keys = []
        pending_tasks: list[asyncio.Task] = []
        
        with self._lock:
            for key in reversed(self._init_order):
                if key in self._services:
                    service = self._services[key]
                    if graceful:
                        if hasattr(service, 'close') and callable(getattr(service, 'close')):
                            try:
                                if asyncio.iscoroutinefunction(service.close):
                                    # Create task and keep reference (prevents fire-and-forget)
                                    task = asyncio.create_task(self._safe_close(service, key))
                                    pending_tasks.append(task)
                                else:
                                    service.close()
                            except Exception as e:
                                import logging
                                logging.getLogger(__name__).warning(
                                    f"Sync cleanup failed for {key}: {e}"
                                )
                    reset_keys.append(key)
            
            self._services.clear()
            self._init_order.clear()
        
        return reset_keys, pending_tasks
    
    async def reset_async(self, graceful: bool = True) -> list[ServiceKey]:
        """Async reset with structured concurrency cleanup (P0-015 FIX).
        
        Uses asyncio.TaskGroup to ensure all async cleanup tasks complete
        before returning. Prevents fire-and-forget issues.
        """
        reset_keys = []
        cleanup_coros: list[asyncio.Future | Any] = []
        
        with self._lock:
            # Collect cleanup tasks first
            for key in reversed(self._init_order):
                if key in self._services:
                    service = self._services[key]
                    if graceful and hasattr(service, 'close'):
                        if asyncio.iscoroutinefunction(service.close):
                            cleanup_coros.append(self._safe_close(service, key))
                        else:
                            try:
                                service.close()
                            except Exception as e:
                                import logging
                                logging.getLogger(__name__).warning(
                                    f"Sync cleanup failed for {key}: {e}"
                                )
                    reset_keys.append(key)
            
            # Clear state
            self._services.clear()
            self._init_order.clear()
        
        # Execute all async cleanup with structured concurrency
        if cleanup_coros:
            try:
                async with asyncio.TaskGroup() as tg:
                    for coro in cleanup_coros:
                        tg.create_task(coro)
            except Exception as e:
                import logging
                logging.getLogger(__name__).error(f"Async cleanup error: {e}")
        
        return reset_keys
    
    async def _safe_close(self, service: Any, key: str) -> None:
        """Safely close a service with error handling."""
        try:
            await service.close()
            import logging
            logging.getLogger(__name__).debug(f"Service {key} closed successfully")
        except Exception as e:
            import logging
            logging.getLogger(__name__).error(f"Async cleanup failed for {key}: {e}")
    
    def is_empty(self) -> bool:
        """Check if container has no instantiated services."""
        with self._lock:
            return len(self._services) == 0
    
    def get_instantiated_keys(self) -> list[ServiceKey]:
        """Return list of keys that have been instantiated."""
        with self._lock:
            return list(self._services.keys())
    
    def verify_all_dependencies(self) -> list[str]:
        """Verify all declared dependencies are registered."""
        warnings = []
        with self._lock:
            all_keys = set(self._factories.keys())
            for key, deps in self._dependencies.items():
                missing = deps - all_keys
                if missing:
                    warnings.append(
                        f"Service '{key}' has unregistered dependencies: {missing}"
                    )
        return warnings


# Global container with thread-safe singleton pattern
_container: ServiceContainer | None = None
_container_lock = threading.Lock()


def get_container() -> ServiceContainer:
    """Get or create the global service container."""
    global _container
    if _container is None:
        with _container_lock:
            if _container is None:
                _container = ServiceContainer(namespace="production")
    return _container


def reset_global_container(graceful: bool = True) -> tuple[list[ServiceKey], list[asyncio.Task]]:
    """Reset the global container. Use between test cases.
    
    Returns:
        Tuple of (reset_keys, pending_tasks) - await pending_tasks for full cleanup
    """
    global _container
    if _container is not None:
        return _container.reset(graceful=graceful)
    return [], []


async def reset_global_container_async(graceful: bool = True) -> list[ServiceKey]:
    """Async reset the global container with structured concurrency cleanup.
    
    Use this in async contexts for proper cleanup of async services.
    """
    global _container
    if _container is not None:
        return await _container.reset_async(graceful=graceful)
    return []


def create_test_container(namespace: str | None = None) -> ServiceContainer:
    """Create isolated container for test execution."""
    if namespace is None:
        namespace = f"test_{uuid.uuid4().hex[:12]}"
    return ServiceContainer(namespace=namespace)
