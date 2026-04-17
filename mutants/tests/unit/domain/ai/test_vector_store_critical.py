"""P0 Critical: Vector Store (Chroma) Business Logic Tests

Failure modes:
- Query failure → no context for LLM → bad campaigns
- Invalid query format → system crash
- Connection loss → all AI features fail
- Wrong similarity threshold → irrelevant context
"""

import pytest
from unittest.mock import patch, MagicMock


@pytest.mark.unit
class TestChromaVectorStoreCritical:
    """Test ChromaVectorStore class methods."""

    @pytest.mark.unit
    def test_chroma_store_init_requires_client(self):
        """P0: Should require ChromaDB client."""
        from backend.domain.ai.vector_store.chroma_store import ChromaVectorStore
        
        # Should raise when client unavailable
        with patch('backend.domain.ai.vector_store.chroma_store.get_chroma_client') as mock_get:
            mock_get.return_value = None
            
            with pytest.raises(RuntimeError, match="ChromaDB client unavailable"):
                ChromaVectorStore()

    @pytest.mark.unit
    def test_add_documents_returns_count(self):
        """P0: Should add documents and return count."""
        from backend.domain.ai.vector_store.chroma_store import ChromaVectorStore
        from apps.backend.domain.ai.vector_store.base import VectorDocument
        
        with patch('backend.domain.ai.vector_store.chroma_store.get_chroma_client') as mock_get:
            mock_client = MagicMock()
            mock_collection = MagicMock()
            mock_client.get_or_create_collection.return_value = mock_collection
            mock_get.return_value = mock_client
            
            store = ChromaVectorStore(chroma_client=mock_client)
            
            docs = [
                VectorDocument(id="1", text="Diwali campaign", metadata={"festival": "diwali"}),
                VectorDocument(id="2", text="Holi campaign", metadata={"festival": "holi"})
            ]
            
            result = store.add_documents(docs)
            
            assert result == 2
            mock_collection.add.assert_called_once()

    @pytest.mark.unit
    def test_add_documents_handles_empty_list(self):
        """P0: Should handle empty document list."""
        from backend.domain.ai.vector_store.chroma_store import ChromaVectorStore
        
        with patch('backend.domain.ai.vector_store.chroma_store.get_chroma_client') as mock_get:
            mock_client = MagicMock()
            mock_collection = MagicMock()
            mock_client.get_or_create_collection.return_value = mock_collection
            mock_get.return_value = mock_client
            
            store = ChromaVectorStore(chroma_client=mock_client)
            
            result = store.add_documents([])
            
            assert result == 0

    @pytest.mark.unit
    def test_query_returns_documents(self):
        """P0: Should query and return VectorDocuments."""
        from backend.domain.ai.vector_store.chroma_store import ChromaVectorStore
        
        with patch('backend.domain.ai.vector_store.chroma_store.get_chroma_client') as mock_get:
            mock_client = MagicMock()
            mock_collection = MagicMock()
            mock_collection.query.return_value = {
                "ids": [["1", "2"]],
                "documents": [["Diwali ideas", "Festival tips"]],
                "metadatas": [[{"festival": "diwali"}, {"festival": "diwali"}]],
                "distances": [[0.1, 0.2]]
            }
            mock_client.get_or_create_collection.return_value = mock_collection
            mock_get.return_value = mock_client
            
            store = ChromaVectorStore(chroma_client=mock_client)
            
            result = store.query(
                query_text="Diwali jewelry",
                n_results=5,
                filters={"festival": "diwali"}
            )
            
            assert len(result) == 2
            assert all(hasattr(r, 'text') for r in result)

    @pytest.mark.unit
    def test_query_handles_empty_results(self):
        """P0: Should handle empty query results."""
        from backend.domain.ai.vector_store.chroma_store import ChromaVectorStore
        
        with patch('backend.domain.ai.vector_store.chroma_store.get_chroma_client') as mock_get:
            mock_client = MagicMock()
            mock_collection = MagicMock()
            mock_collection.query.return_value = {
                "ids": [],
                "documents": [],
                "metadatas": [],
                "distances": []
            }
            mock_client.get_or_create_collection.return_value = mock_collection
            mock_get.return_value = mock_client
            
            store = ChromaVectorStore(chroma_client=mock_client)
            
            result = store.query(
                query_text="nonexistent topic",
                n_results=5
            )
            
            assert result == []

    @pytest.mark.unit
    def test_query_handles_exception(self):
        """P0: Should handle query exceptions gracefully.
        
        Tests line 89 - error handling.
        """
        from backend.domain.ai.vector_store.chroma_store import ChromaVectorStore
        
        with patch('backend.domain.ai.vector_store.chroma_store.get_chroma_client') as mock_get:
            mock_client = MagicMock()
            mock_collection = MagicMock()
            mock_collection.query.side_effect = Exception("Chroma query failed")
            mock_client.get_or_create_collection.return_value = mock_collection
            mock_get.return_value = mock_client
            
            store = ChromaVectorStore(chroma_client=mock_client)
            
            # Should return empty list on error
            result = store.query(query_text="test")
            
            assert result == []

    @pytest.mark.unit
    def test_query_with_precomputed_embedding(self):
        """P1: Should accept pre-computed embedding."""
        from backend.domain.ai.vector_store.chroma_store import ChromaVectorStore
        
        with patch('backend.domain.ai.vector_store.chroma_store.get_chroma_client') as mock_get:
            mock_client = MagicMock()
            mock_collection = MagicMock()
            mock_collection.query.return_value = {
                "ids": [["1"]],
                "documents": [["Test"]],
                "metadatas": [[{}]],
                "distances": [[0.1]]
            }
            mock_client.get_or_create_collection.return_value = mock_collection
            mock_get.return_value = mock_client
            
            store = ChromaVectorStore(chroma_client=mock_client)
            
            embedding = [0.1, 0.2, 0.3] * 100  # Fake embedding
            result = store.query(
                query_embedding=embedding,
                n_results=3
            )
            
            # Verify query was called with embeddings
            mock_collection.query.assert_called_once()
            call_kwargs = mock_collection.query.call_args[1]
            assert "query_embeddings" in call_kwargs

    @pytest.mark.unit
    def test_query_rejects_empty_text(self):
        """P1: Should reject empty query text."""
        from backend.domain.ai.vector_store.chroma_store import ChromaVectorStore
        
        with patch('backend.domain.ai.vector_store.chroma_store.get_chroma_client') as mock_get:
            mock_client = MagicMock()
            mock_collection = MagicMock()
            mock_client.get_or_create_collection.return_value = mock_collection
            mock_get.return_value = mock_client
            
            store = ChromaVectorStore(chroma_client=mock_client)
            
            # Should return empty list for empty/whitespace text
            result = store.query(query_text="   ")
            
            assert result == []
