"""Risk-based comprehensive tests for Async Chroma Store.

Risk Score: 0.98 (Async wrapper - prevents event loop blocking)
Focus: Thread pool execution, async operations, non-blocking behavior
"""

import pytest
import asyncio
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch, MagicMock, AsyncMock
from hypothesis import given, settings
import hypothesis.strategies as st
from apps.backend.domain.ai.vector_store.chroma_store_async import AsyncChromaVectorStore
from apps.backend.domain.ai.vector_store.base import VectorDocument


# ============================================================================
# A. INITIALIZATION (CRITICAL)
# ============================================================================

class TestAsyncInitialization:
    """CRITICAL: Async store must initialize with thread pool."""

    def test_creates_thread_pool_executor(self):
        """
        BEHAVIOR_ID: VECTOR_162
        BEHAVIOR: BEHAVIOR_ID: VECTOR_097
        """
        with patch("apps.backend.domain.ai.vector_store.chroma_store_async.ChromaVectorStore"):
            store = AsyncChromaVectorStore(max_workers=5)
            
            assert isinstance(store._executor, ThreadPoolExecutor)
            assert store._max_workers == 5

    def test_async_chroma_default_max_workers(self):
        """
        BEHAVIOR_ID: VECTOR_163
        BEHAVIOR: BEHAVIOR_ID: VECTOR_098
        """
        with patch("apps.backend.domain.ai.vector_store.chroma_store_async.ChromaVectorStore"):
            store = AsyncChromaVectorStore()
            
            assert store._max_workers == 10

    def test_wraps_sync_store(self):
        """
        BEHAVIOR_ID: VECTOR_164
        BEHAVIOR: BEHAVIOR_ID: VECTOR_099
        """
        mock_sync_store = MagicMock()
        
        with patch("apps.backend.domain.ai.vector_store.chroma_store_async.ChromaVectorStore") as mock_cls:
            mock_cls.return_value = mock_sync_store
            
            store = AsyncChromaVectorStore()
            
            assert store._sync_store is mock_sync_store


# ============================================================================
# B. ASYNC DOCUMENT ADDING (CRITICAL)
# ============================================================================

class TestAsyncDocumentAdding:
    """CRITICAL: Must offload sync operations to thread pool."""

    @pytest.mark.asyncio
    async def test_add_documents_offloads_to_executor(self):
        """CRITICAL: Must offload add_documents to thread pool."""
        mock_sync_store = MagicMock()
        mock_sync_store.add_documents.return_value = 3
        
        with patch("apps.backend.domain.ai.vector_store.chroma_store_async.ChromaVectorStore") as mock_cls:
            mock_cls.return_value = mock_sync_store
            
            store = AsyncChromaVectorStore()
            
            docs = [
                VectorDocument(id="1", text="Test 1", metadata={}),
                VectorDocument(id="2", text="Test 2", metadata={}),
                VectorDocument(id="3", text="Test 3", metadata={}),
            ]
            
            count = await store.add_documents(docs)
            
            assert count == 3
            mock_sync_store.add_documents.assert_called_once_with(docs)

    @pytest.mark.asyncio
    async def test_returns_zero_for_empty_list(self):
        """EDGE: Empty list should return 0 without executor call."""
        mock_sync_store = MagicMock()
        
        with patch("apps.backend.domain.ai.vector_store.chroma_store_async.ChromaVectorStore") as mock_cls:
            mock_cls.return_value = mock_sync_store
            
            store = AsyncChromaVectorStore()
            
            count = await store.add_documents([])
            
            assert count == 0
            mock_sync_store.add_documents.assert_not_called()

    @pytest.mark.asyncio
    async def test_does_not_block_event_loop(self):
        """CRITICAL: Operation should not block event loop."""
        mock_sync_store = MagicMock()
        
        # Simulate slow operation
        def slow_add(docs):
            import time
            time.sleep(0.1)
            return len(docs)
        
        mock_sync_store.add_documents.side_effect = slow_add
        
        with patch("apps.backend.domain.ai.vector_store.chroma_store_async.ChromaVectorStore") as mock_cls:
            mock_cls.return_value = mock_sync_store
            
            store = AsyncChromaVectorStore()
            
            # Start multiple concurrent operations
            docs = [VectorDocument(id=str(i), text=f"Test {i}", metadata={}) for i in range(5)]
            
            start = asyncio.get_event_loop().time()
            tasks = [store.add_documents(docs) for _ in range(3)]
            results = await asyncio.gather(*tasks)
            end = asyncio.get_event_loop().time()
            
            # Should complete in parallel (not sequential 0.3s)
            assert end - start < 0.25  # Allow some overhead
            assert all(r == 5 for r in results)


# ============================================================================
# C. ASYNC QUERYING (CRITICAL)
# ============================================================================

class TestAsyncQuerying:
    """CRITICAL: Queries must be non-blocking."""

    @pytest.mark.asyncio
    async def test_query_offloads_to_executor(self):
        """CRITICAL: Must offload query to thread pool."""
        mock_sync_store = MagicMock()
        mock_results = [
            VectorDocument(id="1", text="Test", metadata={}, distance=0.9)
        ]
        mock_sync_store.query.return_value = mock_results
        
        with patch("apps.backend.domain.ai.vector_store.chroma_store_async.ChromaVectorStore") as mock_cls:
            mock_cls.return_value = mock_sync_store
            
            store = AsyncChromaVectorStore()
            
            results = await store.query("test query", n_results=3)
            
            assert results == mock_results
            mock_sync_store.query.assert_called_once()

    @pytest.mark.asyncio
    async def test_query_by_embedding(self):
        """HIGH: Must support query by embedding."""
        mock_sync_store = MagicMock()
        mock_sync_store.query.return_value = []
        
        with patch("apps.backend.domain.ai.vector_store.chroma_store_async.ChromaVectorStore") as mock_cls:
            mock_cls.return_value = mock_sync_store
            
            store = AsyncChromaVectorStore()
            
            embedding = [0.1, 0.2, 0.3]
            await store.query(query_embedding=embedding, n_results=5)
            
            call_args = mock_sync_store.query.call_args
            assert call_args.kwargs.get("query_embedding") == embedding

    @pytest.mark.asyncio
    async def test_query_with_filters(self):
        """HIGH: Must pass filters to underlying store."""
        mock_sync_store = MagicMock()
        mock_sync_store.query.return_value = []
        
        with patch("apps.backend.domain.ai.vector_store.chroma_store_async.ChromaVectorStore") as mock_cls:
            mock_cls.return_value = mock_sync_store
            
            store = AsyncChromaVectorStore()
            
            filters = {"city": "mumbai"}
            await store.query("test", n_results=3, filters=filters)
            
            call_args = mock_sync_store.query.call_args
            assert call_args.kwargs.get("filters") == filters


# ============================================================================
# D. THREAD SAFETY
# ============================================================================

class TestThreadSafety:
    """HIGH: Must be thread-safe for concurrent operations."""

    @pytest.mark.asyncio
    async def test_concurrent_adds_safe(self):
        """HIGH: Concurrent adds must be safe."""
        mock_sync_store = MagicMock()
        mock_sync_store.add_documents.return_value = 1
        
        with patch("apps.backend.domain.ai.vector_store.chroma_store_async.ChromaVectorStore") as mock_cls:
            mock_cls.return_value = mock_sync_store
            
            store = AsyncChromaVectorStore(max_workers=10)
            
            # Concurrent adds
            docs = [VectorDocument(id=str(i), text=f"Test {i}", metadata={}) for i in range(10)]
            tasks = [store.add_documents([doc]) for doc in docs]
            
            results = await asyncio.gather(*tasks)
            
            assert all(r == 1 for r in results)
            assert mock_sync_store.add_documents.call_count == 10

    @pytest.mark.asyncio
    async def test_concurrent_queries_safe(self):
        """HIGH: Concurrent queries must be safe."""
        mock_sync_store = MagicMock()
        mock_sync_store.query.return_value = []
        
        with patch("apps.backend.domain.ai.vector_store.chroma_store_async.ChromaVectorStore") as mock_cls:
            mock_cls.return_value = mock_sync_store
            
            store = AsyncChromaVectorStore(max_workers=10)
            
            # Concurrent queries
            tasks = [store.query(f"query {i}") for i in range(10)]
            
            results = await asyncio.gather(*tasks)
            
            assert len(results) == 10
            assert mock_sync_store.query.call_count == 10


# ============================================================================
# E. ERROR HANDLING
# ============================================================================

class TestErrorHandling:
    """HIGH: Must handle errors gracefully."""

    @pytest.mark.asyncio
    async def test_propagates_store_errors(self):
        """HIGH: Must propagate errors from underlying store."""
        mock_sync_store = MagicMock()
        mock_sync_store.add_documents.side_effect = Exception("Store error")
        
        with patch("apps.backend.domain.ai.vector_store.chroma_store_async.ChromaVectorStore") as mock_cls:
            mock_cls.return_value = mock_sync_store
            
            store = AsyncChromaVectorStore()
            
            docs = [VectorDocument(id="1", text="Test", metadata={})]
            
            with pytest.raises(Exception):
                await store.add_documents(docs)

    @pytest.mark.asyncio
    async def test_handles_query_errors(self):
        """HIGH: Must handle query errors."""
        mock_sync_store = MagicMock()
        mock_sync_store.query.side_effect = Exception("Query error")
        
        with patch("apps.backend.domain.ai.vector_store.chroma_store_async.ChromaVectorStore") as mock_cls:
            mock_cls.return_value = mock_sync_store
            
            store = AsyncChromaVectorStore()
            
            with pytest.raises(Exception):
                await store.query("test")


# ============================================================================
# F. CONTRACT TESTS
# ============================================================================

class TestContractCompliance:
    """API contract stability."""

    @pytest.mark.asyncio
    async def test_async_chroma_add_documents_returns_int(self):
        """CRITICAL: add_documents must return int."""
        mock_sync_store = MagicMock()
        mock_sync_store.add_documents.return_value = 5
        
        with patch("apps.backend.domain.ai.vector_store.chroma_store_async.ChromaVectorStore") as mock_cls:
            mock_cls.return_value = mock_sync_store
            
            store = AsyncChromaVectorStore()
            
            result = await store.add_documents([])
            
            assert isinstance(result, int)

    @pytest.mark.asyncio
    async def test_async_chroma_query_returns_list(self):
        """CRITICAL: query must return list."""
        mock_sync_store = MagicMock()
        mock_sync_store.query.return_value = []
        
        with patch("apps.backend.domain.ai.vector_store.chroma_store_async.ChromaVectorStore") as mock_cls:
            mock_cls.return_value = mock_sync_store
            
            store = AsyncChromaVectorStore()
            
            result = await store.query("test")
            
            assert isinstance(result, list)
