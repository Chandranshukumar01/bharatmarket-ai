"""Tests for chroma_store_async.py (backend/domain/ai/vector_store/chroma_store_async.py).

Async ChromaDB Wrapper tests.
"""
import pytest
import asyncio
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import MagicMock, AsyncMock, patch

from backend.domain.ai.vector_store.chroma_store_async import (
    AsyncChromaVectorStore,
    get_async_chroma_store,
)
from backend.domain.ai.vector_store.chroma_store import VectorDocument


@pytest.mark.unit
def test_async_chroma_vector_store_init():
    """Test AsyncChromaVectorStore initialization."""
    with patch('backend.domain.ai.vector_store.chroma_store_async.ChromaVectorStore'):
        store = AsyncChromaVectorStore(max_workers=5)
        
        assert store._max_workers == 5
        assert isinstance(store._executor, ThreadPoolExecutor)


@pytest.mark.unit
@pytest.mark.asyncio
async def test_add_documents_empty():
    """Test add_documents with empty list."""
    with patch('backend.domain.ai.vector_store.chroma_store_async.ChromaVectorStore'):
        store = AsyncChromaVectorStore()
        
        result = await store.add_documents([])
        
        assert result == 0


@pytest.mark.unit
@pytest.mark.asyncio
async def test_add_documents_success():
    """Test successful document addition."""
    mock_sync_store = MagicMock()
    mock_sync_store.add_documents.return_value = 2
    
    with patch('backend.domain.ai.vector_store.chroma_store_async.ChromaVectorStore', return_value=mock_sync_store):
        store = AsyncChromaVectorStore()
        
        docs = [
            VectorDocument(id="1", text="doc1", metadata={}),
            VectorDocument(id="2", text="doc2", metadata={})
        ]
        
        result = await store.add_documents(docs)
        
        assert result == 2
        mock_sync_store.add_documents.assert_called_once()


@pytest.mark.unit
@pytest.mark.asyncio
async def test_query_success():
    """Test successful query."""
    mock_sync_store = MagicMock()
    mock_sync_store.query.return_value = [
        VectorDocument(id="1", text="result1", metadata={})
    ]
    
    with patch('backend.domain.ai.vector_store.chroma_store_async.ChromaVectorStore', return_value=mock_sync_store):
        store = AsyncChromaVectorStore()
        
        result = await store.query("search text", n_results=5)
        
        assert len(result) == 1
        mock_sync_store.query.assert_called_once_with("search text", None, 5, None)


@pytest.mark.unit
@pytest.mark.asyncio
async def test_query_with_embedding():
    """Test query with pre-computed embedding."""
    mock_sync_store = MagicMock()
    mock_sync_store.query.return_value = []
    
    with patch('backend.domain.ai.vector_store.chroma_store_async.ChromaVectorStore', return_value=mock_sync_store):
        store = AsyncChromaVectorStore()
        
        embedding = [0.1, 0.2, 0.3]
        result = await store.query(query_embedding=embedding, n_results=3)
        
        mock_sync_store.query.assert_called_once_with(None, embedding, 3, None)


@pytest.mark.unit
@pytest.mark.asyncio
async def test_add_batch_empty():
    """Test add_batch with empty lists."""
    with patch('backend.domain.ai.vector_store.chroma_store_async.ChromaVectorStore'):
        store = AsyncChromaVectorStore()
        
        result = await store.add_batch([], [])
        
        assert result == 0


@pytest.mark.unit
@pytest.mark.asyncio
async def test_add_batch_with_embeddings():
    """Test add_batch with embeddings."""
    mock_collection = MagicMock()
    mock_sync_store = MagicMock()
    mock_sync_store.collection = mock_collection
    
    with patch('backend.domain.ai.vector_store.chroma_store_async.ChromaVectorStore', return_value=mock_sync_store):
        store = AsyncChromaVectorStore()
        
        ids = ["1", "2"]
        texts = ["doc1", "doc2"]
        embeddings = [[0.1, 0.2], [0.3, 0.4]]
        
        result = await store.add_batch(ids, texts, embeddings=embeddings)
        
        assert result == 2
        mock_collection.add.assert_called_once_with(
            ids=ids,
            embeddings=embeddings,
            metadatas=None
        )


@pytest.mark.unit
@pytest.mark.asyncio
async def test_add_batch_without_embeddings():
    """Test add_batch without embeddings."""
    mock_collection = MagicMock()
    mock_sync_store = MagicMock()
    mock_sync_store.collection = mock_collection
    
    with patch('backend.domain.ai.vector_store.chroma_store_async.ChromaVectorStore', return_value=mock_sync_store):
        store = AsyncChromaVectorStore()
        
        ids = ["1", "2"]
        texts = ["doc1", "doc2"]
        metadatas = [{"key": "val1"}, {"key": "val2"}]
        
        result = await store.add_batch(ids, texts, metadatas=metadatas)
        
        assert result == 2
        mock_collection.add.assert_called_once_with(
            ids=ids,
            documents=texts,
            metadatas=metadatas
        )


@pytest.mark.unit
@pytest.mark.asyncio
async def test_delete_empty():
    """Test delete with empty list."""
    with patch('backend.domain.ai.vector_store.chroma_store_async.ChromaVectorStore'):
        store = AsyncChromaVectorStore()
        
        result = await store.delete([])
        
        assert result is True


@pytest.mark.unit
@pytest.mark.asyncio
async def test_delete_success():
    """Test successful delete."""
    mock_collection = MagicMock()
    mock_sync_store = MagicMock()
    mock_sync_store.collection = mock_collection
    
    with patch('backend.domain.ai.vector_store.chroma_store_async.ChromaVectorStore', return_value=mock_sync_store):
        store = AsyncChromaVectorStore()
        
        result = await store.delete(["1", "2"])
        
        assert result is True
        mock_collection.delete.assert_called_once_with(ids=["1", "2"])


@pytest.mark.unit
@pytest.mark.asyncio
async def test_delete_failure():
    """Test delete with exception."""
    mock_collection = MagicMock()
    mock_collection.delete.side_effect = Exception("Delete failed")
    mock_sync_store = MagicMock()
    mock_sync_store.collection = mock_collection
    
    with patch('backend.domain.ai.vector_store.chroma_store_async.ChromaVectorStore', return_value=mock_sync_store):
        store = AsyncChromaVectorStore()
        
        result = await store.delete(["1"])
        
        assert result is False


@pytest.mark.unit
@pytest.mark.asyncio
async def test_count():
    """Test count method."""
    mock_collection = MagicMock()
    mock_collection.count.return_value = 42
    mock_sync_store = MagicMock()
    mock_sync_store.collection = mock_collection
    
    with patch('backend.domain.ai.vector_store.chroma_store_async.ChromaVectorStore', return_value=mock_sync_store):
        store = AsyncChromaVectorStore()
        
        result = await store.count()
        
        assert result == 42


@pytest.mark.unit
def test_close():
    """Test close method."""
    with patch('backend.domain.ai.vector_store.chroma_store_async.ChromaVectorStore'):
        store = AsyncChromaVectorStore()
        
        # Mock the executor shutdown
        store._executor.shutdown = MagicMock()
        
        store.close()
        
        store._executor.shutdown.assert_called_once_with(wait=True)


@pytest.mark.unit
@pytest.mark.asyncio
async def test_health_check_success():
    """Test health check success."""
    mock_collection = MagicMock()
    mock_collection.count.return_value = 10
    mock_sync_store = MagicMock()
    mock_sync_store.collection = mock_collection
    
    with patch('backend.domain.ai.vector_store.chroma_store_async.ChromaVectorStore', return_value=mock_sync_store):
        store = AsyncChromaVectorStore()
        
        result = await store.health_check()
        
        assert result is True


@pytest.mark.unit
@pytest.mark.asyncio
async def test_health_check_failure():
    """Test health check failure."""
    mock_collection = MagicMock()
    mock_collection.count.side_effect = Exception("Connection failed")
    mock_sync_store = MagicMock()
    mock_sync_store.collection = mock_collection
    
    with patch('backend.domain.ai.vector_store.chroma_store_async.ChromaVectorStore', return_value=mock_sync_store):
        store = AsyncChromaVectorStore()
        
        result = await store.health_check()
        
        assert result is False


@pytest.mark.unit
@pytest.mark.asyncio
async def test_get_async_chroma_store():
    """Test factory function."""
    with patch('backend.domain.ai.vector_store.chroma_store_async.ChromaVectorStore'):
        store = await get_async_chroma_store()
        
        assert isinstance(store, AsyncChromaVectorStore)
