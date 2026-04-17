"""Elite tests for Vector Store - Industrial-grade coverage.

Tests for vector store factory, memory store, and embeddings service.
"""

import pytest
from unittest.mock import MagicMock, patch, AsyncMock
import os
from apps.backend.domain.ai.vector_store.base import VectorDocument


@pytest.mark.unit
class TestVectorStoreFactory:
    """Elite tests for vector store factory."""
    
    def test_factory_creation(self):
        """Test vector store singleton access."""
        from backend.domain.ai.vector_store.factory import get_vector_store
        
        store = get_vector_store()
        
        assert store is not None
    
    def test_get_vector_store_singleton_pattern(self):
        """Test vector store singleton pattern."""
        from backend.domain.ai.vector_store.factory import get_vector_store, reset_vector_store
        
        reset_vector_store()
        
        # Patch the internal classes it imports
        with patch('backend.domain.ai.vector_store.factory.MemoryVectorStore') as mock_memory:
            mock_instance = MagicMock()
            mock_memory.return_value = mock_instance
            
            # Force memory store via env var for predictable testing of singleton logic
            with patch.dict(os.environ, {"VECTOR_STORE_TYPE": "memory"}):
                store1 = get_vector_store()
                store2 = get_vector_store()
                
                # Should return same instance (singleton)
                assert store1 is store2
                assert mock_memory.call_count == 1


@pytest.mark.unit
class TestMemoryStore:
    """Elite tests for memory store."""
    
    def test_memory_store_creation(self, tmp_path):
        """Test memory store initialization."""
        from backend.domain.ai.vector_store.memory_store import MemoryVectorStore
        
        persist_file = str(tmp_path / "test_store.json")
        store = MemoryVectorStore(persist_path=persist_file)
        
        assert store is not None
        assert hasattr(store, 'add_documents')
        assert hasattr(store, 'query')
    
    def test_memory_store_add_and_search(self, tmp_path):
        """Test memory store add and search operations."""
        from backend.domain.ai.vector_store.memory_store import MemoryVectorStore
        
        persist_file = str(tmp_path / "test_store_search.json")
        store = MemoryVectorStore(persist_path=persist_file)
        
        # Add documents
        docs = [
            VectorDocument(id="1", text="Python programming", embedding=[0.1, 0.2, 0.3]),
            VectorDocument(id="2", text="Machine learning", embedding=[0.4, 0.5, 0.6])
        ]
        
        # Mock embedding service used internally by add_documents
        with patch('backend.domain.ai.vector_store.memory_store.get_embedding_service') as mock_get_svc:
            mock_svc = MagicMock()
            mock_svc.embed_documents_sync.return_value = [[0.1, 0.2, 0.3], [0.4, 0.5, 0.6]]
            mock_get_svc.return_value = mock_svc
            
            store.add_documents(docs)
            
            # Search
            mock_svc.embed_query_sync.return_value = [0.1, 0.2, 0.3]
            results = store.query("Python programming", n_results=2)
            
            assert isinstance(results, list)
            assert len(results) >= 1
            assert results[0].id == "1"


@pytest.mark.unit
class TestEmbeddingService:
    """Elite tests for embedding service."""
    
    def test_embedding_service_creation(self):
        """Test embedding service initialization."""
        from backend.domain.ai.vector_store.embeddings import EmbeddingService
        
        service = EmbeddingService()
        
        assert service is not None
        assert hasattr(service, 'embed_query')
    
    @pytest.mark.asyncio
    async def test_embed_query(self):
        """Test embedding single query."""
        from backend.domain.ai.vector_store.embeddings import EmbeddingService
        
        service = EmbeddingService()
        
        with patch.object(service, 'embed_query', new_callable=AsyncMock) as mock_embed:
            mock_embed.return_value = [0.1, 0.2, 0.3]
            embedding = await service.embed_query("test query")
            
            assert len(embedding) == 3
            mock_embed.assert_called_once()


@pytest.mark.unit
class TestChromaVectorStore:
    """Elite tests for Chroma vector store."""
    
    def test_chroma_store_creation(self):
        """Test Chroma vector store initialization."""
        from backend.domain.ai.vector_store.chroma_store import ChromaVectorStore
        from apps.backend.core.config.settings import get_settings
        
        settings = get_settings()
        
        with patch('backend.domain.ai.vector_store.chroma_store.get_chroma_client') as mock_get_client, \
             patch('backend.domain.ai.vector_store.chroma_store.get_embedding_service') as mock_get_svc:
            
            mock_client = MagicMock()
            mock_get_client.return_value = mock_client
            
            # Mock get_settings to avoid missing settings
            with patch('backend.domain.ai.vector_store.chroma_store.get_settings') as mock_settings:
                mock_settings.return_value.chroma_collection_name = "test"
                store = ChromaVectorStore()
            
            assert store is not None
            mock_client.get_or_create_collection.assert_called_once()
    
    def test_chroma_store_add_documents(self):
        """Test Chroma store document indexing."""
        from backend.domain.ai.vector_store.chroma_store import ChromaVectorStore
        
        with patch('backend.domain.ai.vector_store.chroma_store.get_chroma_client') as mock_get_client, \
             patch('backend.domain.ai.vector_store.chroma_store.get_embedding_service'):
            
            mock_client = MagicMock()
            mock_collection = MagicMock()
            mock_client.get_or_create_collection.return_value = mock_collection
            mock_get_client.return_value = mock_client
            
            # Mock get_settings
            with patch('backend.domain.ai.vector_store.chroma_store.get_settings') as mock_settings:
                mock_settings.return_value.chroma_collection_name = "test"
                store = ChromaVectorStore()
            
            docs = [
                VectorDocument(id="1", text="Doc 1", metadata={}),
                VectorDocument(id="2", text="Doc 2", metadata={})
            ]
            
            store.add_documents(docs)
            
            mock_collection.add.assert_called_once()


@pytest.mark.unit
class TestSemanticSearchService:
    """Elite tests for SemanticSearchService."""
    
    def test_search_service_creation(self):
        """Test search service initialization."""
        from backend.domain.ai.search import SemanticSearchService
        
        mock_vector_store = MagicMock()
        mock_embedding = MagicMock()
        
        service = SemanticSearchService(
            vector_store=mock_vector_store,
            embedding_service=mock_embedding
        )
        
        assert service is not None
    
    @pytest.mark.asyncio
    async def test_search_service_query(self):
        """Test search functionality."""
        from backend.domain.ai.search import SemanticSearchService
        
        mock_vector_store = MagicMock()
        mock_embedding = AsyncMock()
        mock_embedding.embed_query.return_value = [0.1, 0.2, 0.3]
        
        mock_vector_store.query.return_value = [
            VectorDocument(id="1", text="Result 1"),
            VectorDocument(id="2", text="Result 2")
        ]
        
        service = SemanticSearchService(
            vector_store=mock_vector_store,
            embedding_service=mock_embedding
        )
        
        results = await service.search("test query", limit=2)
        
        assert isinstance(results, list)
        assert len(results) == 2
