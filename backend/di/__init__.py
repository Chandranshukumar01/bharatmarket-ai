"""
Dependency Injection Package for bharatmarket-ai

Industrial-grade container system for Python 3.12+ with:
- Explicit service lifecycle management
- Per-test isolation boundaries  
- Thread-safe singleton patterns
- Async-aware dependency resolution

Replaces scattered @lru_cache and global singletons with
controlled, observable, resettable service management.

Python 3.12 Features Used:
- PEP 695: Type alias syntax (type ServiceFactory[T])
- ExceptionGroup: Multiple failure reporting
- Improved asyncio: Better async factory support
"""

from __future__ import annotations

from backend.di.container import (
    ServiceContainer,
    ServiceInitializationError,
    ServiceNotFoundError,
    get_container,
    reset_global_container,
    create_test_container,
)

__all__ = [
    "ServiceContainer",
    "ServiceInitializationError",
    "ServiceNotFoundError",
    "get_container",
    "reset_global_container",
    "create_test_container",
]
