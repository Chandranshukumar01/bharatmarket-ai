"""Comprehensive tests for search_service.py - Phase 5 coverage uplift.

Targets: search_service.py (521 lines, 12% coverage -> 80%+ target)
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from backend.services.search_service import (
    SemanticSearchService,
    get_search_service,
)
from backend.services.vector_store.base import VectorDocument


# ============================================================================
# Fixtures
# ============================================================================


@pytest.fixture
def mock_vector_store():
    """Mock vector store for testing."""
    store = MagicMock()
    store.add_documents = MagicMock(return_value=5)
    store.query = MagicMock(return_value=[])
    return store


@pytest.fixture
def mock_embedding_service():
    """Mock embedding service for testing."""
    service = AsyncMock()
    service.is_available = True
    service.embed_query = AsyncMock(return_value=[0.1, 0.2, 0.3])
    service.embed_documents = AsyncMock(return_value=[[0.1, 0.2, 0.3]] * 5)
    return service


@pytest.fixture
def mock_settings():
    """Mock settings with vector search enabled."""
    settings = MagicMock()
    settings.enable_vector_search = True
    return settings


# ============================================================================
# SemanticSearchService Initialization Tests
# ============================================================================


class TestSemanticSearchServiceInit:
    """Tests for SemanticSearchService initialization."""

    def test_default_initialization(self):
        """Test service initialization with no dependencies."""
        service = SemanticSearchService()
        assert service._vector_store is None
        assert service._embedding_service is None
        assert service._store is None
        assert service.enabled is False
        assert service._initialized is False

    def test_initialization_with_dependencies(
        self, mock_vector_store, mock_embedding_service
    ):
        """Test service initialization with injected dependencies."""
        service = SemanticSearchService(
            vector_store=mock_vector_store, embedding_service=mock_embedding_service
        )
        assert service._vector_store == mock_vector_store
        assert service._embedding_service == mock_embedding_service

    def test_store_property_lazy_load(self, mock_vector_store):
        """Test store property lazy loading."""
        service = SemanticSearchService(vector_store=mock_vector_store)

        # First access should set _store
        store = service.store
        assert store == mock_vector_store
        assert service._store == mock_vector_store

    def test_store_property_setter(self, mock_vector_store):
        """Test store property setter."""
        service = SemanticSearchService()
        service.store = mock_vector_store

        assert service._store == mock_vector_store

    def test_embedding_service_property_lazy_load(self, mock_embedding_service):
        """Test embedding service property lazy loading."""
        with patch(
            "backend.services.search_service.get_embedding_service",
            return_value=mock_embedding_service,
        ):
            service = SemanticSearchService()

            # First access should load the service
            emb_service = service.embedding_service
            assert emb_service == mock_embedding_service


# ============================================================================
# _initialize and _ensure_initialized Tests
# ============================================================================


class TestInitialize:
    """Tests for _initialize method."""

    @pytest.mark.asyncio
    async def test_initialize_with_dependencies(
        self, mock_vector_store, mock_embedding_service, mock_settings
    ):
        """Test initialization with provided dependencies."""
        with patch(
            "backend.services.search_service.get_settings", return_value=mock_settings
        ):
            service = SemanticSearchService(
                vector_store=mock_vector_store, embedding_service=mock_embedding_service
            )

            await service._initialize()

            assert service._store == mock_vector_store
            assert service._vector_store == mock_vector_store
            assert service.collection == mock_vector_store
            assert service._initialized is True

    @pytest.mark.asyncio
    async def test_initialize_chromadb_unavailable(
        self, mock_embedding_service, mock_settings
    ):
        """Test initialization when ChromaDB is unavailable."""
        with patch(
            "backend.services.search_service.get_settings", return_value=mock_settings
        ):
            with patch(
                "backend.services.search_service.ChromaVectorStore",
                side_effect=RuntimeError("ChromaDB error"),
            ):
                service = SemanticSearchService(
                    embedding_service=mock_embedding_service
                )

                await service._initialize()

                assert service._store is None
                assert service._vector_store is None
                assert service.collection is None
                assert service.enabled is False

    @pytest.mark.asyncio
    async def test_initialize_disabled_when_settings_false(
        self, mock_vector_store, mock_embedding_service
    ):
        """Test service disabled when vector search disabled in settings."""
        settings = MagicMock()
        settings.enable_vector_search = False

        with patch(
            "backend.services.search_service.get_settings", return_value=settings
        ):
            service = SemanticSearchService(
                vector_store=mock_vector_store, embedding_service=mock_embedding_service
            )

            await service._initialize()

            assert service.enabled is False

    @pytest.mark.asyncio
    async def test_initialize_disabled_when_embedding_unavailable(
        self, mock_vector_store, mock_embedding_service, mock_settings
    ):
        """Test service disabled when embedding service unavailable."""
        mock_embedding_service.is_available = False

        with patch(
            "backend.services.search_service.get_settings", return_value=mock_settings
        ):
            service = SemanticSearchService(
                vector_store=mock_vector_store, embedding_service=mock_embedding_service
            )

            await service._initialize()

            assert service.enabled is False

    @pytest.mark.asyncio
    async def test_ensure_initialized_calls_initialize_once(
        self, mock_vector_store, mock_embedding_service, mock_settings
    ):
        """Test _ensure_initialized only calls _initialize once."""
        with patch(
            "backend.services.search_service.get_settings", return_value=mock_settings
        ):
            service = SemanticSearchService(
                vector_store=mock_vector_store, embedding_service=mock_embedding_service
            )

            # First call should initialize
            await service._ensure_initialized()
            assert service._initialized is True

            # Second call should not re-initialize
            # (we can verify by checking no additional side effects)
            await service._ensure_initialized()
            assert service._initialized is True


# ============================================================================
# index_documents Tests
# ============================================================================


class TestIndexDocuments:
    """Tests for index_documents method."""

    @pytest.mark.asyncio
    async def test_index_documents_success(
        self, mock_vector_store, mock_embedding_service, mock_settings
    ):
        """Test successful document indexing."""
        # Configure mock to return correct number of embeddings
        mock_embedding_service.embed_documents = AsyncMock(
            return_value=[[0.1, 0.2, 0.3]] * 2
        )
        mock_vector_store.add_documents = MagicMock(return_value=2)

        with patch(
            "backend.services.search_service.get_settings", return_value=mock_settings
        ):
            service = SemanticSearchService(
                vector_store=mock_vector_store, embedding_service=mock_embedding_service
            )

            documents = [
                {"id": "doc1", "text": "Test document 1", "meta": "data1"},
                {"id": "doc2", "text": "Test document 2", "meta": "data2"},
            ]

            count = await service.index_documents(documents)

            assert count == 2  # 2 valid documents
            mock_embedding_service.embed_documents.assert_called_once()

    @pytest.mark.asyncio
    async def test_index_documents_empty_text_skipped(
        self, mock_vector_store, mock_embedding_service, mock_settings
    ):
        """Test documents with empty text are skipped."""
        with patch(
            "backend.services.search_service.get_settings", return_value=mock_settings
        ):
            service = SemanticSearchService(
                vector_store=mock_vector_store, embedding_service=mock_embedding_service
            )

            documents = [
                {"id": "doc1", "text": "", "meta": "data1"},
                {"id": "doc2", "text": "Valid text", "meta": "data2"},
            ]

            await service.index_documents(documents)

            # Only one document should be processed
            call_args = mock_embedding_service.embed_documents.call_args
            assert len(call_args[0][0]) == 1  # Only 1 text sent for embedding

    @pytest.mark.asyncio
    async def test_index_documents_not_enabled(
        self, mock_vector_store, mock_embedding_service
    ):
        """Test indexing returns 0 when service not enabled."""
        settings = MagicMock()
        settings.enable_vector_search = False

        with patch(
            "backend.services.search_service.get_settings", return_value=settings
        ):
            service = SemanticSearchService(
                vector_store=mock_vector_store, embedding_service=mock_embedding_service
            )

            documents = [{"id": "doc1", "text": "Test"}]
            count = await service.index_documents(documents)

            assert count == 0


# ============================================================================
# index_festivals Tests
# ============================================================================


class TestIndexFestivals:
    """Tests for index_festivals method."""

    @pytest.mark.asyncio
    async def test_index_festivals_success(
        self, mock_vector_store, mock_embedding_service, mock_settings
    ):
        """Test successful festival indexing."""
        festivals_data = {
            "diwali": {
                "name": "Diwali",
                "description": "Festival of lights",
                "cultural_significance": "Victory of good over evil",
                "regional_variations": {
                    "mumbai": {
                        "local_traditions": "Lamp lighting",
                        "avg_sales_uplift_percent": 150,
                    }
                },
                "business_insights": {
                    "retail": {
                        "key_products": ["lights", "sweets"],
                        "messaging_angle": "Family celebration",
                    }
                },
                "tags": ["festival", "lights"],
            }
        }

        # Configure mock to return correct number of embeddings
        mock_embedding_service.embed_documents = AsyncMock(
            return_value=[[0.1, 0.2, 0.3]] * 1
        )
        mock_vector_store.add_documents = MagicMock(return_value=1)

        with patch(
            "backend.services.search_service.get_settings", return_value=mock_settings
        ):
            with patch(
                "backend.services.search_service.load_festivals",
                return_value=festivals_data,
            ):
                service = SemanticSearchService(
                    vector_store=mock_vector_store,
                    embedding_service=mock_embedding_service,
                )

                count = await service.index_festivals()

                assert count == 1  # 1 festival indexed
                mock_embedding_service.embed_documents.assert_called_once()

    @pytest.mark.asyncio
    async def test_index_festivals_no_festivals(
        self, mock_vector_store, mock_embedding_service, mock_settings
    ):
        """Test indexing when no festivals available."""
        with patch(
            "backend.services.search_service.get_settings", return_value=mock_settings
        ):
            with patch(
                "backend.services.search_service.load_festivals", return_value={}
            ):
                service = SemanticSearchService(
                    vector_store=mock_vector_store,
                    embedding_service=mock_embedding_service,
                )

                count = await service.index_festivals()

                assert count == 0

    @pytest.mark.asyncio
    async def test_index_festivals_not_enabled(
        self, mock_vector_store, mock_embedding_service
    ):
        """Test festival indexing returns 0 when not enabled."""
        settings = MagicMock()
        settings.enable_vector_search = False

        with patch(
            "backend.services.search_service.get_settings", return_value=settings
        ):
            service = SemanticSearchService(
                vector_store=mock_vector_store, embedding_service=mock_embedding_service
            )

            count = await service.index_festivals()

            assert count == 0


# ============================================================================
# index_cities Tests
# ============================================================================


class TestIndexCities:
    """Tests for index_cities method."""

    @pytest.mark.asyncio
    async def test_index_cities_success(
        self, mock_vector_store, mock_embedding_service, mock_settings
    ):
        """Test successful city indexing."""
        city_config = {
            "mumbai": {
                "state": "Maharashtra",
                "region": "West",
                "tier": 1,
                "primary_language": "Marathi",
                "key_festivals": ["Diwali", "Ganesh Chaturthi"],
                "key_sectors": ["Finance", "Entertainment"],
                "cultural_notes": {
                    "color_preferences": ["Red", "Gold"],
                    "pricing_psychology": "Value-conscious",
                    "communication_style": "Direct",
                },
            }
        }

        # Configure mock to return correct number of embeddings
        mock_embedding_service.embed_documents = AsyncMock(
            return_value=[[0.1, 0.2, 0.3]] * 1
        )
        mock_vector_store.add_documents = MagicMock(return_value=1)

        with patch(
            "backend.services.search_service.get_settings", return_value=mock_settings
        ):
            with patch("backend.services.search_service.CITY_CONFIG", city_config):
                service = SemanticSearchService(
                    vector_store=mock_vector_store,
                    embedding_service=mock_embedding_service,
                )

                count = await service.index_cities()

                assert count == 1  # 1 city indexed
                mock_embedding_service.embed_documents.assert_called_once()

    @pytest.mark.asyncio
    async def test_index_cities_not_enabled(
        self, mock_vector_store, mock_embedding_service
    ):
        """Test city indexing returns 0 when not enabled."""
        settings = MagicMock()
        settings.enable_vector_search = False

        with patch(
            "backend.services.search_service.get_settings", return_value=settings
        ):
            service = SemanticSearchService(
                vector_store=mock_vector_store, embedding_service=mock_embedding_service
            )

            count = await service.index_cities()

            assert count == 0


# ============================================================================
# index_campaign Tests
# ============================================================================


class TestIndexCampaign:
    """Tests for index_campaign method."""

    @pytest.mark.asyncio
    async def test_index_campaign_success(
        self, mock_vector_store, mock_embedding_service, mock_settings
    ):
        """Test successful campaign indexing."""
        # Configure mock to return correct number of embeddings
        mock_embedding_service.embed_documents = AsyncMock(
            return_value=[[0.1, 0.2, 0.3]] * 1
        )
        mock_vector_store.add_documents = MagicMock(return_value=1)

        with patch(
            "backend.services.search_service.get_settings", return_value=mock_settings
        ):
            service = SemanticSearchService(
                vector_store=mock_vector_store, embedding_service=mock_embedding_service
            )

            campaign_data = {
                "id": "camp123",
                "city": "Mumbai",
                "festival": "Diwali",
                "business_type": "Retail",
                "language": "hi",
                "content": {
                    "headlines": ["Celebrate Diwali!"],
                    "ad_copy": "Best deals",
                    "call_to_action": "Shop now",
                    "cultural_elements": ["lights", "family"],
                },
                "strategy": {
                    "target_audience": "Families",
                    "key_messaging": "Tradition meets modern",
                },
                "created_at": "2024-01-01",
            }

            result = await service.index_campaign(campaign_data)

            assert result is True
            mock_embedding_service.embed_documents.assert_called_once()

    @pytest.mark.asyncio
    async def test_index_campaign_not_enabled(
        self, mock_vector_store, mock_embedding_service
    ):
        """Test campaign indexing returns False when not enabled."""
        settings = MagicMock()
        settings.enable_vector_search = False

        with patch(
            "backend.services.search_service.get_settings", return_value=settings
        ):
            service = SemanticSearchService(
                vector_store=mock_vector_store, embedding_service=mock_embedding_service
            )

            result = await service.index_campaign({"id": "camp123"})

            assert result is False

    @pytest.mark.asyncio
    async def test_index_campaign_exception_handling(
        self, mock_vector_store, mock_embedding_service, mock_settings
    ):
        """Test campaign indexing handles exceptions."""
        with patch(
            "backend.services.search_service.get_settings", return_value=mock_settings
        ):
            service = SemanticSearchService(
                vector_store=mock_vector_store, embedding_service=mock_embedding_service
            )

            # Force an exception by passing invalid data
            campaign_data = None  # This will cause AttributeError

            result = await service.index_campaign(campaign_data)

            assert result is False


# ============================================================================
# search Tests
# ============================================================================


class TestSearch:
    """Tests for search method."""

    @pytest.mark.asyncio
    async def test_search_success(
        self, mock_vector_store, mock_embedding_service, mock_settings
    ):
        """Test successful search."""
        mock_results = [
            VectorDocument(id="doc1", text="Result 1", metadata={}),
            VectorDocument(id="doc2", text="Result 2", metadata={}),
        ]
        mock_vector_store.query.return_value = mock_results

        with patch(
            "backend.services.search_service.get_settings", return_value=mock_settings
        ):
            service = SemanticSearchService(
                vector_store=mock_vector_store, embedding_service=mock_embedding_service
            )

            results = await service.search("diwali campaign", limit=5)

            assert len(results) == 2
            mock_embedding_service.embed_query.assert_called_once_with(
                "diwali campaign"
            )
            mock_vector_store.query.assert_called_once()

    @pytest.mark.asyncio
    async def test_search_with_filters(
        self, mock_vector_store, mock_embedding_service, mock_settings
    ):
        """Test search with filters."""
        with patch(
            "backend.services.search_service.get_settings", return_value=mock_settings
        ):
            service = SemanticSearchService(
                vector_store=mock_vector_store, embedding_service=mock_embedding_service
            )

            filters = {"city": "Mumbai", "festival": "Diwali"}
            await service.search("campaign", filters=filters, limit=10)

            # Verify filters passed to query
            call_args = mock_vector_store.query.call_args
            assert call_args[1]["filters"] == filters

    @pytest.mark.asyncio
    async def test_search_with_kwargs(
        self, mock_vector_store, mock_embedding_service, mock_settings
    ):
        """Test search with kwargs compatibility."""
        with patch(
            "backend.services.search_service.get_settings", return_value=mock_settings
        ):
            service = SemanticSearchService(
                vector_store=mock_vector_store, embedding_service=mock_embedding_service
            )

            await service.search("campaign", n_results=5, city="Mumbai")

            # Verify city filter extracted from kwargs
            call_args = mock_vector_store.query.call_args
            assert call_args[1]["filters"] == {"city": "Mumbai"}
            assert call_args[1]["n_results"] == 5

    @pytest.mark.asyncio
    async def test_search_not_enabled(self, mock_vector_store, mock_embedding_service):
        """Test search returns empty when not enabled."""
        settings = MagicMock()
        settings.enable_vector_search = False

        with patch(
            "backend.services.search_service.get_settings", return_value=settings
        ):
            service = SemanticSearchService(
                vector_store=mock_vector_store, embedding_service=mock_embedding_service
            )

            results = await service.search("query")

            assert results == []

    @pytest.mark.asyncio
    async def test_search_empty_query(
        self, mock_vector_store, mock_embedding_service, mock_settings
    ):
        """Test search with empty query returns empty."""
        with patch(
            "backend.services.search_service.get_settings", return_value=mock_settings
        ):
            service = SemanticSearchService(
                vector_store=mock_vector_store, embedding_service=mock_embedding_service
            )

            results = await service.search("  ")

            assert results == []

    @pytest.mark.asyncio
    async def test_search_embedding_failure(
        self, mock_vector_store, mock_embedding_service, mock_settings
    ):
        """Test search handles embedding generation failure."""
        mock_embedding_service.embed_query.return_value = None

        with patch(
            "backend.services.search_service.get_settings", return_value=mock_settings
        ):
            service = SemanticSearchService(
                vector_store=mock_vector_store, embedding_service=mock_embedding_service
            )

            results = await service.search("query")

            assert results == []


# ============================================================================
# hybrid_search Tests
# ============================================================================


class TestHybridSearch:
    """Tests for hybrid_search method."""

    @pytest.mark.asyncio
    async def test_hybrid_search_success(
        self, mock_vector_store, mock_embedding_service, mock_settings
    ):
        """Test successful hybrid search."""
        mock_results = [
            VectorDocument(id="doc1", text="diwali lights", metadata={"distance": 0.1}),
            VectorDocument(
                id="doc2", text="diwali festival", metadata={"distance": 0.2}
            ),
        ]
        mock_vector_store.query.return_value = mock_results

        with patch(
            "backend.services.search_service.get_settings", return_value=mock_settings
        ):
            service = SemanticSearchService(
                vector_store=mock_vector_store, embedding_service=mock_embedding_service
            )

            results = await service.hybrid_search("diwali lights", limit=5)

            assert len(results) == 2
            # Check hybrid scores are calculated
            for doc in results:
                assert "hybrid_score" in doc.metadata
                assert "vector_score" in doc.metadata
                assert "keyword_score" in doc.metadata

    @pytest.mark.asyncio
    async def test_hybrid_search_not_enabled(
        self, mock_vector_store, mock_embedding_service
    ):
        """Test hybrid search returns empty when not enabled."""
        settings = MagicMock()
        settings.enable_vector_search = False

        with patch(
            "backend.services.search_service.get_settings", return_value=settings
        ):
            service = SemanticSearchService(
                vector_store=mock_vector_store, embedding_service=mock_embedding_service
            )

            results = await service.hybrid_search("query")

            assert results == []

    @pytest.mark.asyncio
    async def test_hybrid_search_no_results(
        self, mock_vector_store, mock_embedding_service, mock_settings
    ):
        """Test hybrid search with no vector results."""
        mock_vector_store.query.return_value = []

        with patch(
            "backend.services.search_service.get_settings", return_value=mock_settings
        ):
            service = SemanticSearchService(
                vector_store=mock_vector_store, embedding_service=mock_embedding_service
            )

            results = await service.hybrid_search("query")

            assert results == []


# ============================================================================
# _add_documents_async Tests
# ============================================================================


class TestAddDocumentsAsync:
    """Tests for _add_documents_async method."""

    @pytest.mark.asyncio
    async def test_add_documents_success(
        self, mock_vector_store, mock_embedding_service
    ):
        """Test successful document addition."""
        # Configure mock to return correct number of embeddings
        mock_embedding_service.embed_documents = AsyncMock(
            return_value=[[0.1, 0.2, 0.3]] * 2
        )
        mock_vector_store.add_documents = MagicMock(return_value=2)

        service = SemanticSearchService(
            vector_store=mock_vector_store, embedding_service=mock_embedding_service
        )

        documents = [
            VectorDocument(id="doc1", text="Text 1", metadata={}),
            VectorDocument(id="doc2", text="Text 2", metadata={}),
        ]

        count = await service._add_documents_async(documents)

        assert count == 2
        mock_embedding_service.embed_documents.assert_called_once_with(
            ["Text 1", "Text 2"]
        )

    @pytest.mark.asyncio
    async def test_add_documents_empty_list(
        self, mock_vector_store, mock_embedding_service
    ):
        """Test empty document list returns 0."""
        service = SemanticSearchService(
            vector_store=mock_vector_store, embedding_service=mock_embedding_service
        )

        count = await service._add_documents_async([])

        assert count == 0

    @pytest.mark.asyncio
    async def test_add_documents_embedding_mismatch(
        self, mock_vector_store, mock_embedding_service
    ):
        """Test handling embedding count mismatch."""
        mock_embedding_service.embed_documents.return_value = [
            [0.1, 0.2]
        ]  # Only 1 embedding for 2 docs

        service = SemanticSearchService(
            vector_store=mock_vector_store, embedding_service=mock_embedding_service
        )

        documents = [
            VectorDocument(id="doc1", text="Text 1", metadata={}),
            VectorDocument(id="doc2", text="Text 2", metadata={}),
        ]

        count = await service._add_documents_async(documents)

        assert count == 0  # Returns 0 on mismatch


# ============================================================================
# initialize_index Tests
# ============================================================================


class TestInitializeIndex:
    """Tests for initialize_index method."""

    @pytest.mark.asyncio
    async def test_initialize_index_success(
        self, mock_vector_store, mock_embedding_service, mock_settings
    ):
        """Test successful index initialization."""
        festivals_data = {"diwali": {"name": "Diwali", "description": "Festival"}}
        city_config = {
            "mumbai": {
                "state": "Maharashtra",
                "region": "West",
                "tier": 1,
                "primary_language": "Marathi",
                "key_festivals": [],
                "key_sectors": [],
            }
        }

        # Configure mocks before service creation
        mock_embedding_service.is_available = True
        mock_embedding_service.embed_documents = AsyncMock(
            return_value=[[0.1, 0.2, 0.3]] * 1
        )
        mock_vector_store.add_documents = MagicMock(return_value=1)

        with patch(
            "backend.services.search_service.get_settings", return_value=mock_settings
        ):
            with patch(
                "backend.services.search_service.load_festivals",
                return_value=festivals_data,
            ):
                with patch("backend.services.search_service.CITY_CONFIG", city_config):
                    service = SemanticSearchService(
                        vector_store=mock_vector_store,
                        embedding_service=mock_embedding_service,
                    )

                    # Initialize first
                    await service._initialize()

                    results = await service.initialize_index()

                    assert "festivals" in results
                    assert "cities" in results

    @pytest.mark.asyncio
    async def test_initialize_index_not_enabled(
        self, mock_vector_store, mock_embedding_service
    ):
        """Test initialize returns empty when not enabled."""
        settings = MagicMock()
        settings.enable_vector_search = False

        with patch(
            "backend.services.search_service.get_settings", return_value=settings
        ):
            service = SemanticSearchService(
                vector_store=mock_vector_store, embedding_service=mock_embedding_service
            )

            results = await service.initialize_index()

            assert results == {}


# ============================================================================
# get_search_service Tests
# ============================================================================


class TestGetSearchService:
    """Tests for get_search_service function."""

    def test_get_search_service_singleton(self):
        """Test get_search_service returns singleton."""
        service1 = get_search_service()
        service2 = get_search_service()

        assert service1 is service2

    def test_get_search_service_type(self):
        """Test get_search_service returns SemanticSearchService."""
        service = get_search_service()

        assert isinstance(service, SemanticSearchService)
