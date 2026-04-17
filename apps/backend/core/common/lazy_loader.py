"""Lazy loader module - re-exports from lazy_loaders for backward compatibility."""

from backend.domain.common.lazy_loaders import LazyModuleLoader

# NOTE: LazyModuleLoader requires a module_path argument.
# Use LazyModuleLoader.get("module.path") to get a singleton instance.
# Do NOT instantiate directly without module_path.

# ============================================================================
# Lazy Service Loader (for self-healing compatibility)
# ============================================================================

from typing import Dict, Set, Any, Callable, Optional


class LazyServiceLoader:
    """
    Service loader compatible with self_healing.py expectations.
    
    Provides _factories, _initialized, _services, and reset() interface
    for the SelfHealingManager to monitor and heal lazy-loaded services.
    """
    
    def __init__(self):
        self._factories: Dict[str, Callable[[], Any]] = {}
        self._initialized: Set[str] = set()
        self._services: Dict[str, Any] = {}
    
    def register(self, service_name: str, factory: Callable[[], Any]):
        """Register a service factory for lazy initialization."""
        self._factories[service_name] = factory
    
    def get(self, service_name: str) -> Any:
        """Get or initialize a service."""
        if service_name not in self._initialized:
            if service_name in self._factories:
                self._services[service_name] = self._factories[service_name]()
                self._initialized.add(service_name)
        return self._services.get(service_name)
    
    def reset(self, service_name: str):
        """Reset a service for healing purposes."""
        if service_name in self._initialized:
            self._initialized.discard(service_name)
            self._services.pop(service_name, None)
    
    def reset_all(self):
        """Reset all services."""
        self._initialized.clear()
        self._services.clear()
        
    def health(self) -> dict:
        """Get health status of lazy services."""
        return {
            "initialized": list(self._initialized),
            "registered": list(self._factories.keys()),
            "healthy": True
        }


# Global service loader instance for self-healing integration
loader = LazyServiceLoader()

__all__ = ["LazyModuleLoader", "LazyServiceLoader", "loader"]
