"""Tests for invalid/malformed query handling.

BEHAVIOR: Invalid input validation and error handling
LINE BUDGET: ≤150 lines | TEST BUDGET: ≤10 tests
NAMING: test_<behavior>__<condition>__<expected>
"""

import pytest

pytestmark = pytest.mark.unit

from unittest.mock import MagicMock


class TestInvalidQueryInputs:
    """Malformed query handling."""

    @pytest.mark.asyncio
    async def test_invalid__too_long_query__truncated_or_handled(self, search_service, mock_index, mock_embedding_service):
        """BEHAVIOR_ID: SEARCH_033
        SRCH_INV_001: Very long query handled gracefully."""
        mock_embedding_service.embed_query = MagicMock(return_value=[0.1])
        
        long_query = "word " * 10000  # 50k+ characters
        await search_service.search(long_query)
        
        # Should handle without crash
        mock_embedding_service.embed_query.assert_called_once()

    @pytest.mark.asyncio
    async def test_invalid__binary_data__rejected_or_handled(self, search_service, mock_index, mock_embedding_service):
        """BEHAVIOR_ID: SEARCH_034
        SRCH_INV_002: Binary/non-text data handled gracefully."""
        mock_embedding_service.embed_query = MagicMock(return_value=[0.1])
        
        # Simulate binary-like input
        binary_query = "\x00\x01\x02\x03"
        await search_service.search(binary_query)
        
        # Should handle without crash
        mock_embedding_service.embed_query.assert_called_once()

    @pytest.mark.asyncio
    async def test_invalid__null_bytes__stripped_or_handled(self, search_service, mock_index, mock_embedding_service):
        """BEHAVIOR_ID: SEARCH_035
        SRCH_INV_003: Null bytes handled safely."""
        mock_embedding_service.embed_query = MagicMock(return_value=[0.1])
        
        query_with_null = "query\x00with\x00nulls"
        await search_service.search(query_with_null)
        
        mock_embedding_service.embed_query.assert_called_once()


class TestInvalidFilterInputs:
    """Malformed filter handling."""

    @pytest.mark.asyncio
    async def test_invalid__nested_filter__flattened_or_rejected(self, search_service, mock_index, mock_embedding_service):
        """BEHAVIOR_ID: SEARCH_036
        SRCH_INV_004: Deeply nested filter handled gracefully."""
        mock_embedding_service.embed_query = MagicMock(return_value=[0.1])
        mock_index.query.return_value = []
        
        # Invalid nested filter structure
        nested_filter = {"level1": {"level2": {"level3": "value"}}}
        results = await search_service.search("query", filters=nested_filter)
        
        # Should not crash
        assert results is not None

    @pytest.mark.asyncio
    async def test_invalid__non_dict_filter__rejected(self, search_service, mock_index, mock_embedding_service):
        """BEHAVIOR_ID: SEARCH_037
        SRCH_INV_005: Non-dict filter rejected or defaulted."""
        mock_embedding_service.embed_query = MagicMock(return_value=[0.1])
        mock_index.query.return_value = []
        
        # Invalid filter type
        results = await search_service.search("query", filters="not_a_dict")
        
        # Should not crash, may ignore filter
        assert results is not None
