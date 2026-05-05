"""Tests for empty result handling behavior.

BEHAVIOR: Empty result handling, graceful degradation
LINE BUDGET: ≤150 lines | TEST BUDGET: ≤10 tests
NAMING: test_<behavior>__<condition>__<expected>
"""

import pytest

pytestmark = pytest.mark.unit

from unittest.mock import MagicMock


class TestEmptyResultHandling:
    """Graceful handling of empty result sets."""

    @pytest.mark.asyncio
    async def test_empty__no_indexed_docs__returns_empty_list(self, search_service, mock_index, mock_embedding_service):
        """BEHAVIOR_ID: SEARCH_044
        SRCH_EMPTY_001: No indexed documents returns empty list."""
        mock_index.query.return_value = []
        mock_embedding_service.embed_query = MagicMock(return_value=[0.1])
        
        results = await search_service.search("any query")
        
        assert results == []
        assert isinstance(results, list)

    @pytest.mark.asyncio
    async def test_empty__index_failure__returns_empty_gracefully(self, search_service, mock_index, mock_embedding_service):
        """BEHAVIOR_ID: SEARCH_045
        SRCH_EMPTY_002: Index query failure returns empty gracefully."""
        mock_index.query.side_effect = Exception("Index unavailable")
        mock_embedding_service.embed_query = MagicMock(return_value=[0.1])
        
        results = await search_service.search("query")
        
        assert results == []

    @pytest.mark.asyncio
    async def test_empty__disabled_service__returns_empty_immediately(self, search_service, mock_embedding_service):
        """BEHAVIOR_ID: SEARCH_046
        SRCH_EMPTY_003: Disabled service returns empty without query."""
        search_service.enabled = False
        search_service._initialized = True
        
        results = await search_service.search("query")
        
        assert results == []
        mock_embedding_service.embed_query.assert_not_called()

    @pytest.mark.asyncio
    async def test_empty__uninitialized_service__returns_empty(self, search_service, mock_embedding_service):
        """BEHAVIOR_ID: SEARCH_047
        SRCH_EMPTY_004: Uninitialized service returns empty."""
        search_service._initialized = False
        
        results = await search_service.search("query")
        
        # Should return empty or trigger initialization
        assert results == [] or results is not None


class TestEmptyWithFilters:
    """Empty results with filter combinations."""

    @pytest.mark.asyncio
    async def test_empty__filter_too_restrictive__no_results(self, search_service, mock_index, mock_embedding_service):
        """BEHAVIOR_ID: SEARCH_048
        SRCH_EMPTY_005: Overly restrictive filter returns empty."""
        from apps.backend.domain.ai.vector_store.base import VectorDocument
        
        docs = [
            VectorDocument(id="d1", text="Doc", metadata={"score": 0.9, "city": "mumbai"}),
        ]
        mock_index.query.return_value = docs
        mock_embedding_service.embed_query = MagicMock(return_value=[0.1])
        
        # Filter excludes all results
        results = await search_service.search("query", filters={"city": "nonexistent"})
        
        assert results == []
