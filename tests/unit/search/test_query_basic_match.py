"""Tests for basic query matching behavior.

BEHAVIOR: Match correctness (not ranking)
LINE BUDGET: ≤150 lines | TEST BUDGET: ≤10 tests
NAMING: test_<behavior>__<condition>__<expected>
"""

import pytest

pytestmark = pytest.mark.unit

from unittest.mock import MagicMock


class TestBasicQueryMatching:
    """Core matching correctness - exact and semantic matches."""

    @pytest.mark.asyncio
    async def test_query__exact_term_match__returns_relevant_docs(
        self, search_service, mock_index, mock_embedding_service
    ):
        """BEHAVIOR_ID: SEARCH_038
        SRCH_MATCH_001: Exact term query returns semantically relevant documents."""
        from apps.backend.domain.ai.vector_store.base import VectorDocument

        # Arrange
        expected_results = [
            VectorDocument(
                id="fest_diwali", text="Diwali festival celebrations", metadata={"score": 0.95}
            )
        ]
        mock_index.query.return_value = expected_results
        mock_embedding_service.embed_query = MagicMock(return_value=[0.1, 0.2, 0.3])

        # Act
        results = await search_service.search("diwali")

        # Assert
        assert len(results) == 1
        assert results[0].id == "fest_diwali"
        mock_embedding_service.embed_query.assert_called_once_with("diwali")

    @pytest.mark.asyncio
    async def test_query__partial_match__returns_related_docs(
        self, search_service, mock_index, mock_embedding_service
    ):
        """BEHAVIOR_ID: SEARCH_039
        SRCH_MATCH_002: Partial query returns related documents."""
        from apps.backend.domain.ai.vector_store.base import VectorDocument

        expected_results = [
            VectorDocument(id="doc1", text="festival info", metadata={"score": 0.8}),
            VectorDocument(id="doc2", text="celebration guide", metadata={"score": 0.7}),
        ]
        mock_index.query.return_value = expected_results
        mock_embedding_service.embed_query = MagicMock(return_value=[0.1, 0.2, 0.3])

        results = await search_service.search("fest")

        assert len(results) == 2

    @pytest.mark.asyncio
    async def test_query__embedding_failure__returns_empty_gracefully(
        self, search_service, mock_embedding_service
    ):
        """BEHAVIOR_ID: SEARCH_040
        SRCH_MATCH_003: Embedding failure returns empty list gracefully."""
        mock_embedding_service.embed_query = MagicMock(return_value=None)

        results = await search_service.search("query")

        assert results == []

    @pytest.mark.asyncio
    async def test_query__no_results__returns_empty_list(
        self, search_service, mock_index, mock_embedding_service
    ):
        """BEHAVIOR_ID: SEARCH_041
        SRCH_MATCH_004: No matching documents returns empty list."""
        mock_index.query.return_value = []
        mock_embedding_service.embed_query = MagicMock(return_value=[0.1, 0.2, 0.3])

        results = await search_service.search("nonexistent_term")

        assert results == []


class TestQueryValidation:
    """Query input validation."""

    @pytest.mark.asyncio
    async def test_query__empty_string__returns_empty_immediately(
        self, search_service, mock_embedding_service
    ):
        """BEHAVIOR_ID: SEARCH_042
        SRCH_MATCH_005: Empty query returns empty without embedding call."""
        results = await search_service.search("")

        assert results == []
        mock_embedding_service.embed_query.assert_not_called()

    @pytest.mark.asyncio
    async def test_query__whitespace_only__returns_empty(
        self, search_service, mock_embedding_service
    ):
        """BEHAVIOR_ID: SEARCH_043
        SRCH_MATCH_006: Whitespace-only query returns empty."""
        results = await search_service.search("   \t\n  ")

        assert results == []
        mock_embedding_service.embed_query.assert_not_called()
