import logging
from typing import Any

from backend.core.clients import get_chroma_client
from backend.core.config.settings import get_settings
from backend.domain.ai.vector_store.base import VectorDocument, VectorStore
from backend.domain.ai.vector_store.embeddings import (
    UnifiedEmbeddingService,
    get_embedding_service,
)

logger = logging.getLogger(__name__)


class ChromaVectorStore(VectorStore):
    def __init__(
        self,
        chroma_client=None,
        embedding_service: UnifiedEmbeddingService | None = None,
    ):
        # Use injected dependencies or fall back to global getters
        self.client = chroma_client or get_chroma_client()
        if not self.client:
            raise RuntimeError("ChromaDB client unavailable")

        settings = get_settings()
        self._embedding_service = embedding_service or get_embedding_service()

        # Bridge to Chroma's expected embedding function interface
        class ChromaEmbeddingWrapper:
            def name(self) -> str:
                return "default"

            def __call__(
                self, input: list[str] = None, texts: list[str] = None, **kwargs
            ) -> list[list[float]]:
                svc = embedding_service or get_embedding_service()
                target_input = input if input is not None else texts
                return svc.embed_documents_sync(target_input)

            def embed_query(self, text: str = None, input: str = None, **kwargs) -> list[float]:
                svc = embedding_service or get_embedding_service()
                # Handle either 'text' or 'input' keyword arg
                target_text = text if text is not None else input
                # If target_text is somehow a list, extract the first item
                if isinstance(target_text, list):
                    target_text = target_text[0]
                return svc.embed_documents_sync([target_text])[0]

            def embed_documents(
                self, texts: list[str] = None, input: list[str] = None, **kwargs
            ) -> list[list[float]]:
                svc = embedding_service or get_embedding_service()
                target_texts = texts if texts is not None else input
                return svc.embed_documents_sync(target_texts)

        self.collection = self.client.get_or_create_collection(
            name=settings.chroma_collection_name,
            embedding_function=ChromaEmbeddingWrapper(),
        )

    def add_documents(self, documents: list[VectorDocument]) -> int:
        if not documents:
            return 0

        ids = [doc.id for doc in documents]
        texts = [doc.text for doc in documents]
        metadatas = [doc.metadata for doc in documents]

        # Chroma handles embeddings internally via the function we passed
        self.collection.add(ids=ids, documents=texts, metadatas=metadatas)
        return len(documents)

    def query(
        self,
        query_text: str | None = None,
        query_embedding: list[float] | None = None,
        n_results: int = 3,
        filters: dict[str, Any] | None = None,
    ) -> list[VectorDocument]:
        """Query vector store with optional pre-computed embedding.

        Args:
            query_text: Text to search (ignored if query_embedding provided)
            query_embedding: Pre-computed embedding vector (optional)
            n_results: Maximum number of results
            filters: Optional metadata filters

        Returns:
            List of matching documents sorted by relevance
        """
        # Format ChromaDB multi-condition filters
        chroma_where = filters
        if filters and len(filters) > 1 and not any(k.startswith("$") for k in filters.keys()):
            chroma_where = {"$and": [{k: v} for k, v in filters.items()]}

        try:
            # If embedding provided, use it directly (bypass Chroma's internal embedding)
            if query_embedding is not None:
                results = self.collection.query(
                    query_embeddings=[query_embedding],
                    n_results=n_results,
                    where=chroma_where,
                )
            else:
                if query_text is None or not str(query_text).strip():
                    logger.warning("Chroma query missing both query_embedding and query_text")
                    return []
                # Fall back to text-based query
                results = self.collection.query(
                    query_texts=[query_text],
                    n_results=n_results,
                    where=chroma_where,
                )
        except Exception as e:
            logger.error(f"Chroma query failed: {e}")
            return []

        documents = []
        # Parse Chroma's column-oriented result
        if results["ids"]:
            count = len(results["ids"][0])
            for i in range(count):
                doc = VectorDocument(
                    id=results["ids"][0][i],
                    text=results["documents"][0][i],
                    metadata=results["metadatas"][0][i] if results["metadatas"] else {},
                    distance=results["distances"][0][i] if results["distances"] else None,
                )
                documents.append(doc)

        return documents

    def persist(self) -> None:
        # Chroma PersistentClient persists automatically, but explicit call for older versions
        pass
