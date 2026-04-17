"""Tests for memory_store.py (backend/domain/ai/vector_store/memory_store.py).

In-memory vector store implementation tests with proper isolation.
"""
import json
import pytest
import numpy as np
from pathlib import Path
from unittest.mock import MagicMock, patch

from backend.domain.ai.vector_store.memory_store import MemoryVectorStore
from backend.domain.ai.vector_store.base import VectorDocument


@pytest.mark.unit
def test_memory_vector_store_init():
    """Test MemoryVectorStore initialization."""
    store = MemoryVectorStore(persist_path="/tmp/test_vectors.json")
    
    assert isinstance(store.persist_path, Path)
    assert store.documents == []
    assert store.embeddings is None


@pytest.mark.unit
def test_memory_vector_store_init_default_path():
    """Test MemoryVectorStore with default path."""
    store = MemoryVectorStore()
    
    assert store.persist_path == Path("data/vector_store.json")


@pytest.mark.unit
def test_add_documents_empty_list(isolated_memory_store):
    """Test adding empty document list."""
    count = isolated_memory_store.add_documents([])
    
    assert count == 0
    assert len(isolated_memory_store.documents) == 0


@pytest.mark.unit
def test_add_documents_with_mock_embeddings(isolated_memory_store, mock_embedding_service):
    """Test adding documents with mocked embeddings."""
    docs = [
        VectorDocument(id="1", text="Hello world", metadata={}),
        VectorDocument(id="2", text="Test document", metadata={})
    ]
    
    count = isolated_memory_store.add_documents(docs)
    
    assert count == 2
    assert len(isolated_memory_store.documents) == 2
    assert isolated_memory_store.embeddings is not None
    # 2 documents, 4-dimensional embeddings
    assert isolated_memory_store.embeddings.shape == (2, 4)


@pytest.mark.unit
def test_add_documents_no_embeddings(isolated_memory_store, mock_embedding_service):
    """Test adding documents when embedding service returns empty."""
    mock_embedding_service.embed_documents_sync.return_value = []
    
    docs = [VectorDocument(id="1", text="Hello", metadata={})]
    
    count = isolated_memory_store.add_documents(docs)
    
    assert count == 1
    assert len(isolated_memory_store.documents) == 1


@pytest.mark.unit
def test_query_empty_store(isolated_memory_store, mock_embedding_service):
    """Test querying empty store returns empty list."""
    results = isolated_memory_store.query("test query")
    
    assert results == []


@pytest.mark.unit
def test_query_with_results(isolated_memory_store, mock_embedding_service):
    """Test querying store with documents."""
    # Add documents with embeddings
    docs = [
        VectorDocument(id="1", text="Python programming", metadata={"topic": "coding"}),
        VectorDocument(id="2", text="Machine learning basics", metadata={"topic": "ml"})
    ]
    
    mock_embedding_service.embed_documents_sync.return_value = [
        [1.0, 0.0, 0.0, 0.0],  # 4-dim to match query
        [0.0, 1.0, 0.0, 0.0]
    ]
    mock_embedding_service.embed_query_sync.return_value = [1.0, 0.0, 0.0, 0.0]
    
    isolated_memory_store.add_documents(docs)
    
    results = isolated_memory_store.query("Python code", n_results=2)
    
    assert isinstance(results, list)
    assert len(results) <= 2


@pytest.mark.unit
def test_query_with_filters_memory_store(isolated_memory_store, mock_embedding_service):
    """Test querying with metadata filters."""
    docs = [
        VectorDocument(id="1", text="Doc 1", metadata={"category": "A"}),
        VectorDocument(id="2", text="Doc 2", metadata={"category": "B"})
    ]
    
    mock_embedding_service.embed_documents_sync.return_value = [
        [1.0, 0.0, 0.0, 0.0],
        [0.0, 1.0, 0.0, 0.0]
    ]
    mock_embedding_service.embed_query_sync.return_value = [1.0, 0.0, 0.0, 0.0]
    
    isolated_memory_store.add_documents(docs)
    
    results = isolated_memory_store.query("test", filters={"category": "A"})
    
    assert isinstance(results, list)


@pytest.mark.unit
def test_persist(isolated_memory_store, mock_embedding_service):
    """Test persisting store to disk."""
    docs = [VectorDocument(id="1", text="Test", metadata={})]
    
    mock_embedding_service.embed_documents_sync.return_value = [[1.0, 0.0, 0.0, 0.0]]
    isolated_memory_store.add_documents(docs)
    
    # Persist should create file
    isolated_memory_store.persist()
    
    assert isolated_memory_store.persist_path.exists()


@pytest.mark.unit
def test_load(isolated_memory_store, mock_embedding_service, tmp_path):
    """Test loading store from disk."""
    # Create a store with custom path
    store_path = tmp_path / "test_store.json"
    store = MemoryVectorStore(persist_path=str(store_path))
    
    mock_embedding_service.embed_documents_sync.return_value = [[1.0, 0.0, 0.0, 0.0]]
    
    # Add and persist
    docs = [VectorDocument(id="1", text="Loaded doc", metadata={})]
    store.add_documents(docs)
    store.persist()
    
    # Create new store at same path - should load
    store2 = MemoryVectorStore(persist_path=str(store_path))
    
    assert len(store2.documents) == 1
    assert store2.embeddings is not None


@pytest.mark.unit
def test_get_document_by_id(isolated_memory_store, mock_embedding_service):
    """Test retrieving document by ID."""
    docs = [
        VectorDocument(id="1", text="Doc 1", metadata={}),
        VectorDocument(id="2", text="Doc 2", metadata={})
    ]
    
    mock_embedding_service.embed_documents_sync.return_value = [
        [1.0, 0.0, 0.0, 0.0],
        [0.0, 1.0, 0.0, 0.0]
    ]
    isolated_memory_store.add_documents(docs)
    
    doc = isolated_memory_store.get_document_by_id("2")
    
    assert doc is not None
    assert doc.id == "2"
    assert doc.text == "Doc 2"


@pytest.mark.unit
def test_get_document_by_id_not_found(isolated_memory_store):
    """Test retrieving non-existent document."""
    doc = isolated_memory_store.get_document_by_id("nonexistent")
    
    assert doc is None


@pytest.mark.unit
def test_clear(isolated_memory_store, mock_embedding_service):
    """Test clearing all documents."""
    docs = [VectorDocument(id="1", text="Doc", metadata={})]
    
    mock_embedding_service.embed_documents_sync.return_value = [[1.0, 0.0, 0.0, 0.0]]
    isolated_memory_store.add_documents(docs)
    
    isolated_memory_store.clear()
    
    assert len(isolated_memory_store.documents) == 0
    assert isolated_memory_store.embeddings is None


@pytest.mark.unit
def test_embedding_dimension_consistency_domain(isolated_memory_store, mock_embedding_service):
    """Test that embeddings maintain consistent dimensions across operations."""
    # First batch - 4 dimensions
    docs1 = [
        VectorDocument(id="1", text="First batch doc 1", metadata={}),
        VectorDocument(id="2", text="First batch doc 2", metadata={})
    ]
    mock_embedding_service.embed_documents_sync.return_value = [
        [0.1, 0.2, 0.3, 0.4],
        [0.5, 0.6, 0.7, 0.8]
    ]
    isolated_memory_store.add_documents(docs1)
    
    assert isolated_memory_store.embeddings.shape == (2, 4)
    
    # Second batch - same 4 dimensions
    docs2 = [VectorDocument(id="3", text="Second batch", metadata={})]
    mock_embedding_service.embed_documents_sync.return_value = [
        [0.9, 1.0, 1.1, 1.2]
    ]
    isolated_memory_store.add_documents(docs2)
    
    assert isolated_memory_store.embeddings.shape == (3, 4)
    assert len(isolated_memory_store.documents) == 3
