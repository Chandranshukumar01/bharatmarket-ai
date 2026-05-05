"""Risk-based comprehensive tests for Chroma Store.

Risk Score: 0.98 (Vector store backbone - hidden system risk)
Focus: Document storage, querying, error handling, embedding integration
"""

import pytest
from unittest.mock import patch, MagicMock, Mock
from hypothesis import given, settings
import hypothesis.strategies as st
from apps.backend.domain.ai.vector_store.chroma_store import ChromaVectorStore
from apps.backend.domain.ai.vector_store.base import VectorDocument


# ============================================================================
# A. INITIALIZATION (CRITICAL)
# ============================================================================

class TestInitialization:
    """CRITICAL: Store must initialize correctly with dependencies."""

    def test_raises_when_chroma_unavailable(self):
        """
        BEHAVIOR_ID: VECTOR_144
        BEHAVIOR: BEHAVIOR_ID: VECTOR_079
        """
        with patch("apps.backend.domain.ai.vector_store.chroma_store.get_chroma_client") as mock_get:
            mock_get.return_value = None
            
            with pytest.raises(RuntimeError):
                ChromaVectorStore()
        assert True  # Verify exception was raised

    def test_initializes_with_injected_client(self):
        """
        BEHAVIOR_ID: VECTOR_145
        BEHAVIOR: BEHAVIOR_ID: VECTOR_080
        """
        mock_client = MagicMock()
        mock_client.get_or_create_collection.return_value = MagicMock()
        
        with patch("apps.backend.domain.ai.vector_store.chroma_store.get_embedding_service"):
            store = ChromaVectorStore(chroma_client=mock_client)
            
            assert store.client is mock_client

    def test_initializes_with_injected_embedding_service(self):
        """
        BEHAVIOR_ID: VECTOR_146
        BEHAVIOR: BEHAVIOR_ID: VECTOR_081
        """
        mock_client = MagicMock()
        mock_client.get_or_create_collection.return_value = MagicMock()
        mock_embedding = MagicMock()
        
        store = ChromaVectorStore(
            chroma_client=mock_client,
            embedding_service=mock_embedding
        )
        
        assert store._embedding_service is mock_embedding

    def test_creates_collection_on_init(self):
        """
        BEHAVIOR_ID: VECTOR_147
        BEHAVIOR: BEHAVIOR_ID: VECTOR_082
        """
        mock_client = MagicMock()
        mock_collection = MagicMock()
        mock_client.get_or_create_collection.return_value = mock_collection
        
        with patch("apps.backend.domain.ai.vector_store.chroma_store.get_embedding_service"):
            store = ChromaVectorStore(chroma_client=mock_client)
            
            mock_client.get_or_create_collection.assert_called_once()
            assert store.collection is mock_collection


# ============================================================================
# B. DOCUMENT ADDING (CRITICAL)
# ============================================================================

class TestDocumentAdding:
    """CRITICAL: Documents must be stored with embeddings."""

    def test_adds_documents_to_collection(self):
        """
        BEHAVIOR_ID: VECTOR_148
        BEHAVIOR: BEHAVIOR_ID: VECTOR_083
        """
        mock_client = MagicMock()
        mock_collection = MagicMock()
        mock_client.get_or_create_collection.return_value = mock_collection
        
        with patch("apps.backend.domain.ai.vector_store.chroma_store.get_embedding_service"):
            store = ChromaVectorStore(chroma_client=mock_client)
            
            docs = [
                VectorDocument(id="1", text="Test 1", metadata={"key": "val"}),
                VectorDocument(id="2", text="Test 2", metadata={"key": "val2"}),
            ]
            
            count = store.add_documents(docs)
            
            assert count == 2
            mock_collection.add.assert_called_once()

    def test_returns_zero_for_empty_list(self):
        """
        BEHAVIOR_ID: VECTOR_149
        BEHAVIOR: BEHAVIOR_ID: VECTOR_084
        """
        mock_client = MagicMock()
        mock_collection = MagicMock()
        mock_client.get_or_create_collection.return_value = mock_collection
        
        with patch("apps.backend.domain.ai.vector_store.chroma_store.get_embedding_service"):
            store = ChromaVectorStore(chroma_client=mock_client)
            
            count = store.add_documents([])
            
            assert count == 0
            mock_collection.add.assert_not_called()

    def test_extracts_ids_texts_metadata_correctly(self):
        """
        BEHAVIOR_ID: VECTOR_150
        BEHAVIOR: BEHAVIOR_ID: VECTOR_085
        """
        mock_client = MagicMock()
        mock_collection = MagicMock()
        mock_client.get_or_create_collection.return_value = mock_collection
        
        with patch("apps.backend.domain.ai.vector_store.chroma_store.get_embedding_service"):
            store = ChromaVectorStore(chroma_client=mock_client)
            
            docs = [
                VectorDocument(id="doc_1", text="Content 1", metadata={"city": "mumbai"}),
            ]
            
            store.add_documents(docs)
            
            call_args = mock_collection.add.call_args
            assert call_args.kwargs["ids"] == ["doc_1"]
            assert call_args.kwargs["documents"] == ["Content 1"]
            assert call_args.kwargs["metadatas"] == [{"city": "mumbai"}]


# ============================================================================
# C. QUERYING (CRITICAL)
# ============================================================================

class TestQuerying:
    """CRITICAL: Queries must return relevant documents."""

    def test_queries_by_text(self):
        """
        BEHAVIOR_ID: VECTOR_151
        BEHAVIOR: BEHAVIOR_ID: VECTOR_086
        """
        mock_client = MagicMock()
        mock_collection = MagicMock()
        mock_collection.query.return_value = {
            "ids": [["1", "2"]],
            "documents": [["Test 1", "Test 2"]],
            "metadatas": [[{"key": "val"}, {"key": "val2"}]],
            "distances": [[0.1, 0.2]]
        }
        mock_client.get_or_create_collection.return_value = mock_collection
        
        with patch("apps.backend.domain.ai.vector_store.chroma_store.get_embedding_service"):
            store = ChromaVectorStore(chroma_client=mock_client)
            
            results = store.query("test query", n_results=2)
            
            assert len(results) == 2
            mock_collection.query.assert_called_with(
                query_texts=["test query"],
                n_results=2,
                where=None
            )

    def test_queries_by_embedding(self):
        """
        BEHAVIOR_ID: VECTOR_152
        BEHAVIOR: BEHAVIOR_ID: VECTOR_087
        """
        mock_client = MagicMock()
        mock_collection = MagicMock()
        mock_collection.query.return_value = {
            "ids": [["1"]],
            "documents": [["Test"]],
            "metadatas": [[{}]],
            "distances": [[0.1]]
        }
        mock_client.get_or_create_collection.return_value = mock_collection
        
        with patch("apps.backend.domain.ai.vector_store.chroma_store.get_embedding_service"):
            store = ChromaVectorStore(chroma_client=mock_client)
            
            embedding = [0.1, 0.2, 0.3]
            results = store.query(query_embedding=embedding, n_results=1)
            
            assert len(results) == 1
            mock_collection.query.assert_called_with(
                query_embeddings=[embedding],
                n_results=1,
                where=None
            )

    def test_chroma_applies_metadata_filters(self):
        """
        BEHAVIOR_ID: VECTOR_153
        BEHAVIOR: BEHAVIOR_ID: VECTOR_088
        """
        mock_client = MagicMock()
        mock_collection = MagicMock()
        mock_collection.query.return_value = {"ids": [], "documents": [], "metadatas": [], "distances": []}
        mock_client.get_or_create_collection.return_value = mock_collection
        
        with patch("apps.backend.domain.ai.vector_store.chroma_store.get_embedding_service"):
            store = ChromaVectorStore(chroma_client=mock_client)
            
            filters = {"city": "mumbai", "festival": "diwali"}
            store.query("test", n_results=3, filters=filters)
            
            call_args = mock_collection.query.call_args
            assert call_args.kwargs["where"] == filters

    def test_returns_empty_on_error(self):
        """
        BEHAVIOR_ID: VECTOR_154
        BEHAVIOR: BEHAVIOR_ID: VECTOR_089
        """
        mock_client = MagicMock()
        mock_collection = MagicMock()
        mock_collection.query.side_effect = Exception("Query failed")
        mock_client.get_or_create_collection.return_value = mock_collection
        
        with patch("apps.backend.domain.ai.vector_store.chroma_store.get_embedding_service"):
            store = ChromaVectorStore(chroma_client=mock_client)
            
            results = store.query("test")
            
            assert results == []

    def test_returns_empty_when_no_results(self):
        """
        BEHAVIOR_ID: VECTOR_155
        BEHAVIOR: BEHAVIOR_ID: VECTOR_090
        """
        mock_client = MagicMock()
        mock_collection = MagicMock()
        mock_collection.query.return_value = {"ids": [[]], "documents": [[]], "metadatas": [[]], "distances": [[]]}
        mock_client.get_or_create_collection.return_value = mock_collection
        
        with patch("apps.backend.domain.ai.vector_store.chroma_store.get_embedding_service"):
            store = ChromaVectorStore(chroma_client=mock_client)
            
            results = store.query("obscure query")
            
            assert results == []

    def test_warns_on_empty_query(self):
        """
        BEHAVIOR_ID: VECTOR_156
        BEHAVIOR: BEHAVIOR_ID: VECTOR_091
        """
        mock_client = MagicMock()
        mock_collection = MagicMock()
        mock_client.get_or_create_collection.return_value = mock_collection
        
        with patch("apps.backend.domain.ai.vector_store.chroma_store.logger") as mock_logger:
            with patch("apps.backend.domain.ai.vector_store.chroma_store.get_embedding_service"):
                store = ChromaVectorStore(chroma_client=mock_client)
                
                results = store.query("")
                
                mock_logger.warning.assert_called()
                assert results == []


# ============================================================================
# D. EMBEDDING INTEGRATION
# ============================================================================

class TestEmbeddingIntegration:
    """HIGH: Must integrate with embedding service correctly."""

    def test_uses_embedding_wrapper(self):
        """
        BEHAVIOR_ID: VECTOR_157
        BEHAVIOR: BEHAVIOR_ID: VECTOR_092
        """
        mock_client = MagicMock()
        mock_collection = MagicMock()
        mock_client.get_or_create_collection.return_value = mock_collection
        
        with patch("apps.backend.domain.ai.vector_store.chroma_store.get_embedding_service") as mock_emb:
            mock_emb.return_value.embed_documents_sync.return_value = [[0.1, 0.2]]
            
            store = ChromaVectorStore(chroma_client=mock_client)
            
            # The wrapper should be passed to collection
            call_args = mock_client.get_or_create_collection.call_args
            assert "embedding_function" in call_args.kwargs


# ============================================================================
# E. EDGE CASES
# ============================================================================

class TestEdgeCases:
    """HIGH: Must handle edge cases gracefully."""

    def test_chroma_handles_unicode_content(self):
        """
        BEHAVIOR_ID: VECTOR_158
        BEHAVIOR: BEHAVIOR_ID: VECTOR_093
        """
        mock_client = MagicMock()
        mock_collection = MagicMock()
        mock_client.get_or_create_collection.return_value = mock_collection
        
        with patch("apps.backend.domain.ai.vector_store.chroma_store.get_embedding_service"):
            store = ChromaVectorStore(chroma_client=mock_client)
            
            docs = [
                VectorDocument(id="1", text="दीवाली की शुभकामनाएं", metadata={}),
            ]
            
            count = store.add_documents(docs)
            
            assert count == 1

    def test_chroma_handles_very_long_text(self):
        """
        BEHAVIOR_ID: VECTOR_159
        BEHAVIOR: BEHAVIOR_ID: VECTOR_094
        """
        mock_client = MagicMock()
        mock_collection = MagicMock()
        mock_client.get_or_create_collection.return_value = mock_collection
        
        with patch("apps.backend.domain.ai.vector_store.chroma_store.get_embedding_service"):
            store = ChromaVectorStore(chroma_client=mock_client)
            
            docs = [
                VectorDocument(id="1", text="x" * 10000, metadata={}),
            ]
            
            count = store.add_documents(docs)
            
            assert count == 1


# ============================================================================
# F. CONTRACT TESTS
# ============================================================================

class TestContractCompliance:
    """API contract stability."""

    def test_chroma_add_documents_returns_int(self):
        """
        BEHAVIOR_ID: VECTOR_160
        BEHAVIOR: BEHAVIOR_ID: VECTOR_095
        """
        mock_client = MagicMock()
        mock_collection = MagicMock()
        mock_client.get_or_create_collection.return_value = mock_collection
        
        with patch("apps.backend.domain.ai.vector_store.chroma_store.get_embedding_service"):
            store = ChromaVectorStore(chroma_client=mock_client)
            
            result = store.add_documents([])
            
            assert isinstance(result, int)

    def test_chroma_query_returns_list(self):
        """
        BEHAVIOR_ID: VECTOR_161
        BEHAVIOR: BEHAVIOR_ID: VECTOR_096
        """
        mock_client = MagicMock()
        mock_collection = MagicMock()
        mock_collection.query.return_value = {"ids": [], "documents": [], "metadatas": [], "distances": []}
        mock_client.get_or_create_collection.return_value = mock_collection
        
        with patch("apps.backend.domain.ai.vector_store.chroma_store.get_embedding_service"):
            store = ChromaVectorStore(chroma_client=mock_client)
            
            result = store.query("test")
            
            assert isinstance(result, list)
