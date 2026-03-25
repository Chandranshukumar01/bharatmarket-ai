"""Deep tests for MemoryVectorStore (2026 Agentic AI Edition)."""

import pytest
import numpy as np
import json
import os
import threading
from pathlib import Path
from unittest.mock import patch, MagicMock
from backend.services.vector_store.memory_store import MemoryVectorStore
from backend.services.vector_store.base import VectorDocument

class TestMemoryVectorStore:
    @pytest.fixture
    def temp_store(self, tmp_path):
        p = tmp_path / "test_store.json"
        return str(p)

    def test_init_load_empty(self, temp_store):
        store = MemoryVectorStore(persist_path=temp_store)
        assert len(store.documents) == 0

    def test_add_documents_with_embeddings(self, temp_store):
        store = MemoryVectorStore(persist_path=temp_store)
        with patch("backend.services.vector_store.memory_store.get_embedding_service") as mock_get:
            mock_svc = MagicMock()
            # Return matching dimension (e.g. 2)
            mock_svc.embed_documents_sync.return_value = [[0.1, 0.2]]
            mock_get.return_value = mock_svc
            docs = [VectorDocument(id="1", text="test")]
            store.add_documents(docs)
            assert store.embeddings.shape == (1, 2)

    def test_query_cosine_similarity(self, temp_store):
        store = MemoryVectorStore(persist_path=temp_store)
        store.documents = [VectorDocument(id="1", text="t1")]
        # Ensure embedding matches query dimension
        store.embeddings = np.array([[1.0, 0.0]])
        with patch("backend.services.vector_store.memory_store.get_embedding_service") as mock_get:
            mock_svc = MagicMock()
            mock_svc.embed_query_sync.return_value = [1.0, 0.0]
            mock_get.return_value = mock_svc
            results = store.query("test")
            assert len(results) > 0
            assert results[0].distance == 0.0

    def test_query_filtering(self, temp_store):
        store = MemoryVectorStore(persist_path=temp_store)
        store.documents = [
            VectorDocument(id="1", text="t1", metadata={"cat": "A"}),
            VectorDocument(id="2", text="t2", metadata={"cat": "B"})
        ]
        store.embeddings = np.array([[1.0, 0.0], [0.9, 0.1]])
        with patch("backend.services.vector_store.memory_store.get_embedding_service") as mock_get:
            mock_svc = MagicMock()
            mock_svc.embed_query_sync.return_value = [1.0, 0.0]
            mock_get.return_value = mock_svc
            results = store.query("test", filters={"cat": "B"})
            assert len(results) == 1
            assert results[0].id == "2"

    def test_persist_atomic_simulation(self, temp_store):
        store = MemoryVectorStore(persist_path=temp_store)
        store.documents = [VectorDocument(id="1", text="safe")]
        store.persist()
        assert os.path.exists(temp_store)

    def test_load_corrupted_json(self, temp_store):
        with open(temp_store, "w") as f:
            f.write("{corrupt")
        store = MemoryVectorStore(persist_path=temp_store)
        assert len(store.documents) == 0

    def test_add_documents_no_embeddings(self, temp_store):
        """Test adding documents when embedding service returns empty."""
        store = MemoryVectorStore(persist_path=temp_store)
        with patch("backend.services.vector_store.memory_store.get_embedding_service") as mock_get:
            mock_svc = MagicMock()
            mock_svc.embed_documents_sync.return_value = []  # No embeddings
            mock_get.return_value = mock_svc
            docs = [VectorDocument(id="1", text="test")]
            count = store.add_documents(docs)
            assert count == 1  # Still adds docs
            assert len(store.documents) == 1
            assert store.embeddings is None  # No embeddings array

    def test_query_empty_embeddings(self, temp_store):
        """Test query when embeddings array is None."""
        store = MemoryVectorStore(persist_path=temp_store)
        store.documents = [VectorDocument(id="1", text="t1")]
        store.embeddings = None
        results = store.query("test")
        assert results == []

    def test_query_empty_query_vec(self, temp_store):
        """Test query when embedding service returns empty query vector."""
        store = MemoryVectorStore(persist_path=temp_store)
        store.documents = [VectorDocument(id="1", text="t1")]
        store.embeddings = np.array([[1.0, 0.0]])
        with patch("backend.services.vector_store.memory_store.get_embedding_service") as mock_get:
            mock_svc = MagicMock()
            mock_svc.embed_query_sync.return_value = []  # Empty query vec
            mock_get.return_value = mock_svc
            results = store.query("test")
            assert results == []

    def test_query_zero_norm(self, temp_store):
        """Test query with zero norm query vector (edge case)."""
        store = MemoryVectorStore(persist_path=temp_store)
        store.documents = [VectorDocument(id="1", text="t1")]
        store.embeddings = np.array([[1.0, 0.0]])
        with patch("backend.services.vector_store.memory_store.get_embedding_service") as mock_get:
            mock_svc = MagicMock()
            mock_svc.embed_query_sync.return_value = [0.0, 0.0]  # Zero norm
            mock_get.return_value = mock_svc
            results = store.query("test")
            assert results == []
