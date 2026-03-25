"""Embedding services for vector search.

Supports multiple embedding providers:
- Gemini (Google) - text-embedding-004 (free tier, primary)
- Sentence Transformers - all-MiniLM-L6-v2 (fallback)
"""

import logging
from typing import List, Optional

import anyio

from config.settings import get_settings
from backend.di import get_container

logger = logging.getLogger(__name__)


class GeminiEmbeddingService:
    """Gemini embedding service with batching support.

    Uses Google's text-embedding-004 model (free tier).
    Supports batching up to 100 texts per call.
    """

    def __init__(self, model: Optional[str] = None):
        self.settings = get_settings()
        self.model = model or self.settings.gemini_embedding_model
        self.batch_size = self.settings.embedding_batch_size
        self._available = self._check_availability()

    def _check_availability(self) -> bool:
        """Check if Gemini API is available."""
        if not self.settings.google_api_key:
            logger.warning("Google API key not configured. Gemini embeddings disabled.")
            return False
        try:
            import google.generativeai as genai

            genai.configure(api_key=self.settings.google_api_key)
            return True
        except ImportError:
            logger.warning(
                "google-generativeai not installed. Gemini embeddings disabled."
            )
            return False
        except Exception as e:
            logger.warning(f"Failed to configure Gemini: {e}")
            return False

    async def embed_documents(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for multiple documents with batching.
        
        Raises:
            RuntimeError: If embedding service is not available or generation fails.
        """
        if not self._available:
            raise RuntimeError("Gemini embedding service not available. Check GOOGLE_API_KEY configuration.")

        if not texts:
            return []

        try:
            import google.generativeai as genai

            all_embeddings = []
            total_batches = (len(texts) + self.batch_size - 1) // self.batch_size

            # Process in batches (free tier: 100 per call)
            for i in range(0, len(texts), self.batch_size):
                batch_num = i // self.batch_size + 1
                batch = texts[i : i + self.batch_size]

                def _embed_batch():
                    # 2026 ODD: Span facet embedding.provider=gemini
                    result = genai.embed_content(
                        model=self.model,
                        content=batch,
                        task_type="retrieval_document",
                    )
                    return result["embedding"]

                try:
                    # Run in thread pool since genai is synchronous
                    batch_embeddings = await anyio.to_thread.run_sync(_embed_batch)
                    all_embeddings.extend(batch_embeddings)
                    logger.debug(f"Embedded batch {batch_num}/{total_batches}: {len(batch)} texts")
                except Exception as batch_err:
                    # 2026 Resilience: Batch-level failure recovery
                    logger.error(f"Batch {batch_num} failed: {batch_err}")
                    # If any batch fails, we return what we have so far or [] based on policy
                    # For now, following user's 2026 Resilience goal of handling partial failures
                    if not all_embeddings:
                        raise RuntimeError("Gemini embedding batch failed with no recoverable results") from batch_err
                    break # Return partial results so far to maintain partial availability

            return all_embeddings

        except Exception as e:
            logger.error(f"Gemini embedding generation failed: {e}")
            raise RuntimeError("Gemini embedding generation failed") from e

    async def embed_query(self, text: str) -> List[float]:
        """Generate embedding for a single query.
        
        Raises:
            RuntimeError: If embedding service is not available or generation fails.
        """
        if not self._available:
            raise RuntimeError("Gemini embedding service not available. Check GOOGLE_API_KEY configuration.")

        try:
            import google.generativeai as genai

            def _embed():
                result = genai.embed_content(
                    model=self.model,
                    content=text,
                    task_type="retrieval_query",
                )
                return result["embedding"]

            embedding = await anyio.to_thread.run_sync(_embed)
            return embedding if isinstance(embedding, list) else [embedding]

        except Exception as e:
            logger.error(f"Gemini query embedding failed: {e}")
            raise RuntimeError(f"Gemini query embedding failed: {e}") from e


class EmbeddingService:
    """Sentence Transformers embedding service (async-compatible fallback)."""

    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        try:
            from sentence_transformers import SentenceTransformer

            self.model = SentenceTransformer(model_name)
            self._available = True
        except ImportError:
            logger.warning("sentence-transformers not installed. Embeddings disabled.")
            self.model = None
            self._available = False
        except Exception as e:
            logger.warning(f"Failed to load sentence-transformers: {e}")
            self.model = None
            self._available = False

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for multiple documents (synchronous).
        
        Raises:
            RuntimeError: If embedding service is not available or generation fails.
        """
        if not texts:
            return []
        if not self._available or not self.model:
            raise RuntimeError("Embedding service not available. Check sentence-transformers installation.")
        try:
            embeddings = self.model.encode(texts)
            return embeddings.tolist()
        except Exception as e:
            logger.error(f"Embedding generation failed: {e}")
            raise RuntimeError(f"Embedding generation failed: {e}") from e

    async def embed_documents_async(self, texts: List[str]) -> List[List[float]]:
        """Async wrapper for embed_documents."""
        return await anyio.to_thread.run_sync(self.embed_documents, texts)

    def embed_query(self, text: str) -> List[float]:
        """Generate embedding for a single query (synchronous)."""
        results = self.embed_documents([text])
        return results[0] if results else []

    async def embed_query_async(self, text: str) -> List[float]:
        """Async wrapper for embed_query."""
        results = await self.embed_documents_async([text])
        return results[0] if results else []


class UnifiedEmbeddingService:
    """Unified embedding service with Gemini primary, sentence-transformers fallback."""

    def __init__(self):
        self.gemini = GeminiEmbeddingService()
        self.fallback = EmbeddingService()
        self._use_gemini = self.gemini._available

    async def embed_documents(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings using Gemini or fallback."""
        if self._use_gemini:
            try:
                embeddings = await self.gemini.embed_documents(texts)
                if embeddings:
                    return embeddings
                logger.warning("Gemini embeddings unavailable, using fallback")
            except Exception as e:
                logger.warning(f"Gemini embedding failed, using fallback: {e}")

        # Fallback to sentence-transformers (now async-compatible)
        return await self.fallback.embed_documents_async(texts)

    async def embed_query(self, text: str) -> List[float]:
        """Generate query embedding using Gemini or fallback."""
        if self._use_gemini:
            try:
                embedding = await self.gemini.embed_query(text)
                if embedding:
                    return embedding
                logger.warning("Gemini query embedding unavailable, using fallback")
            except Exception as e:
                logger.warning(f"Gemini query embedding failed, using fallback: {e}")

        return await self.fallback.embed_query_async(text)

    def embed_documents_sync(self, texts: List[str]) -> List[List[float]]:
        """Synchronously generate embeddings using Gemini or fallback."""
        if self._use_gemini:
            try:
                import google.generativeai as genai
                all_embeddings = []
                for i in range(0, len(texts), self.gemini.batch_size):
                    batch = texts[i : i + self.gemini.batch_size]
                    result = genai.embed_content(
                        model=self.gemini.model,
                        content=batch,
                        task_type="retrieval_document",
                    )
                    all_embeddings.extend(result["embedding"])
                if all_embeddings:
                    return all_embeddings
            except Exception as e:
                logger.warning(f"Gemini sync embedding failed, using fallback: {e}")

        # Fallback to sentence-transformers
        return self.fallback.embed_documents(texts)

    def embed_query_sync(self, text: str) -> List[float]:
        """Synchronously generate query embedding using Gemini or fallback."""
        if self._use_gemini:
            try:
                import google.generativeai as genai
                result = genai.embed_content(
                    model=self.gemini.model,
                    content=text,
                    task_type="retrieval_query",
                )
                embedding = result["embedding"]
                if embedding:
                    return embedding if isinstance(embedding, list) else [embedding]
            except Exception as e:
                logger.warning(f"Gemini sync query embedding failed, using fallback: {e}")

        return self.fallback.embed_query(text)

    @property
    def is_available(self) -> bool:
        """Check if any embedding service is available."""
        return self._use_gemini or self.fallback._available
    
    def close(self) -> None:
        """Release model resources for container cleanup."""
        self._gemini_client = None
        self.fallback = None
        logger.debug("UnifiedEmbeddingService cleaned up")


# Container-managed factory functions (replaces @lru_cache)
def get_embedding_service(container=None) -> UnifiedEmbeddingService:
    """Get embedding service from container.
    
    Container manages singleton lifecycle and reset.
    
    Args:
        container: Optional container for test isolation
        
    Returns:
        UnifiedEmbeddingService instance
    """
    c = container or get_container()
    return c.get("embedding_service")


def get_gemini_embedding_service(container=None) -> GeminiEmbeddingService:
    """Get Gemini embedding service from container.
    
    Args:
        container: Optional container for test isolation
        
    Returns:
        GeminiEmbeddingService instance
    """
    c = container or get_container()
    return c.get("gemini_embedding_service")
