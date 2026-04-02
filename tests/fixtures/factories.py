"""Test data factory fixtures.

Provides factories for creating test data objects.
"""
import pytest


@pytest.fixture
def search_result_factory():
    """Factory for creating search result test data."""
    from tests.factories import SearchResult, make_search_results
    return {
        "single": SearchResult,
        "multiple": make_search_results
    }


@pytest.fixture
def campaign_factory():
    """Factory for creating campaign test data."""
    from tests.factories import CampaignData, CampaignResult
    return {
        "request": CampaignData,
        "result": CampaignResult
    }


@pytest.fixture
def vector_document_factory():
    """Factory for creating vector document test data."""
    from tests.factories import VectorDocument, make_vector_documents
    return {
        "single": VectorDocument,
        "multiple": make_vector_documents
    }


@pytest.fixture
def fake_llm():
    """Fake LLM for unit tests - never hits real API."""
    from tests.fakes import FakeLLM
    return FakeLLM(seed=42)


@pytest.fixture
def fake_gemini():
    """Fake Gemini provider for testing."""
    from tests.fakes import FakeGeminiProvider
    return FakeGeminiProvider(api_key="test-key")


@pytest.fixture
def fake_chroma_store():
    """Fake ChromaDB store for testing."""
    from tests.fakes import FakeChromaStore
    return FakeChromaStore()


@pytest.fixture
def fake_neo4j_driver():
    """Fake Neo4j driver for testing."""
    from tests.fakes import FakeNeo4jDriver
    return FakeNeo4jDriver()
