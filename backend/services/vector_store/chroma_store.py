from typing import List, Dict, Any, Optional
from backend.services.vector_store.base import VectorStore, VectorDocument
from backend.services.clients import get_chroma_client
from backend.services.vector_store.embeddings import get_embedding_service
from config.settings import get_settings
import logging

logger = logging.getLogger(__name__)

class ChromaVectorStore(VectorStore):
    def __init__(self):
        self.client = get_chroma_client()
        if not self.client:
            raise RuntimeError("ChromaDB client unavailable")
            
        settings = get_settings()
        embedding_service = get_embedding_service()
        
        # Bridge to Chroma's expected embedding function interface
        class ChromaEmbeddingWrapper:
            def __call__(self, input: List[str]) -> List[List[float]]:
                return embedding_service.embed_documents(input)
                
        self.collection = self.client.get_or_create_collection(
            name=settings.chroma_collection_name,
            embedding_function=ChromaEmbeddingWrapper()
        )

    def add_documents(self, documents: List[VectorDocument]) -> int:
        if not documents:
            return 0
            
        ids = [doc.id for doc in documents]
        texts = [doc.text for doc in documents]
        metadatas = [doc.metadata for doc in documents]
        
        # Chroma handles embeddings internally via the function we passed
        self.collection.add(
            ids=ids,
            documents=texts,
            metadatas=metadatas
        )
        return len(documents)

    def query(self, query_text: str, n_results: int = 3, filters: Optional[Dict[str, Any]] = None) -> List[VectorDocument]:
        try:
            results = self.collection.query(
                query_texts=[query_text],
                n_results=n_results,
                where=filters
            )
        except Exception as e:
            logger.error(f"Chroma query failed: {e}")
            return []
            
        documents = []
        # Parse Chroma's column-oriented result
        if results['ids']:
            count = len(results['ids'][0])
            for i in range(count):
                doc = VectorDocument(
                    id=results['ids'][0][i],
                    text=results['documents'][0][i],
                    metadata=results['metadatas'][0][i] if results['metadatas'] else {},
                    distance=results['distances'][0][i] if results['distances'] else None
                )
                documents.append(doc)
                
        return documents

    def persist(self) -> None:
        # Chroma PersistentClient persists automatically, but explicit call for older versions
        pass
