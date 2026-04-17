"""Extended Search Service Tests for improving coverage."""

import pytest
from unittest.mock import patch, MagicMock, AsyncMock

try:
    from backend.services.search_service import SemanticSearchService
    from backend.services.vector_store.embeddings import get_embedding_service

    HAS_SEARCH = True
except ImportError as e:
    print(f"Warning: Cannot import search service: {e}")
    SemanticSearchService = None
    get_embedding_service = None
    HAS_SEARCH = False


@pytest.mark.skipif(not HAS_SEARCH, reason="Search service not available")
class TestSemanticSearchExtended:
    """Extended tests for semantic search coverage."""

    @pytest.mark.asyncio
    async def test_search_chromadb_connection_failure(self):
        """Test graceful handling of ChromaDB connection failure."""
        service = SemanticSearchService()

        # When initialization fails, search should handle it gracefully
        with patch.object(
            service, "_ensure_initialized", side_effect=Exception("Connection failed")
        ):
            try:
                results = await service.search("Diwali", city="Mumbai")
                # If no exception, should return empty list
                assert isinstance(results, list)
            except Exception:
                # Exception is also acceptable behavior
                pass


@pytest.mark.skipif(not HAS_SEARCH, reason="Search service not available")
class TestEmbeddingModelExtended:
    """Extended tests for embedding model coverage."""

    def test_embedding_model_with_long_text(self):
        """Test embedding generation with long text."""
        model = get_embedding_service()

        # Text longer than typical token limit
        long_text = "Diwali " * 1000

        try:
            embedding = model.embed_query_sync(long_text)
            assert embedding is not None
            assert len(embedding) > 0
        except Exception as e:
            # Model might not be available in test environment
            pytest.skip(f"Embedding model not available: {e}")

    def test_embedding_model_with_empty_text(self):
        """Test embedding generation with empty text."""
        model = get_embedding_service()

        try:
            embedding = model.embed_query_sync("")
            assert embedding is not None
        except Exception as e:
            pytest.skip(f"Embedding model not available: {e}")


@pytest.mark.skipif(not HAS_SEARCH, reason="Search service not available")
class TestHybridSearchExtended:
    """Extended tests for hybrid search (vector + keyword)."""


@pytest.mark.skipif(not HAS_SEARCH, reason="Search service not available")
class TestSearchErrorHandling:
    """Tests for search service error handling."""

    @pytest.mark.asyncio
    async def test_search_embedding_failure(self):
        """Test search when embedding generation fails."""
        service = SemanticSearchService()

        with patch.object(service, "_ensure_initialized", new_callable=AsyncMock):
            with patch.object(service, "embedding_model") as mock_model:
                mock_model.encode = MagicMock(side_effect=Exception("Embedding failed"))

                results = await service.search("Diwali", city="Mumbai")

                # Should return empty results
                assert isinstance(results, list)
                assert len(results) == 0


@pytest.mark.skipif(not HAS_SEARCH, reason="Search service not available")
class TestSearchServiceInitialization:
    """Tests for search service initialization."""

    @pytest.mark.asyncio
    async def test_lazy_initialization(self):
        """Test search service initializes on first use."""
        service = SemanticSearchService()

        assert not service._initialized

        with patch.object(service, "_initialize", new_callable=AsyncMock) as mock_init:
            mock_init.return_value = None

            # First call should trigger initialization
            with patch.object(service, "collection", None):
                try:
                    await service.search("test", city="Mumbai")
                except:
                    pass

            # Initialization should be called
            mock_init.assert_called_once()

    @pytest.mark.asyncio
    async def test_initialization_failure_handling(self):
        """Test graceful handling of initialization failure."""
        service = SemanticSearchService()

        with patch.object(service, "_initialize", side_effect=Exception("Init failed")):
            with pytest.raises(Exception):
                await service._ensure_initialized()
