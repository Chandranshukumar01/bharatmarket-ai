"""
Lazy-loading wrappers for heavy modules.
2026 Industrial-Grade Import Optimization

These wrappers defer import of expensive modules until first use,
saving ~1 second of test collection time.

Usage:
    # Method 1: Per-module lazy functions (existing)
    from backend.services.lazy_loaders import get_observability, get_runnables
    obs = get_observability()
    
    # Method 2: Unified LazyModuleLoader (recommended for new modules)
    from backend.services.lazy_loaders import LazyModuleLoader
    observability = LazyModuleLoader.get("backend.services.observability")
    obs = observability.ObservabilityManager()
    
    # Access attributes as usual - first access triggers import
    runnables = LazyModuleLoader.get("langchain_core.runnables")
    chain = runnables.BaseRunnable()
    
    # Reset all lazy modules for test isolation
    LazyModuleLoader.reset_all()

Expected Savings:
    - observability: ~448ms
    - runnables: ~288ms  
    - hydra.utils: ~286ms
    - Total: ~1 second faster test collection
"""

import importlib
import threading
from typing import Any, Dict, Optional


# ============================================================================
# Unified LazyModuleLoader (Industrial-Grade)
# ============================================================================

class LazyModuleLoader:
    """
    Industrial-grade lazy loader for Python modules.
    
    Delays import until first access and caches the module.
    Thread-safe singleton pattern for use in CI/CD and multi-threaded tests.
    
    2026 Standard: Replaces per-module lazy functions with dynamic wrapping.
    
    Usage:
        # Get lazy loader for any module
        observability = LazyModuleLoader.get("backend.services.observability")
        
        # First attribute access triggers import (~448ms)
        obs = observability.ObservabilityManager()
        
        # Subsequent access is instant (cached)
        obs2 = observability.ObservabilityManager()
    """
    
    _instances: Dict[str, 'LazyModuleLoader'] = {}
    _lock = threading.Lock()
    
    def __init__(self, module_path: str):
        self._module_path = module_path
        self._module: Optional[Any] = None
        self._instance_lock = threading.Lock()
    
    def _load(self) -> Any:
        """Load the actual module with double-checked locking."""
        if self._module is None:
            with self._instance_lock:
                if self._module is None:
                    # Actual import happens here - deferred until first use
                    self._module = importlib.import_module(self._module_path)
        return self._module
    
    def __getattr__(self, attr: str) -> Any:
        """Intercept attribute access to trigger loading."""
        module = self._load()
        return getattr(module, attr)
    
    def __dir__(self) -> list:
        """Support dir() operation."""
        module = self._load()
        return dir(module)
    
    def __repr__(self) -> str:
        if self._module is None:
            return f"<LazyModuleLoader[{self._module_path}] (not loaded)>"
        return f"<LazyModuleLoader[{self._module_path}] (loaded)>"
    
    @classmethod
    def get(cls, module_path: str) -> 'LazyModuleLoader':
        """
        Returns a singleton lazy loader for the given module path.
        
        Args:
            module_path: Full Python module path (e.g., "backend.services.observability")
        
        Returns:
            LazyModuleLoader instance for the module
        
        Example:
            # Lazy access to heavy modules
            obs_loader = LazyModuleLoader.get("backend.services.observability")
            runnables_loader = LazyModuleLoader.get("langchain_core.runnables")
            hydra_loader = LazyModuleLoader.get("hydra.utils")
        """
        with cls._lock:
            if module_path not in cls._instances:
                cls._instances[module_path] = cls(module_path)
            return cls._instances[module_path]
    
    @classmethod
    def reset_all(cls) -> None:
        """
        Reset all lazy-loaded modules (useful for test isolation).
        
        2026 Industrial Fix: Call in test teardown to ensure clean state
        between tests that may modify module state.
        
        Example:
            @pytest.fixture(autouse=True)
            def reset_lazy_loaders():
                LazyModuleLoader.reset_all()
                yield
                LazyModuleLoader.reset_all()
        """
        with cls._lock:
            cls._instances.clear()
    
    @classmethod
    def is_loaded(cls, module_path: str) -> bool:
        """Check if a module has been loaded."""
        with cls._lock:
            instance = cls._instances.get(module_path)
            return instance is not None and instance._module is not None
    
    @classmethod
    def get_loaded_modules(cls) -> list:
        """Return list of modules that have been loaded."""
        with cls._lock:
            return [
                path for path, instance in cls._instances.items()
                if instance._module is not None
            ]


# ============================================================================
# Per-Module Lazy Functions (Legacy - maintained for backward compatibility)
# ============================================================================

_observability_instance: Optional[Any] = None
_observability_loaded: bool = False

def get_observability() -> Any:
    """
    Lazy-load the observability module on first use.
    
    Defers ~448ms import cost until first access.
    Returns ObservabilityManager instance.
    
    Example:
        obs = get_observability()
        obs.track_event("consent_granted")
    """
    global _observability_instance, _observability_loaded
    
    if not _observability_loaded:
        from backend.services.observability import ObservabilityStack
        _observability_instance = ObservabilityStack()
        _observability_loaded = True
    
    return _observability_instance


def reset_observability():
    """Reset observability instance (for test isolation)."""
    global _observability_instance, _observability_loaded
    _observability_instance = None
    _observability_loaded = False


_runnables_module: Optional[Any] = None
_runnables_loaded: bool = False

def get_runnables() -> Any:
    """
    Lazy-load langchain_core.runnables only when needed.
    
    Defers ~288ms import cost until first access.
    Returns the langchain_core.runnables module.
    
    Example:
        runnables = get_runnables()
        chain = runnables.RunnableLambda(lambda x: x)
    """
    global _runnables_module, _runnables_loaded
    
    if not _runnables_loaded:
        import langchain_core.runnables
        _runnables_module = langchain_core.runnables
        _runnables_loaded = True
    
    return _runnables_module


def reset_runnables():
    """Reset runnables module (for test isolation)."""
    global _runnables_module, _runnables_loaded
    _runnables_module = None
    _runnables_loaded = False


_hydra_utils: Optional[Any] = None
_hydra_loaded: bool = False

def get_hydra_utils() -> Any:
    """
    Lazy-load hydra.utils and cache the result.
    
    Defers ~286ms import cost until first access.
    Returns the hydra.utils module.
    
    Example:
        hydra_utils = get_hydra_utils()
        cfg = hydra_utils.instantiate(my_config)
    """
    global _hydra_utils, _hydra_loaded
    
    if not _hydra_loaded:
        import hydra.utils
        _hydra_utils = hydra.utils
        _hydra_loaded = True
    
    return _hydra_utils


def reset_hydra_utils():
    """Reset hydra utils module (for test isolation)."""
    global _hydra_utils, _hydra_loaded
    _hydra_utils = None
    _hydra_loaded = False


def reset_all_lazy_loaders():
    """
    Reset all lazy loaders for test isolation.
    
    Call this in test teardown to ensure clean state between tests.
    Resets both per-module functions and unified LazyModuleLoader.
    """
    reset_observability()
    reset_runnables()
    reset_hydra_utils()
    LazyModuleLoader.reset_all()


# ============================================================================
# __all__ for clean imports
# ============================================================================

__all__ = [
    # Unified loader (recommended)
    'LazyModuleLoader',
    
    # Per-module functions (legacy)
    'get_observability',
    'get_runnables', 
    'get_hydra_utils',
    'reset_observability',
    'reset_runnables',
    'reset_hydra_utils',
    'reset_all_lazy_loaders',
]
