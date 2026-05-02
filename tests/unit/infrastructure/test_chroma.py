"""Tests for ChromaVectorStore — document operations, query, error handling."""

import pytest
from unittest.mock import MagicMock, patch


@pytest.mark.unit
class TestChromaVectorStore:
    """Tests for ChromaVectorStore implementation."""

    def _make_store(self):
        """Helper: create a ChromaVectorStore with mocked dependencies."""
        from backend.domain.ai.vector_store.chroma_store import ChromaVectorStore

        mock_client = MagicMock()
        mock_collection = MagicMock()
        mock_client.get_or_create_collection.return_value = mock_collection
        mock_embedding_service = MagicMock()

        store = ChromaVectorStore(
            chroma_client=mock_client,
            embedding_service=mock_embedding_service,
        )
        return store, mock_collection

    @pytest.mark.unit
    def test_initialization_default(self):
        """Test initialization with default (global) dependencies."""
        from backend.domain.ai.vector_store.chroma_store import ChromaVectorStore

        with (
            patch(
                "backend.domain.ai.vector_store.chroma_store.get_chroma_client"
            ) as mock_gc,
            patch(
                "backend.domain.ai.vector_store.chroma_store.get_embedding_service"
            ) as mock_ge,
            patch(
                "backend.domain.ai.vector_store.chroma_store.get_settings"
            ) as mock_gs,
        ):
            mock_client = MagicMock()
            mock_gc.return_value = mock_client
            mock_ge.return_value = MagicMock()
            mock_gs.return_value.chroma_collection_name = "test"

            store = ChromaVectorStore()

            assert store.client is mock_client
            assert store.collection is not None

    @pytest.mark.unit
    def test_initialization_injected(self):
        """Test initialization with injected dependencies."""
        store, _ = self._make_store()

        assert store.client is not None
        assert store._embedding_service is not None
        assert store.collection is not None

    @pytest.mark.unit
    def test_client_unavailable_raises(self):
        """Test RuntimeError when chroma client is None."""
        from backend.domain.ai.vector_store.chroma_store import ChromaVectorStore

        with patch(
            "backend.domain.ai.vector_store.chroma_store.get_chroma_client",
            return_value=None,
        ):
            with pytest.raises(RuntimeError, match="ChromaDB client unavailable"):
                ChromaVectorStore()

    @pytest.mark.unit
    def test_add_documents(self):
        """Test adding documents to collection."""
        from backend.domain.ai.vector_store.base import VectorDocument

        store, mock_collection = self._make_store()

        docs = [
            VectorDocument(id="d1", text="Hello", metadata={"k": "v1"}),
            VectorDocument(id="d2", text="World", metadata={"k": "v2"}),
        ]

        result = store.add_documents(docs)

        assert result == 2
        mock_collection.add.assert_called_once_with(
            ids=["d1", "d2"],
            documents=["Hello", "World"],
            metadatas=[{"k": "v1"}, {"k": "v2"}],
        )

    @pytest.mark.unit
    def test_add_documents_empty(self):
        """Test adding empty list returns 0."""
        store, mock_collection = self._make_store()

        assert store.add_documents([]) == 0
        mock_collection.add.assert_not_called()

    @pytest.mark.unit
    def test_query_by_text(self):
        """Test querying by text."""
        store, mock_collection = self._make_store()

        mock_collection.query.return_value = {
            "ids": [["d1", "d2"]],
            "documents": [["Doc 1", "Doc 2"]],
            "metadatas": [[{"src": "a"}, {"src": "b"}]],
            "distances": [[0.1, 0.2]],
        }

        results = store.query(query_text="test query", n_results=2)

        assert len(results) == 2
        assert results[0].id == "d1"
        assert results[0].text == "Doc 1"
        assert results[0].distance == 0.1
        mock_collection.query.assert_called_once()

    @pytest.mark.unit
    def test_query_by_embedding(self):
        """Test querying by pre-computed embedding."""
        store, mock_collection = self._make_store()

        mock_collection.query.return_value = {
            "ids": [["d1"]],
            "documents": [["Doc 1"]],
            "metadatas": [[{"src": "a"}]],
            "distances": [[0.05]],
        }

        results = store.query(query_embedding=[0.1, 0.2, 0.3], n_results=1)

        assert len(results) == 1
        assert results[0].distance == 0.05
        mock_collection.query.assert_called_once_with(
            query_embeddings=[[0.1, 0.2, 0.3]],
            n_results=1,
            where=None,
        )

    @pytest.mark.unit
    def test_query_empty_text_returns_empty(self):
        """Test querying with empty text returns empty list."""
        store, _ = self._make_store()

        results = store.query(query_text="")
        assert results == []

    @pytest.mark.unit
    def test_query_with_filters_chroma(self):
        """Test querying with metadata filters."""
        store, mock_collection = self._make_store()

        mock_collection.query.return_value = {
            "ids": [["d1"]],
            "documents": [["Filtered"]],
            "metadatas": [[{"cat": "important"}]],
            "distances": [[0.1]],
        }

        results = store.query(query_text="test", filters={"cat": "important"})

        assert len(results) == 1
        assert results[0].metadata["cat"] == "important"

    @pytest.mark.unit
    def test_query_error_returns_empty(self):
        """Test that query errors are caught and return empty list."""
        store, mock_collection = self._make_store()

        mock_collection.query.side_effect = Exception("Search error")

        results = store.query(query_text="test")
        assert results == []

    @pytest.mark.unit
    def test_persist_is_noop(self):
        """Test that persist() is a no-op (Chroma auto-persists)."""
        store, _ = self._make_store()
        store.persist()  # should not raise

    @pytest.mark.unit
    def test_collection_creation_error(self):
        """Test error during collection creation is propagated."""
        from backend.domain.ai.vector_store.chroma_store import ChromaVectorStore

        mock_client = MagicMock()
        mock_client.get_or_create_collection.side_effect = Exception("Collection error")

        with pytest.raises(Exception, match="Collection error"):
            ChromaVectorStore(
                chroma_client=mock_client,
                embedding_service=MagicMock(),
            )
