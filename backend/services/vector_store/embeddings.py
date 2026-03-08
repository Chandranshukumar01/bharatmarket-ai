"""Embedding services for vector search.

Supports multiple embedding providers:
- Gemini (Google) - text-embedding-004 (free tier, primary)
- Sentence Transformers - all-MiniLM-L6-v2 (fallback)
"""

import logging
from functools import lru_cache
from typing import List, Optional

import anyio

from config.settings import get_settings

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
        """Generate embeddings for multiple documents with batching."""
        if not self._available:
            return []

        if not texts:
            return []

        try:
            import google.generativeai as genai

            all_embeddings = []

            # Process in batches (free tier: 100 per call)
            for i in range(0, len(texts), self.batch_size):
                batch = texts[i : i + self.batch_size]

                def _embed_batch():
                    result = genai.embed_content(
                        model=self.model,
                        content=batch,
                        task_type="retrieval_document",
                    )
                    return result["embedding"]

                # Run in thread pool since genai is synchronous
                batch_embeddings = await anyio.to_thread.run_sync(_embed_batch)
                all_embeddings.extend(batch_embeddings)

                logger.debug(
                    f"Embedded batch {i // self.batch_size + 1}: {len(batch)} texts"
                )

            return all_embeddings

        except Exception as e:
            logger.error(f"Gemini embedding generation failed: {e}")
            return []

    async def embed_query(self, text: str) -> List[float]:
        """Generate embedding for a single query."""
        if not self._available:
            return []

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
            return []


class EmbeddingService:
    """Sentence Transformers embedding service (fallback)."""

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
        """Generate embeddings for multiple documents."""
        if not self._available or not self.model:
            return []
        try:
            embeddings = self.model.encode(texts)
            return embeddings.tolist()
        except Exception as e:
            logger.error(f"Embedding generation failed: {e}")
            return []

    def embed_query(self, text: str) -> List[float]:
        """Generate embedding for a single query."""
        results = self.embed_documents([text])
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
            embeddings = await self.gemini.embed_documents(texts)
            if embeddings:
                return embeddings
            logger.warning("Gemini embedding failed, using fallback")

        # Fallback to sentence-transformers
        return self.fallback.embed_documents(texts)

    async def embed_query(self, text: str) -> List[float]:
        """Generate query embedding using Gemini or fallback."""
        if self._use_gemini:
            embedding = await self.gemini.embed_query(text)
            if embedding:
                return embedding
            logger.warning("Gemini query embedding failed, using fallback")

        return self.fallback.embed_query(text)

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


@lru_cache(maxsize=1)
def get_embedding_service() -> UnifiedEmbeddingService:
    """Get cached unified embedding service."""
    return UnifiedEmbeddingService()


@lru_cache(maxsize=1)
def get_gemini_embedding_service() -> GeminiEmbeddingService:
    """Get cached Gemini embedding service."""
    return GeminiEmbeddingService()
