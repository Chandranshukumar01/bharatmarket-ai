"""External service mock fixtures.

Provides mocks for external dependencies like ChromaDB, Neo4j, Prophet.
"""

from unittest.mock import MagicMock, patch

import pandas as pd
import pytest


@pytest.fixture
def mock_chroma_store():
    """Mock ChromaDB vector store for search tests."""
    with patch("backend.services.vector_store.chroma_store.ChromaVectorStore") as mock:
        mock_instance = MagicMock()
        mock_instance.query.return_value = [
            {
                "text": "Diwali celebrations in Mumbai",
                "score": 0.95,
                "metadata": {"city": "Mumbai", "festival": "Diwali"},
            },
            {
                "text": "Ganesh Chaturthi in Mumbai",
                "score": 0.85,
                "metadata": {"city": "Mumbai", "festival": "Ganesh Chaturthi"},
            },
        ]
        mock_instance.add_documents.return_value = 10
        mock_instance.collection_count.return_value = 100
        mock.return_value = mock_instance
        yield mock


@pytest.fixture
def mock_neo4j_driver():
    """Mock Neo4j driver for graph tests."""
    with patch("backend.services.clients.get_neo4j_driver") as mock:
        driver = MagicMock()
        session = MagicMock()
        result = MagicMock()

        result.single.return_value = {
            "city": "Jaipur",
            "festival": "Diwali",
            "uplift": 25.0,
            "impact": 4,
            "angle": "Celebrate with tradition and light",
        }

        session.run.return_value = result
        driver.session.return_value.__enter__ = lambda s: session
        driver.session.return_value.__exit__ = MagicMock(return_value=False)
        mock.return_value = driver
        yield mock


@pytest.fixture
def mock_prophet():
    """Mock Prophet for time series forecasting tests."""
    with patch("backend.services.timegpt_service.prophet") as mock:
        model = MagicMock()
        model.fit.return_value = None

        future_dates = pd.date_range("2026-01-01", periods=7)
        model.predict.return_value = pd.DataFrame(
            {
                "ds": future_dates,
                "yhat": [100.0, 110.0, 105.0, 120.0, 115.0, 130.0, 125.0],
                "yhat_lower": [90.0, 100.0, 95.0, 110.0, 105.0, 120.0, 115.0],
                "yhat_upper": [110.0, 120.0, 115.0, 130.0, 125.0, 140.0, 135.0],
            }
        )

        mock.Prophet.return_value = model
        yield mock


@pytest.fixture
def mock_chromadb_client():
    """Mock ChromaDB HTTP client for direct API calls."""
    with patch("chromadb.HttpClient") as mock:
        client = MagicMock()
        collection = MagicMock()

        collection.query.return_value = {
            "ids": [["doc1", "doc2"]],
            "documents": [["Diwali in Mumbai", "Festival season"]],
            "metadatas": [[{"city": "Mumbai"}, {"city": "Mumbai"}]],
            "distances": [[0.1, 0.2]],
        }
        collection.add.return_value = None
        client.get_or_create_collection.return_value = collection
        mock.return_value = client
        yield mock


@pytest.fixture
def mock_requests_post():
    """Mock requests.post for external API calls."""
    with patch("requests.post") as mock:
        response = MagicMock()
        response.status_code = 200
        response.json.return_value = {"status": "success", "data": {}}
        mock.return_value = response
        yield mock


@pytest.fixture
def mock_async_redis():
    """Provide a fresh fake Redis instance for a test."""
    from tests.fixtures.infrastructure import FakeRedis

    fake = FakeRedis()
    yield fake
    fake.clear()


@pytest.fixture
def mock_async_db_session():
    """Provide a fresh fake async DB session."""
    from tests.fixtures.infrastructure import FakeAsyncSession

    session = FakeAsyncSession()
    yield session
