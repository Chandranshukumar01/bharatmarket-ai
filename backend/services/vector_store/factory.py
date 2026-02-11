import logging
import os
from functools import lru_cache

from backend.services.vector_store.base import VectorStore
from backend.services.vector_store.memory_store import MemoryVectorStore

logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def get_vector_store() -> VectorStore:
    # 1. Check explicit configuration
    store_type = os.getenv("VECTOR_STORE_TYPE", "auto").lower()

    if store_type == "chroma":
        try:
            from backend.services.vector_store.chroma_store import ChromaVectorStore

            return ChromaVectorStore()
        except Exception as e:
            logger.error(f"Failed to initialize ChromaStore: {e}")
            # Fallback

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

        from backend.services.vector_store.chroma_store import ChromaVectorStore

        return ChromaVectorStore()
    except Exception as e:
        logger.warning(
            f"ChromaDB unavailable ({e}). Falling back to MemoryVectorStore."
        )
        return MemoryVectorStore()
