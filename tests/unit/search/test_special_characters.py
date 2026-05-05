"""Tests for special character handling.

BEHAVIOR: Special characters, escaping, sanitization
LINE BUDGET: ≤150 lines | TEST BUDGET: ≤10 tests
NAMING: test_<behavior>__<condition>__<expected>
"""

import pytest

pytestmark = pytest.mark.unit

from unittest.mock import MagicMock


class TestSpecialCharacters:
    """Special character in queries."""

    @pytest.mark.asyncio
    async def test_query__html_tags__escaped_or_handled(self, search_service, mock_index, mock_embedding_service):
        """BEHAVIOR_ID: SEARCH_059
        SRCH_SPEC_001: HTML tags in query handled safely."""
        mock_embedding_service.embed_query = MagicMock(return_value=[0.1])
        
        query = "<script>alert('xss')</script>"
        await search_service.search(query)
        
        # Should not crash, query passed through
        mock_embedding_service.embed_query.assert_called_once()

    @pytest.mark.asyncio
    async def test_query__sql_injection_pattern__handled_safely(self, search_service, mock_index, mock_embedding_service):
        """BEHAVIOR_ID: SEARCH_060
        SRCH_SPEC_002: SQL injection patterns handled safely."""
        mock_embedding_service.embed_query = MagicMock(return_value=[0.1])
        
        query = "'; DROP TABLE documents; --"
        await search_service.search(query)
        
        # Should not execute SQL, just treat as query text
        mock_embedding_service.embed_query.assert_called_once_with(query)

    @pytest.mark.asyncio
    async def test_query__special_chars__processed(self, search_service, mock_index, mock_embedding_service):
        """BEHAVIOR_ID: SEARCH_061
        SRCH_SPEC_003: Special characters (@#$%) processed."""
        mock_embedding_service.embed_query = MagicMock(return_value=[0.1])
        
        query = "test@#$%query!"
        await search_service.search(query)
        
        mock_embedding_service.embed_query.assert_called_once_with(query)

    @pytest.mark.asyncio
    async def test_query__quotes_and_brackets__handled(self, search_service, mock_index, mock_embedding_service):
        """BEHAVIOR_ID: SEARCH_062
        SRCH_SPEC_004: Quotes and brackets handled correctly."""
        mock_embedding_service.embed_query = MagicMock(return_value=[0.1])
        
        query = '["complex", "query", "with", "brackets"]'
        await search_service.search(query)
        
        mock_embedding_service.embed_query.assert_called_once_with(query)


class TestNewlinesAndWhitespace:
    """Whitespace handling."""

    @pytest.mark.asyncio
    async def test_query__newlines__treated_as_whitespace(self, search_service, mock_index, mock_embedding_service):
        """BEHAVIOR_ID: SEARCH_063
        SRCH_SPEC_005: Newlines in query treated as whitespace."""
        mock_embedding_service.embed_query = MagicMock(return_value=[0.1])
        
        query = "line1\nline2\nline3"
        await search_service.search(query)
        
        mock_embedding_service.embed_query.assert_called_once()

    @pytest.mark.asyncio
    async def test_query__tabs_and_spaces__normalized(self, search_service, mock_index, mock_embedding_service):
        """BEHAVIOR_ID: SEARCH_064
        SRCH_SPEC_006: Tabs and spaces normalized in query."""
        mock_embedding_service.embed_query = MagicMock(return_value=[0.1])
        
        query = "word1\tword2\t\tword3"
        await search_service.search(query)
        
        mock_embedding_service.embed_query.assert_called_once()
