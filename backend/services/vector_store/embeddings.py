from typing import List, Optional
import logging
from functools import lru_cache

logger = logging.getLogger(__name__)

class EmbeddingService:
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
        if not self._available or not self.model:
            return []
        try:
            embeddings = self.model.encode(texts)
            return embeddings.tolist()
        except Exception as e:
            logger.error(f"Embedding generation failed: {e}")
            return []

    def embed_query(self, text: str) -> List[float]:
        results = self.embed_documents([text])
        return results[0] if results else []

@lru_cache(maxsize=1)
def get_embedding_service() -> EmbeddingService:
    return EmbeddingService()
