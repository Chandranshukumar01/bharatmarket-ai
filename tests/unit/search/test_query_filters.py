"""Tests for metadata filtering behavior.

BEHAVIOR: Filter application on search results
LINE BUDGET: ≤150 lines | TEST BUDGET: ≤10 tests
NAMING: test_<behavior>__<condition>__<expected>
"""

import pytest

pytestmark = pytest.mark.unit

from unittest.mock import MagicMock


class TestMetadataFiltering:
    """Filter by metadata fields."""

    @pytest.mark.asyncio
    async def test_filter__by_city__returns_only_matching_city(
        self, search_service, mock_index, mock_embedding_service, test_city_mumbai
    ):
        """BEHAVIOR_ID: SEARCH_049
        SRCH_FILTER_001: City filter returns only documents for that city."""
        from apps.backend.domain.ai.vector_store.base import VectorDocument

        docs = [
            VectorDocument(
                id="m1", text="Mumbai doc", metadata={"score": 0.9, "city": test_city_mumbai}
            ),
            VectorDocument(id="d1", text="Delhi doc", metadata={"score": 0.85, "city": "delhi"}),
            VectorDocument(
                id="m2", text="Another Mumbai", metadata={"score": 0.8, "city": test_city_mumbai}
            ),
        ]
        mock_index.query.return_value = docs
        mock_embedding_service.embed_query = MagicMock(return_value=[0.1])

        results = await search_service.search("festival", filters={"city": test_city_mumbai})

        assert len(results) == 2
        for r in results:
            assert r.metadata.get("city") == test_city_mumbai

    @pytest.mark.asyncio
    async def test_filter__by_type__returns_only_matching_type(
        self, search_service, mock_index, mock_embedding_service
    ):
        """BEHAVIOR_ID: SEARCH_050
        SRCH_FILTER_002: Type filter returns only documents of that type."""
        from apps.backend.domain.ai.vector_store.base import VectorDocument

        docs = [
            VectorDocument(id="g1", text="Guide doc", metadata={"score": 0.9, "type": "guide"}),
            VectorDocument(
                id="f1", text="Festival doc", metadata={"score": 0.85, "type": "festival"}
            ),
            VectorDocument(id="g2", text="Another guide", metadata={"score": 0.8, "type": "guide"}),
        ]
        mock_index.query.return_value = docs
        mock_embedding_service.embed_query = MagicMock(return_value=[0.1])

        results = await search_service.search("query", filters={"type": "guide"})

        assert len(results) == 2
        for r in results:
            assert r.metadata.get("type") == "guide"

    @pytest.mark.asyncio
    async def test_filter__multiple_fields__applies_all_conditions(
        self, search_service, mock_index, mock_embedding_service, test_city_mumbai
    ):
        """BEHAVIOR_ID: SEARCH_051
        SRCH_FILTER_003: Multiple filter fields apply AND logic."""
        from apps.backend.domain.ai.vector_store.base import VectorDocument

        docs = [
            VectorDocument(
                id="m_g",
                text="Mumbai Guide",
                metadata={"score": 0.9, "city": test_city_mumbai, "type": "guide"},
            ),
            VectorDocument(
                id="m_f",
                text="Mumbai Festival",
                metadata={"score": 0.85, "city": test_city_mumbai, "type": "festival"},
            ),
            VectorDocument(
                id="d_g",
                text="Delhi Guide",
                metadata={"score": 0.8, "city": "delhi", "type": "guide"},
            ),
        ]
        mock_index.query.return_value = docs
        mock_embedding_service.embed_query = MagicMock(return_value=[0.1])

        results = await search_service.search(
            "query", filters={"city": test_city_mumbai, "type": "guide"}
        )

        assert len(results) == 1
        assert results[0].id == "m_g"

    @pytest.mark.asyncio
    async def test_filter__no_matches__returns_empty(
        self, search_service, mock_index, mock_embedding_service
    ):
        """BEHAVIOR_ID: SEARCH_052
        SRCH_FILTER_004: Filter with no matches returns empty list."""
        from apps.backend.domain.ai.vector_store.base import VectorDocument

        docs = [
            VectorDocument(id="d1", text="Delhi doc", metadata={"score": 0.9, "city": "delhi"}),
        ]
        mock_index.query.return_value = docs
        mock_embedding_service.embed_query = MagicMock(return_value=[0.1])

        results = await search_service.search("query", filters={"city": "bangalore"})

        assert results == []

    @pytest.mark.asyncio
    async def test_filter__empty_filter_dict__returns_unfiltered(
        self, search_service, mock_index, mock_embedding_service, test_city_mumbai
    ):
        """BEHAVIOR_ID: SEARCH_053
        SRCH_FILTER_005: Empty filter returns all results."""
        from apps.backend.domain.ai.vector_store.base import VectorDocument

        docs = [
            VectorDocument(
                id="d1", text="Doc 1", metadata={"score": 0.9, "city": test_city_mumbai}
            ),
            VectorDocument(id="d2", text="Doc 2", metadata={"score": 0.8, "city": "delhi"}),
        ]
        mock_index.query.return_value = docs
        mock_embedding_service.embed_query = MagicMock(return_value=[0.1])

        results = await search_service.search("query", filters={})

        assert len(results) == 2
