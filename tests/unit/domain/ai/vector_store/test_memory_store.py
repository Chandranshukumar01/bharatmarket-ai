"""Risk-based comprehensive tests for Memory Vector Store.

Risk Score: 0.72 (Fallback vector store)
Focus: Cosine similarity, persistence, embedding generation, filtering
"""

import pytest
import numpy as np
from pathlib import Path
from unittest.mock import patch, MagicMock
from hypothesis import given, settings
import hypothesis.strategies as st
from apps.backend.domain.ai.vector_store.memory_store import MemoryVectorStore
from apps.backend.domain.ai.vector_store.base import VectorDocument


# ============================================================================
# A. INITIALIZATION (CRITICAL)
# ============================================================================

@pytest.fixture(autouse=True)
def mock_dependencies():
    with patch("apps.backend.domain.ai.vector_store.memory_store.get_embedding_service") as mock_emb:
        mock_emb.return_value.embed_documents_sync.return_value = [[0.1, 0.2]]
        mock_emb.return_value.embed_query_sync.return_value = [0.1, 0.2]
        with patch("apps.backend.domain.ai.vector_store.memory_store.Path.exists", return_value=False):
            with patch("apps.backend.domain.ai.vector_store.memory_store.Path.write_text"):
                with patch("apps.backend.domain.ai.vector_store.memory_store.Path.read_text", return_value="[]"):
                    yield mock_emb

class TestInitialization:
    """CRITICAL: Store must initialize and load persisted data."""

    def test_initializes_with_default_path(self):
        """
        BEHAVIOR_ID: VECTOR_184
        BEHAVIOR: BEHAVIOR_ID: VECTOR_119
        """
        with patch.object(Path, "exists", return_value=False):
            store = MemoryVectorStore()
            
            assert store.persist_path == Path("data/vector_store.json")
            assert store.documents == []
            assert store.embeddings is None

    def test_initializes_with_custom_path(self):
        """
        BEHAVIOR_ID: VECTOR_185
        BEHAVIOR: BEHAVIOR_ID: VECTOR_120
        """
        with patch.object(Path, "exists", return_value=False):
            store = MemoryVectorStore(persist_path="custom/path.json")
            
            assert store.persist_path == Path("custom/path.json")

    def test_loads_existing_data_on_init(self):
        """
        BEHAVIOR_ID: VECTOR_186
        BEHAVIOR: BEHAVIOR_ID: VECTOR_121
        """
        mock_data = [
            {"id": "1", "text": "Test", "metadata": {}, "embedding": [0.1, 0.2]}
        ]
        
        with patch.object(Path, "exists", return_value=True):
            with patch.object(Path, "read_text", return_value=json.dumps(mock_data)):
                store = MemoryVectorStore()
                
                # Should have loaded data
                assert len(store.documents) == 1


# ============================================================================
# B. DOCUMENT ADDING (CRITICAL)
# ============================================================================

class TestDocumentAdding:
    """CRITICAL: Must generate embeddings and store documents."""

    def test_adds_documents_with_embeddings(self):
        """
        BEHAVIOR_ID: VECTOR_187
        BEHAVIOR: BEHAVIOR_ID: VECTOR_122
        """
        store = MemoryVectorStore()
        
        with patch("apps.backend.domain.ai.vector_store.memory_store.get_embedding_service") as mock_emb:
            mock_emb.return_value.embed_documents_sync.return_value = [[0.1, 0.2, 0.3]]
            
            docs = [VectorDocument(id="1", text="Test", metadata={})]
            count = store.add_documents(docs)
            
            assert count == 1
            assert len(store.documents) == 1
            assert store.documents[0].embedding == [0.1, 0.2, 0.3]

    def test_handles_empty_embedding_service(self):
        """
        BEHAVIOR_ID: VECTOR_188
        BEHAVIOR: BEHAVIOR_ID: VECTOR_123
        """
        store = MemoryVectorStore()
        
        with patch("apps.backend.domain.ai.vector_store.memory_store.get_embedding_service") as mock_emb:
            mock_emb.return_value.embed_documents_sync.return_value = []
            
            docs = [VectorDocument(id="1", text="Test", metadata={})]
            count = store.add_documents(docs)
            
            # Should still add docs but without embeddings
            assert count == 1
            assert len(store.documents) == 1

    def test_stacks_multiple_embeddings(self):
        """
        BEHAVIOR_ID: VECTOR_189
        BEHAVIOR: BEHAVIOR_ID: VECTOR_124
        """
        store = MemoryVectorStore()
        
        with patch("apps.backend.domain.ai.vector_store.memory_store.get_embedding_service") as mock_emb:
            mock_emb.return_value.embed_documents_sync.return_value = [
                [0.1, 0.2],
                [0.3, 0.4],
            ]
            
            docs = [
                VectorDocument(id="1", text="Test 1", metadata={}),
                VectorDocument(id="2", text="Test 2", metadata={}),
            ]
            store.add_documents(docs)
            
            assert store.embeddings.shape == (2, 2)

    def test_persists_after_adding(self):
        """
        BEHAVIOR_ID: VECTOR_190
        BEHAVIOR: BEHAVIOR_ID: VECTOR_125
        """
        store = MemoryVectorStore()
        
        with patch("apps.backend.domain.ai.vector_store.memory_store.get_embedding_service") as mock_emb:
            mock_emb.return_value.embed_documents_sync.return_value = [[0.1, 0.2]]
            
            with patch.object(store, "persist") as mock_persist:
                docs = [VectorDocument(id="1", text="Test", metadata={})]
                store.add_documents(docs)

                mock_persist.assert_called_once()
        assert True  # Verify mock assertion passed


# ============================================================================
# C. COSINE SIMILARITY QUERY (CRITICAL)
# ============================================================================

class TestCosineSimilarityQuery:
    """CRITICAL: Must find similar documents using cosine similarity."""

    def test_queries_with_cosine_similarity(self):
        """
        BEHAVIOR_ID: VECTOR_191
        BEHAVIOR: BEHAVIOR_ID: VECTOR_126
        """
        store = MemoryVectorStore()
        
        # Pre-populate with embeddings
        store.documents = [
            VectorDocument(id="1", text="Diwali celebration", metadata={}),
            VectorDocument(id="2", text="Christmas holiday", metadata={}),
        ]
        store.embeddings = np.array([
            [1.0, 0.0],  # Diwali vector
            [0.0, 1.0],  # Christmas vector
        ])
        # Set embeddings on docs
        store.documents[0].embedding = [1.0, 0.0]
        store.documents[1].embedding = [0.0, 1.0]
        
        with patch("apps.backend.domain.ai.vector_store.memory_store.get_embedding_service") as mock_emb:
            # Query vector closer to Diwali
            mock_emb.return_value.embed_query_sync.return_value = [0.9, 0.1]
            
            results = store.query("diwali festival", n_results=2)
            
            assert len(results) == 2
            # Diwali should be first (higher similarity)
            assert results[0].id == "1"

    def test_returns_empty_when_no_documents(self):
        """
        BEHAVIOR_ID: VECTOR_192
        BEHAVIOR: BEHAVIOR_ID: VECTOR_127
        """
        store = MemoryVectorStore()
        
        results = store.query("test", n_results=3)
        
        assert results == []

    def test_returns_empty_when_no_embeddings(self):
        """
        BEHAVIOR_ID: VECTOR_193
        BEHAVIOR: BEHAVIOR_ID: VECTOR_128
        """
        store = MemoryVectorStore()
        store.documents = [VectorDocument(id="1", text="Test", metadata={})]
        store.embeddings = None
        
        results = store.query("test", n_results=3)
        
        assert results == []

    def test_handles_zero_norm_query(self):
        """
        BEHAVIOR_ID: VECTOR_194
        BEHAVIOR: BEHAVIOR_ID: VECTOR_129
        """
        store = MemoryVectorStore()
        store.documents = [VectorDocument(id="1", text="Test", metadata={})]
        store.embeddings = np.array([[1.0, 0.0]])
        
        with patch("apps.backend.domain.ai.vector_store.memory_store.get_embedding_service") as mock_emb:
            mock_emb.return_value.embed_query_sync.return_value = [0.0, 0.0]
            
            results = store.query("test", n_results=3)
            
            assert results == []

    def test_memory_applies_metadata_filters(self):
        """
        BEHAVIOR_ID: VECTOR_195
        BEHAVIOR: BEHAVIOR_ID: VECTOR_130
        """
        store = MemoryVectorStore()
        
        store.documents = [
            VectorDocument(id="1", text="Mumbai diwali", metadata={"city": "mumbai"}),
            VectorDocument(id="2", text="Delhi diwali", metadata={"city": "delhi"}),
        ]
        store.embeddings = np.array([
            [1.0, 0.0],
            [1.0, 0.0],  # Same embedding, different metadata
        ])
        store.documents[0].embedding = [1.0, 0.0]
        store.documents[1].embedding = [1.0, 0.0]
        
        with patch("apps.backend.domain.ai.vector_store.memory_store.get_embedding_service") as mock_emb:
            mock_emb.return_value.embed_query_sync.return_value = [1.0, 0.0]
            
            results = store.query("diwali", n_results=3, filters={"city": "mumbai"})
            
            assert len(results) == 1
            assert results[0].id == "1"

    def test_sets_distance_on_results(self):
        """
        BEHAVIOR_ID: VECTOR_196
        BEHAVIOR: BEHAVIOR_ID: VECTOR_131
        """
        store = MemoryVectorStore()
        
        store.documents = [VectorDocument(id="1", text="Test", metadata={})]
        store.embeddings = np.array([[1.0, 0.0]])
        store.documents[0].embedding = [1.0, 0.0]
        
        with patch("apps.backend.domain.ai.vector_store.memory_store.get_embedding_service") as mock_emb:
            mock_emb.return_value.embed_query_sync.return_value = [1.0, 0.0]  # Perfect match
            
            results = store.query("test", n_results=1)
            
            assert results[0].distance == 0.0  # 1 - 1.0 = 0.0


# ============================================================================
# D. PERSISTENCE
# ============================================================================

class TestPersistence:
    """HIGH: Must persist to and load from disk."""

    def test_persists_to_disk(self):
        """
        BEHAVIOR_ID: VECTOR_197
        BEHAVIOR: BEHAVIOR_ID: VECTOR_132
        """
        store = MemoryVectorStore()
        store.documents = [VectorDocument(id="1", text="Test", metadata={"key": "val"})]
        store.embeddings = np.array([[0.1, 0.2]])
        store.documents[0].embedding = [0.1, 0.2]
        
        with patch.object(Path, "write_text") as mock_write:
            store.persist()
            
            mock_write.assert_called_once()
            written_data = json.loads(mock_write.call_args[0][0])
            assert len(written_data) == 1
            assert written_data[0]["id"] == "1"


# ============================================================================
# E. EDGE CASES
# ============================================================================

class TestEdgeCases:
    """HIGH: Must handle edge cases."""

    def test_memory_handles_unicode_content(self):
        """
        BEHAVIOR_ID: VECTOR_198
        BEHAVIOR: BEHAVIOR_ID: VECTOR_133
        """
        store = MemoryVectorStore()
        
        with patch("apps.backend.domain.ai.vector_store.memory_store.get_embedding_service") as mock_emb:
            mock_emb.return_value.embed_documents_sync.return_value = [[0.1, 0.2]]
            
            docs = [VectorDocument(id="1", text="दीवाली की शुभकामनाएं", metadata={})]
            count = store.add_documents(docs)
            
            assert count == 1

    def test_memory_handles_very_long_text(self):
        """
        BEHAVIOR_ID: VECTOR_199
        BEHAVIOR: BEHAVIOR_ID: VECTOR_134
        """
        store = MemoryVectorStore()
        
        with patch("apps.backend.domain.ai.vector_store.memory_store.get_embedding_service") as mock_emb:
            mock_emb.return_value.embed_documents_sync.return_value = [[0.1, 0.2]]
            
            docs = [VectorDocument(id="1", text="x" * 10000, metadata={})]
            count = store.add_documents(docs)
            
            assert count == 1


# ============================================================================
# F. CONTRACT TESTS
# ============================================================================

class TestContractCompliance:
    """API contract stability."""

    def test_memory_add_documents_returns_int(self):
        """
        BEHAVIOR_ID: VECTOR_200
        BEHAVIOR: BEHAVIOR_ID: VECTOR_135
        """
        store = MemoryVectorStore()
        
        with patch("apps.backend.domain.ai.vector_store.memory_store.get_embedding_service") as mock_emb:
            mock_emb.return_value.embed_documents_sync.return_value = []
            
            result = store.add_documents([])
            
            assert isinstance(result, int)

    def test_memory_store_query_returns_list(self):
        """
        BEHAVIOR_ID: VECTOR_201
        BEHAVIOR: BEHAVIOR_ID: VECTOR_136
        """
        store = MemoryVectorStore()
        
        result = store.query("test")
        
        assert isinstance(result, list)


import json
