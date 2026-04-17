"""Vector store factory with explicit singleton pattern.

2026 FIX: Removed DI container dependency, uses explicit module-level singleton.
"""

import logging
import os
from typing import Optional

from backend.domain.ai.vector_store.base import VectorStore
from backend.domain.ai.vector_store.memory_store import MemoryVectorStore

logger = logging.getLogger(__name__)

# Module-level singleton for vector store
_vector_store_instance: Optional[VectorStore] = None


def get_vector_store() -> VectorStore:
    """Get vector store via explicit singleton.
    
    2026 FIX: Replaced DI container with explicit module-level singleton.
    Benefits:
    - Explicit dependency (no Service Locator anti-pattern)
    - Proper lifecycle with cleanup
    - Test isolation via reset_vector_store()
    """
    global _vector_store_instance
    if _vector_store_instance is None:
        _vector_store_instance = _create_vector_store()
    return _vector_store_instance


def reset_vector_store() -> None:
    """Reset vector store singleton for testing.
    
    2026 FIX: Explicit reset for test isolation.
    """
    global _vector_store_instance
    _vector_store_instance = None
    logger.debug("Vector store singleton reset")


# cache_clear compatibility shim for tests expecting @lru_cache interface
get_vector_store.cache_clear = reset_vector_store


def _create_vector_store() -> VectorStore:
    """Factory for creating the appropriate vector store."""
    store_type = os.getenv("VECTOR_STORE_TYPE", "auto").lower()

    if store_type == "chroma":
        try:
            from backend.domain.ai.vector_store.chroma_store import ChromaVectorStore
            return ChromaVectorStore()
        except Exception as e:
            logger.warning(f"ChromaDB failed: {e}. Falling back to memory.")
            return MemoryVectorStore()

    if store_type == "memory":
        logger.info("Using MemoryVectorStore (Explicit Config)")
        return MemoryVectorStore()

    # 2. Auto-detection (Strategy: Try Chroma, Fallback to Memory)
    try:
        # Check if we are in an incompatible environment (e.g. Python 3.14 Windows)
        import sys

        if sys.platform == "win32" and sys.version_info >= (3, 13):
            logger.warning(
                "Detected Python 3.13+ on Windows. Defaulting to MemoryVectorStore for stability."
            )
            return MemoryVectorStore()

        from backend.domain.ai.vector_store.chroma_store import ChromaVectorStore

        return ChromaVectorStore()
    except Exception as e:
        logger.warning(
            f"ChromaDB unavailable ({e}). Falling back to MemoryVectorStore."
        )
        return MemoryVectorStore()


def register_vector_store():
    """Register vector store - NOOP with explicit singleton pattern.
    
    2026 FIX: Kept for backward compatibility but does nothing.
    Singleton is created lazily in get_vector_store().
    """
    pass  # Explicit singleton pattern - no registration needed
