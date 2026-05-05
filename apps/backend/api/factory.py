"""
Application Factory Pattern for BharatMarket AI

Ensures single app instance across all entry points:
- TestClient (tests)
- Uvicorn (production)
- run.py (development)

Usage:
    from backend.api.factory import create_app
    app = create_app()
"""

import sys
from typing import Optional

# Runtime guard: Detect old import paths that could cause module duplication
duplicates = [k for k in sys.modules if k.startswith("backend.") and not k.startswith("backend.")]
if duplicates:
    raise ImportError(
        f"Old import paths detected (module duplication risk): {duplicates}\n"
        "All imports must use 'backend.*' instead of 'backend.*'"
    )

# Singleton storage
_app_instance: Optional[object] = None


def create_app() -> object:
    """
    Create or return cached FastAPI app instance.
    
    This factory ensures:
    - Single app instance across all import contexts
    - Consistent route registration
    - Same behavior in TestClient and Uvicorn
    
    Returns:
        FastAPI application instance
    """
    global _app_instance
    
    if _app_instance is not None:
        print(f"[FACTORY] Returning cached app instance: {id(_app_instance)}")
        return _app_instance
    
    # Import here to avoid circular imports
    from backend.api.main import app as main_app
    
    _app_instance = main_app
    
    print(f"[FACTORY] Created app instance: {id(_app_instance)}")
    print(f"[FACTORY] Routes registered: {len([r for r in _app_instance.routes if hasattr(r, 'path')])}")
    
    return _app_instance


def reset_app() -> None:
    """Reset factory cache (for testing only)."""
    global _app_instance
    _app_instance = None
    print("[FACTORY] App cache reset")


# Backwards compatibility - expose main app
# This ensures existing imports still work
from backend.api.main import app, health_app

__all__ = ['create_app', 'reset_app', 'app', 'health_app']
