import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np

from backend.domain.ai.vector_store.base import VectorDocument, VectorStore
from backend.domain.ai.vector_store.embeddings import get_embedding_service

logger = logging.getLogger(__name__)


class MemoryVectorStore(VectorStore):
    def __init__(self, persist_path: str = "data/vector_store.json"):
        self.persist_path = Path(persist_path)
        self.documents: List[VectorDocument] = []
        self.embeddings: Optional[np.ndarray] = None
        self._load()

    def add_documents(self, documents: List[VectorDocument]) -> int:
        service = get_embedding_service()
        texts = [doc.text for doc in documents]
        new_embeddings = service.embed_documents_sync(texts)

        if not new_embeddings:
            logger.warning(
                "No embeddings generated. Documents added without vector search capability."
            )
            # Still add docs, but they won't be searchable by vector
            self.documents.extend(documents)
            return len(documents)

        # Assign embeddings to docs
        for i, doc in enumerate(documents):
            doc.embedding = new_embeddings[i]

        self.documents.extend(documents)

        # Update numpy array
        new_emb_array = np.array(new_embeddings)
        if self.embeddings is None:
            self.embeddings = new_emb_array
        else:
            self.embeddings = np.vstack([self.embeddings, new_emb_array])

        self.persist()
        return len(documents)

    def query(
        self,
        query_text: str,
        n_results: int = 3,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[VectorDocument]:
        if self.embeddings is None or len(self.documents) == 0:
            return []

        service = get_embedding_service()
        query_vec = service.embed_query_sync(query_text)

        if not query_vec:
            return []

        # Cosine Similarity
        # A . B / ||A|| ||B||
        query_vec = np.array(query_vec)
        norm_q = np.linalg.norm(query_vec)
        norm_docs = np.linalg.norm(self.embeddings, axis=1)

        # Avoid division by zero
        norm_docs[norm_docs == 0] = 1e-10
        if norm_q == 0:
            return []

        similarities = np.dot(self.embeddings, query_vec) / (norm_docs * norm_q)

        # Get top indices
        top_indices = np.argsort(similarities)[::-1]

        results = []
        count = 0
        for idx in top_indices:
            if count >= n_results:
                break

            doc = self.documents[idx]

            # Apply filters
            if filters:
                match = True
                for k, v in filters.items():
                    if doc.metadata.get(k) != v:
                        match = False
                        break
                if not match:
                    continue

            doc.distance = (
                1.0 - similarities[idx]
                # Convert similarity to distance-like metric (smaller is better usually,
                # but here 0 is perfect match?)
            )
            # Actually Chroma returns distance (L2 usually). Cosine distance = 1 -
            # cosine similarity.
            results.append(doc)
            count += 1

        return results

    def persist(self) -> None:
        data = [
            {
                "id": doc.id,
                "text": doc.text,
                "metadata": doc.metadata,
                "embedding": doc.embedding,  # Serialize embedding list
            }
            for doc in self.documents
        ]

        # Ensure dir exists
        self.persist_path.parent.mkdir(parents=True, exist_ok=True)

        with open(self.persist_path, "w", encoding="utf-8") as f:
            json.dump(data, f)

    def _load(self) -> None:
        if not self.persist_path.exists():
            return

        try:
            with open(self.persist_path, "r", encoding="utf-8") as f:
                data = json.load(f)

            docs = []
            valid_embeddings = []

            for item in data:
                doc = VectorDocument(
                    id=item["id"],
                    text=item["text"],
                    metadata=item["metadata"],
                    embedding=item.get("embedding"),
                )
                docs.append(doc)
                if doc.embedding:
                    valid_embeddings.append(doc.embedding)

            self.documents = docs
            if valid_embeddings:
                self.embeddings = np.array(valid_embeddings)

        except Exception as e:
            logger.error(f"Failed to load memory store: {e}")

    def get_document_by_id(self, doc_id: str) -> Optional[VectorDocument]:
        """Retrieve a document by its ID."""
        for doc in self.documents:
            if doc.id == doc_id:
                return doc
        return None

    def clear(self) -> None:
        """Clear all documents and embeddings."""
        self.documents = []
        self.embeddings = None
