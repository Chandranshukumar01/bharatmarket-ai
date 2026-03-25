"""Deep tests for ChromaVectorStore (2026 Agentic AI Edition)."""

import pytest
from unittest.mock import patch, MagicMock
from backend.services.vector_store.chroma_store import ChromaVectorStore
from backend.services.vector_store.base import VectorDocument

class TestChromaVectorStore:
    @pytest.fixture
    def mock_chroma_setup(self):
        with patch("backend.services.vector_store.chroma_store.get_chroma_client") as mock_get:
            mock_client = MagicMock()
            mock_collection = MagicMock()
            mock_client.get_or_create_collection.return_value = mock_collection
            mock_get.return_value = mock_client
            yield mock_get, mock_client, mock_collection

    def test_init_client_none_raises(self):
        with patch("backend.services.vector_store.chroma_store.get_chroma_client", return_value=None):
            with pytest.raises(RuntimeError, match="ChromaDB client unavailable"):
                ChromaVectorStore()

    def test_init_success(self, mock_chroma_setup):
        store = ChromaVectorStore()
        assert store.client is not None
        assert store.collection is not None

    def test_add_documents_empty(self, mock_chroma_setup):
        store = ChromaVectorStore()
        assert store.add_documents([]) == 0

    def test_add_documents_success(self, mock_chroma_setup):
        _, _, mock_coll = mock_chroma_setup
        store = ChromaVectorStore()
        docs = [VectorDocument(id="1", text="test")]
        assert store.add_documents(docs) == 1
        mock_coll.add.assert_called_once()

    def test_query_success_no_filters(self, mock_chroma_setup):
        _, _, mock_coll = mock_chroma_setup
        mock_coll.query.return_value = {
            "ids": [["id1"]], 
            "documents": [["t1"]], 
            "metadatas": [[{"source": "test"}]], 
            "distances": [[0.1]]
        }
        store = ChromaVectorStore()
        results = store.query("test")
        assert len(results) == 1
        assert results[0].id == "id1"

    def test_query_distance_parsing(self, mock_chroma_setup):
        _, _, mock_coll = mock_chroma_setup
        mock_coll.query.return_value = {
            "ids": [["id1"]], 
            "documents": [["t1"]], 
            "metadatas": [[{"source": "test"}]], 
            "distances": [[0.5]]
        }
        store = ChromaVectorStore()
        results = store.query("test")
        assert len(results) > 0
        assert results[0].distance == 0.5

    def test_query_no_distances_field(self, mock_chroma_setup):
        _, _, mock_coll = mock_chroma_setup
        mock_coll.query.return_value = {
            "ids": [["id1"]], 
            "documents": [["t1"]], 
            "metadatas": [[{"source": "test"}]], 
            "distances": None
        }
        store = ChromaVectorStore()
        results = store.query("test")
        assert len(results) > 0
        assert results[0].distance is None

    def test_query_exception_returns_empty(self, mock_chroma_setup):
        _, _, mock_coll = mock_chroma_setup
        mock_coll.query.side_effect = Exception("Fail")
        store = ChromaVectorStore()
        assert store.query("test") == []

    def test_chroma_embedding_wrapper_call(self, mock_chroma_setup):
        """Test ChromaEmbeddingWrapper bridge interface."""
        store = ChromaVectorStore()
        # Get the wrapper that was passed to get_or_create_collection
        wrapper = store.client.get_or_create_collection.call_args[1]["embedding_function"]
        # Mock the embedding service call
        with patch("backend.services.vector_store.chroma_store.get_embedding_service") as mock_get:
            mock_svc = MagicMock()
            mock_svc.embed_documents_sync.return_value = [[0.1, 0.2], [0.3, 0.4]]
            mock_get.return_value = mock_svc
            result = wrapper(["text1", "text2"])
            assert result == [[0.1, 0.2], [0.3, 0.4]]

    def test_persist_noop(self, mock_chroma_setup):
        """Test persist() is no-op for ChromaVectorStore."""
        _, _, mock_coll = mock_chroma_setup
        store = ChromaVectorStore()
        # Should not raise or do anything
        store.persist()
        # No assertions needed - just verifying no exception
