"""Layered fixtures for search service unit tests.

STRICT DISCIPLINE:
- Layered fixtures (mock_index → search_service)
- NO real indexing engine
- NO file system access
- NO timing-based assertions
"""

from unittest.mock import AsyncMock, MagicMock

import pytest


@pytest.fixture
def mock_index():
    """Mock vector index with query/add/delete operations."""
    index = MagicMock()
    index.query = MagicMock(return_value=[])
    index.add_documents = MagicMock(return_value=0)
    index.delete = MagicMock(return_value=True)
    index.update = MagicMock(return_value=True)
    index.get = MagicMock(return_value=None)
    return index


@pytest.fixture
def mock_embedding_service():
    """Mock embedding service for vector generation."""
    embeddings = MagicMock()
    embeddings.embed_query = AsyncMock(return_value=[0.1, 0.2, 0.3, 0.4, 0.5])
    embeddings.embed_documents = AsyncMock(
        return_value=[[0.1, 0.2, 0.3, 0.4, 0.5], [0.2, 0.3, 0.4, 0.5, 0.6]]
    )
    embeddings.is_available = True
    return embeddings


@pytest.fixture
def search_service_factory():
    """Factory for creating SemanticSearchService with mocked dependencies."""
    from apps.backend.services.search_service import SemanticSearchService

    def _create(mock_index=None, mock_embeddings=None):
        service = SemanticSearchService()
        if mock_index:
            service._vector_store = mock_index
            service._store = mock_index
        if mock_embeddings:
            service._embedding_service = mock_embeddings
        # Only set initialized/enabled when deps are provided (for backward compatibility)
        if mock_index or mock_embeddings:
            service._initialized = True
            service.enabled = True
        return service

    return _create


@pytest.fixture
def search_service(search_service_factory, mock_index, mock_embedding_service):
    """Pre-configured search service with mocked dependencies."""
    return search_service_factory(mock_index, mock_embedding_service)


@pytest.fixture
def sample_documents():
    """Sample documents for indexing tests."""
    return [
        {
            "id": "doc1",
            "text": "Diwali festival in Mumbai",
            "metadata": {"city": "mumbai", "type": "festival"},
        },
        {
            "id": "doc2",
            "text": "Holi celebrations in Delhi",
            "metadata": {"city": "delhi", "type": "festival"},
        },
        {
            "id": "doc3",
            "text": "Retail business tips",
            "metadata": {"category": "business", "type": "guide"},
        },
    ]


@pytest.fixture
def test_city_mumbai():
    """Test city fixture for Mumbai."""
    return "mumbai"


@pytest.fixture
def mock_vector_results():
    """Mock vector search results."""
    from apps.backend.domain.ai.vector_store.base import VectorDocument

    return [
        VectorDocument(
            id="doc1",
            text="Diwali festival in Mumbai",
            metadata={"score": 0.95, "city": "mumbai"},
            distance=0.05,
        ),
        VectorDocument(
            id="doc2",
            text="Holi celebrations in Delhi",
            metadata={"score": 0.85, "city": "delhi"},
            distance=0.15,
        ),
    ]
