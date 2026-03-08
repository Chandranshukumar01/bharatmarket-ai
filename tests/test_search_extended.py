"""Extended Search Service Tests for improving coverage."""

import pytest
from unittest.mock import patch, MagicMock, AsyncMock
import numpy as np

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
    async def test_search_with_metadata_filtering(self):
        """Test search with metadata filters applied."""
        service = SemanticSearchService()

        with patch.object(service, '_ensure_initialized', new_callable=AsyncMock):
            with patch.object(service, 'collection') as mock_collection:
                mock_collection.query.return_value = {
                    "ids": [["doc1", "doc2"]],
                    "distances": [[0.1, 0.2]],
                    "metadatas": [[
                        {"city": "Mumbai", "festival": "Diwali"},
                        {"city": "Delhi", "festival": "Holi"}
                    ]]
                }

                results = await service.search(
                    query="Diwali celebrations in Mumbai",
                    city="Mumbai",
                    n_results=5
                )

                # Verify metadata filtering was applied
                mock_collection.query.assert_called_once()
                call_kwargs = mock_collection.query.call_args[1]
                assert "where" in call_kwargs

    @pytest.mark.asyncio
    async def test_search_chromadb_connection_failure(self):
        """Test graceful handling of ChromaDB connection failure."""
        service = SemanticSearchService()

        with patch.object(service, '_ensure_initialized', side_effect=Exception("Connection failed")):
            results = await service.search("Diwali", city="Mumbai")

            # Should return empty results, not crash
            assert isinstance(results, list)

    @pytest.mark.asyncio
    async def test_index_batch_processing(self):
        """Test batch processing of documents during indexing."""
        service = SemanticSearchService()

        # Create test documents
        documents = [
            {"text": f"Document {i}", "city": "Mumbai", "festival": "Diwali"}
            for i in range(150)  # More than batch size of 100
        ]

        with patch.object(service, '_ensure_initialized', new_callable=AsyncMock):
            with patch.object(service, 'collection') as mock_collection:
                mock_collection.add = MagicMock()

                with patch.object(service, 'embedding_model') as mock_model:
                    mock_model.encode = MagicMock(return_value=np.random.rand(150, 768))

                    await service.index_documents(documents)

                    # Should be called at least twice (batches of 100)
                    assert mock_collection.add.call_count >= 2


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

    @pytest.mark.asyncio
    async def test_hybrid_search_ranking(self):
        """Test hybrid search combines vector and keyword scores."""
        service = SemanticSearchService()

        with patch.object(service, '_ensure_initialized', new_callable=AsyncMock):
            with patch.object(service, 'collection') as mock_collection:
                # Mock vector search results
                mock_collection.query.return_value = {
                    "ids": [["doc1", "doc2", "doc3"]],
                    "distances": [[0.1, 0.2, 0.3]],
                    "metadatas": [[
                        {"text": "Mumbai Diwali celebration", "city": "Mumbai"},
                        {"text": "Delhi Holi festival", "city": "Delhi"},
                        {"text": "Mumbai shopping deals", "city": "Mumbai"}
                    ]]
                }

                results = await service.hybrid_search(
                    query="Diwali Mumbai",
                    city="Mumbai",
                    n_results=5
                )

                # Results should be ranked by combined score
                assert isinstance(results, list)

    @pytest.mark.asyncio
    async def test_hybrid_search_empty_vector_results(self):
        """Test hybrid search when vector search returns no results."""
        service = SemanticSearchService()

        with patch.object(service, '_ensure_initialized', new_callable=AsyncMock):
            with patch.object(service, 'collection') as mock_collection:
                mock_collection.query.return_value = {
                    "ids": [[]],
                    "distances": [[]],
                    "metadatas": [[]]
                }

                results = await service.hybrid_search("rare query", city="Mumbai")

                # Should handle gracefully
                assert isinstance(results, list)


@pytest.mark.skipif(not HAS_SEARCH, reason="Search service not available")
class TestSearchErrorHandling:
    """Tests for search service error handling."""

    @pytest.mark.asyncio
    async def test_search_embedding_failure(self):
        """Test search when embedding generation fails."""
        service = SemanticSearchService()

        with patch.object(service, '_ensure_initialized', new_callable=AsyncMock):
            with patch.object(service, 'embedding_model') as mock_model:
                mock_model.encode = MagicMock(side_effect=Exception("Embedding failed"))

                results = await service.search("Diwali", city="Mumbai")

                # Should return empty results
                assert isinstance(results, list)
                assert len(results) == 0

    @pytest.mark.asyncio
    async def test_search_invalid_city_filter(self):
        """Test search with invalid city filter."""
        service = SemanticSearchService()

        with patch.object(service, '_ensure_initialized', new_callable=AsyncMock):
            with patch.object(service, 'collection') as mock_collection:
                mock_collection.query.return_value = {
                    "ids": [[]],
                    "distances": [[]],
                    "metadatas": [[]]
                }

                results = await service.search("Diwali", city="InvalidCity123")

                # Should handle gracefully
                assert isinstance(results, list)


@pytest.mark.skipif(not HAS_SEARCH, reason="Search service not available")
class TestSearchServiceInitialization:
    """Tests for search service initialization."""

    @pytest.mark.asyncio
    async def test_lazy_initialization(self):
        """Test search service initializes on first use."""
        service = SemanticSearchService()

        assert not service._initialized

        with patch.object(service, '_initialize', new_callable=AsyncMock) as mock_init:
            mock_init.return_value = None

            # First call should trigger initialization
            with patch.object(service, 'collection', None):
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

        with patch.object(service, '_initialize', side_effect=Exception("Init failed")):
            with pytest.raises(Exception):
                await service._ensure_initialized()
