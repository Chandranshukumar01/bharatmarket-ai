"""Dependency Injection exports for BharatMarket AI.

Provides service container and registry for dependency management.
"""

from backend.di.container import (
    get_container,
    ServiceContainer,
)
from backend.di.registry import (
    register_core_services,
    register_vector_services,
    register_ai_services,
)

__all__ = [
    "get_container",
    "ServiceContainer",
    "register_core_services",
    "register_vector_services",
    "register_ai_services",
]
