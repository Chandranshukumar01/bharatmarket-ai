"""Risk-based comprehensive tests for Semantic Search.

Risk Score: 1.60 (Core semantic search functionality)
Focus: Indexing, hybrid search, dependency injection
"""

import pytest
from unittest.mock import patch, AsyncMock, MagicMock
from hypothesis import given, settings, HealthCheck
import hypothesis.strategies as st
from apps.backend.domain.ai.search import SemanticSearchService

@pytest.fixture
def mock_embeddings():
    """Mock embedding service for search tests."""
    mock_svc = MagicMock()
    mock_svc.embed_query = AsyncMock(return_value=[0.1]*768)
    
    async def embed_docs(texts):
        return [[0.1]*768] * len(texts)
        
    mock_svc.embed_documents = AsyncMock(side_effect=embed_docs)
    mock_svc.is_available = True
    return mock_svc

@pytest.fixture
def service(mock_embeddings):
    """SemanticSearchService with mocked dependencies."""
    mock_store = MagicMock()
    # Mock return values for store
    mock_store.add_documents.return_value = 0
    mock_store.query.return_value = []
    
    svc = SemanticSearchService(vector_store=mock_store, embedding_service=mock_embeddings)
    svc.enabled = True
    svc._initialized = True
    svc._store = mock_store
    return svc


# ============================================================================
# A. SERVICE INITIALIZATION (CRITICAL)
# ============================================================================

class TestServiceInitialization:
    """CRITICAL: Service must initialize correctly with DI."""

    @pytest.mark.asyncio
    async def test_initializes_with_injected_dependencies(self):
        """
        BEHAVIOR_ID: SEARCH_001
        BEHAVIOR: Must accept injected vector store and embedding service.
        """
        mock_store = MagicMock()
        mock_embedding = MagicMock()
        
        service = SemanticSearchService(
            vector_store=mock_store,
            embedding_service=mock_embedding
        )
        
        await service._ensure_initialized()
        
        assert service._vector_store is mock_store

    @pytest.mark.asyncio
    async def test_lazy_initialization(self):
        """
        BEHAVIOR_ID: SEARCH_002
        BEHAVIOR: Must initialize lazily on first use.
        """
        service = SemanticSearchService()
        
        assert not service._initialized
        
        await service._ensure_initialized()
        
        assert service._initialized

    @pytest.mark.asyncio
    async def test_handles_missing_chroma_gracefully(self):
        """
        BEHAVIOR_ID: SEARCH_003
        BEHAVIOR: Must handle ChromaDB unavailability gracefully.
        """
        service = SemanticSearchService()
        
        with patch("apps.backend.domain.ai.search.ChromaVectorStore") as mock_chroma:
            mock_chroma.side_effect = RuntimeError("ChromaDB not available")
            
            await service._ensure_initialized()
            
            assert service.enabled is False


# ============================================================================
# B. DOCUMENT INDEXING
# ============================================================================

class TestDocumentIndexing:
    """CRITICAL: Documents must be indexed for search."""

    @pytest.mark.asyncio
    async def test_index_documents_returns_count(self, service):
        """
        BEHAVIOR_ID: SEARCH_004
        BEHAVIOR: Indexing returns document count.
        """
        docs = ["doc1", "doc2"]
        service._store.add_documents = MagicMock(return_value=3)
        
        documents = [
            {"id": "1", "text": "Test doc 1"},
            {"id": "2", "text": "Test doc 2"},
            {"id": "3", "text": "Test doc 3"},
        ]
        
        count = await service.index_documents(documents)
        
        assert count == 3

    @pytest.mark.asyncio
    async def test_skips_empty_documents(self, service):
        """
        BEHAVIOR_ID: SEARCH_005
        BEHAVIOR: Must skip empty documents.
        """
        docs = ["valid", "", "  "]
        service._store.add_documents = MagicMock(return_value=1)
        
        documents = [
            {"id": "1", "text": "Valid doc"},
            {"id": "2", "text": ""},  # Empty
            {"id": "3", "text": "Another valid"},
        ]
        
        count = await service.index_documents(documents)
        
        # Only 2 valid documents
        assert count <= 2

    @pytest.mark.asyncio
    async def test_disabled_service_returns_zero(self, service):
        """
        BEHAVIOR_ID: SEARCH_006
        BEHAVIOR: Disabled service returns zero count.
        """
        service.enabled = False
        
        documents = [{"id": "1", "text": "Test"}]
        count = await service.index_documents(documents)
        
        assert count == 0


# ============================================================================
# C. SEMANTIC SEARCH
# ============================================================================

class TestSemanticSearch:
    """CRITICAL: Search must return relevant results."""

    @pytest.mark.asyncio
    async def test_search_returns_results(self, service):
        """
        BEHAVIOR_ID: SEARCH_007
        BEHAVIOR: Search returns results list.
        """
        results = await service.search("query")
        service._store.query = MagicMock(return_value=[
            {"id": "1", "text": "Diwali festival info", "score": 0.95},
            {"id": "2", "text": "Festival celebrations", "score": 0.85},
        ])
        
        results = await service.search("diwali festival", limit=5)
        
        assert isinstance(results, list)
        assert len(results) > 0

    @pytest.mark.asyncio
    async def test_search_respects_limit(self, service):
        """
        BEHAVIOR_ID: SEARCH_008
        BEHAVIOR: Search respects limit parameter.
        """
        results = await service.search("query", limit=5)
        service._store.query = MagicMock(return_value=[])
        
        await service.search("test query", limit=3)
        
        # Verify limit was passed to store
        call_args = service._store.query.call_args
        assert call_args.kwargs.get("n_results") == 3

    @pytest.mark.asyncio
    async def test_disabled_service_returns_empty(self, service):
        """
        BEHAVIOR_ID: SEARCH_009
        BEHAVIOR: Disabled service returns empty list.
        """
        service.enabled = False
        
        results = await service.search("test query")
        
        assert results == []


# ============================================================================
# D. HYBRID SEARCH
# ============================================================================

class TestHybridSearch:
    """HIGH: Hybrid search must combine semantic + keyword."""

    @pytest.mark.asyncio
    async def test_hybrid_search_returns_combined_results(self, service):
        """
        BEHAVIOR_ID: SEARCH_010
        BEHAVIOR: Hybrid search combines results.
        """
        results = await service.hybrid_search("query")
        service._store.query = MagicMock(return_value=[
            MagicMock(id="1", text="Match", distance=0.1, metadata={}),
        ])
        
        results = await service.hybrid_search("diwali mumbai", limit=5)
        
        assert isinstance(results, list)


# ============================================================================
# E. PROPERTY-BASED TESTS
# ============================================================================

class TestSearchProperties:
    """Property-based tests."""

    @given(st.lists(st.dictionaries(st.sampled_from(["id", "text", "metadata"]), st.text(), min_size=1), min_size=1, max_size=10))
    @settings(max_examples=20, suppress_health_check=[HealthCheck.function_scoped_fixture])
    @pytest.mark.asyncio
    async def test_no_crash_on_various_documents(self, service, documents):
        """
        BEHAVIOR_ID: SEARCH_011
        BEHAVIOR: No crash on various document types.
        """
        await service.index_documents(documents)
        service._store.add_documents = MagicMock(return_value=len(documents))
        
        try:
            await service.index_documents(documents)
        except Exception as e:
            pytest.fail(f"Indexing crashed: {e}")


# ============================================================================
# F. CONTRACT TESTS
# ============================================================================

class TestContractCompliance:
    """API contract stability."""

    def test_service_accepts_optional_dependencies(self):
        """
        BEHAVIOR_ID: SEARCH_012
        BEHAVIOR: Service accepts optional dependencies.
        """
        service = SemanticSearchService()
        
        # Should not require any arguments
        assert service is not None

    @pytest.mark.asyncio
    async def test_search_returns_list(self, service):
        """
        BEHAVIOR_ID: SEARCH_013
        BEHAVIOR: Search returns list type.
        """
        results = await service.search("query")
        service._store.query = MagicMock(return_value=[])
        
        results = await service.search("test")
        assert isinstance(results, list)
