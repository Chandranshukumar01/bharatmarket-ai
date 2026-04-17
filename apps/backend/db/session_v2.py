"""Session v2 module - provides compatibility for self_healing.py imports.

This module re-exports database session functions to maintain backward compatibility
with imports from backend.db.session_v2.
"""

from backend.core.db.engine import get_async_engine
from backend.services.db import get_async_session


async def check_database_health() -> dict:
    """Check database connectivity and return health status.
    
    Returns:
        dict with keys: healthy (bool), latency_ms (float), error (str or None)
    """
    import time
    from sqlalchemy import text
    
    engine = get_async_engine()
    if engine is None:
        return {
            "healthy": False,
            "latency_ms": 0.0,
            "error": "Database engine not configured"
        }
    
    try:
        start = time.time()
        from backend.services.db import get_async_session
        async with get_async_session() as session:
            await session.execute(text("SELECT 1"))
        latency_ms = (time.time() - start) * 1000
        
        return {
            "healthy": True,
            "latency_ms": latency_ms,
            "error": None
        }
    except Exception as e:
        return {
            "healthy": False,
            "latency_ms": 0.0,
            "error": str(e)
        }


__all__ = ["get_async_session", "get_async_engine", "check_database_health"]
