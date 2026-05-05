"""Tests for unicode text handling.

BEHAVIOR: Unicode input/output processing
LINE BUDGET: ≤150 lines | TEST BUDGET: ≤10 tests
NAMING: test_<behavior>__<condition>__<expected>
"""

import pytest

pytestmark = pytest.mark.unit

from unittest.mock import MagicMock


class TestUnicodeQueries:
    """Unicode query handling."""

    @pytest.mark.asyncio
    async def test_query__hindi_text__processed_correctly(self, search_service, mock_index, mock_embedding_service):
        """BEHAVIOR_ID: SEARCH_065
        SRCH_UNICODE_001: Hindi query text processed correctly."""
        mock_embedding_service.embed_query = MagicMock(return_value=[0.1, 0.2])
        
        hindi_query = "दीवाली त्योहार"
        await search_service.search(hindi_query)
        
        mock_embedding_service.embed_query.assert_called_once_with(hindi_query)

    @pytest.mark.asyncio
    async def test_query__chinese_text__processed_correctly(self, search_service, mock_index, mock_embedding_service):
        """BEHAVIOR_ID: SEARCH_066
        SRCH_UNICODE_002: Chinese query text processed correctly."""
        mock_embedding_service.embed_query = MagicMock(return_value=[0.1, 0.2])
        
        chinese_query = "排灯节庆祝活动"
        await search_service.search(chinese_query)
        
        mock_embedding_service.embed_query.assert_called_once_with(chinese_query)

    @pytest.mark.asyncio
    async def test_query__emoji__handled_gracefully(self, search_service, mock_index, mock_embedding_service):
        """BEHAVIOR_ID: SEARCH_067
        SRCH_UNICODE_003: Emoji in query handled gracefully."""
        mock_embedding_service.embed_query = MagicMock(return_value=[0.1, 0.2])
        
        emoji_query = "🎉🪔 diwali festival"
        await search_service.search(emoji_query)
        
        mock_embedding_service.embed_query.assert_called_once_with(emoji_query)


class TestUnicodeDocuments:
    """Unicode document indexing."""

    @pytest.mark.asyncio
    async def test_index__hindi_content__indexed_correctly(self, search_service, mock_index, mock_embedding_service):
        """BEHAVIOR_ID: SEARCH_068
        SRCH_UNICODE_004: Hindi document content indexed correctly."""
        mock_embedding_service.embed_documents = MagicMock(return_value=[[0.1, 0.2]])
        mock_index.add_documents.return_value = 1
        
        docs = [{"id": "hindi1", "text": "दीवाली त्योहार मुंबई में"}]
        count = await search_service.index_documents(docs)
        
        assert count == 1
        # Verify embedding was generated
        mock_embedding_service.embed_documents.assert_called_once()

    @pytest.mark.asyncio
    async def test_index__mixed_unicode__handled_correctly(self, search_service, mock_index, mock_embedding_service):
        """BEHAVIOR_ID: SEARCH_069
        SRCH_UNICODE_005: Mixed unicode content handled correctly."""
        mock_embedding_service.embed_documents = MagicMock(return_value=[[0.1], [0.2]])
        mock_index.add_documents.return_value = 2
        
        docs = [
            {"id": "mix1", "text": "Hello दीवाली 🪔"},
            {"id": "mix2", "text": "Mumbai मुंबई"},
        ]
        count = await search_service.index_documents(docs)
        
        assert count == 2
