"""Tests for document index insertion behavior.

BEHAVIOR: Document insertion, validation, batch processing
LINE BUDGET: ≤150 lines | TEST BUDGET: ≤10 tests
NAMING: test_<behavior>__<condition>__<expected>
"""

import pytest

pytestmark = pytest.mark.unit

from unittest.mock import MagicMock


class TestIndexInsertion:
    """Single document insertion."""

    @pytest.mark.asyncio
    async def test_index_insert__valid_doc__returns_one(self, search_service, mock_index, mock_embedding_service, sample_documents):
        """BEHAVIOR_ID: SEARCH_024
        SRCH_IDX_INSERT_001: Valid single document returns count=1."""
        mock_embedding_service.embed_documents = MagicMock(return_value=[[0.1, 0.2, 0.3]])
        mock_index.add_documents.return_value = 1
        
        count = await search_service.index_documents([sample_documents[0]])
        
        assert count == 1
        mock_index.add_documents.assert_called_once()

    @pytest.mark.asyncio
    async def test_index_insert__multiple_docs__returns_correct_count(self, search_service, mock_index, mock_embedding_service, sample_documents):
        """BEHAVIOR_ID: SEARCH_025
        SRCH_IDX_INSERT_002: Multiple documents returns correct count."""
        mock_embedding_service.embed_documents = MagicMock(return_value=[
            [0.1, 0.2],
            [0.2, 0.3],
            [0.3, 0.4]
        ])
        mock_index.add_documents.return_value = 3
        
        count = await search_service.index_documents(sample_documents)
        
        assert count == 3
        assert mock_embedding_service.embed_documents.call_count == 1


class TestIndexValidation:
    """Document validation during insertion."""

    @pytest.mark.asyncio
    async def test_index_insert__empty_text_doc__skipped(self, search_service, mock_index, mock_embedding_service):
        """BEHAVIOR_ID: SEARCH_026
        SRCH_IDX_INSERT_003: Document with empty text is skipped."""
        docs = [
            {"id": "empty", "text": ""},
            {"id": "valid", "text": "Valid content"},
        ]
        mock_embedding_service.embed_documents = MagicMock(return_value=[[0.1, 0.2]])
        mock_index.add_documents.return_value = 1
        
        count = await search_service.index_documents(docs)
        
        # Only valid doc indexed
        assert count == 1
        # Verify only 1 embedding generated
        call_args = mock_embedding_service.embed_documents.call_args[0][0]
        assert len(call_args) == 1

    @pytest.mark.asyncio
    async def test_index_insert__no_text_field__skipped(self, search_service, mock_index, mock_embedding_service):
        """BEHAVIOR_ID: SEARCH_027
        SRCH_IDX_INSERT_004: Document without 'text' field is skipped."""
        docs = [
            {"id": "no_text", "content": "Has content field"},
        ]
        mock_embedding_service.embed_documents = MagicMock(return_value=[])
        
        count = await search_service.index_documents(docs)
        
        assert count == 0
        mock_embedding_service.embed_documents.assert_not_called()

    @pytest.mark.asyncio
    async def test_index_insert__null_text__skipped(self, search_service, mock_index, mock_embedding_service):
        """BEHAVIOR_ID: SEARCH_028
        SRCH_IDX_INSERT_005: Document with null text is skipped."""
        docs = [
            {"id": "null_text", "text": None},
            {"id": "valid", "text": "Valid"},
        ]
        mock_embedding_service.embed_documents = MagicMock(return_value=[[0.1]])
        mock_index.add_documents.return_value = 1
        
        count = await search_service.index_documents(docs)
        
        assert count == 1

    @pytest.mark.asyncio
    async def test_index_insert__no_id__generates_id(self, search_service, mock_index, mock_embedding_service):
        """BEHAVIOR_ID: SEARCH_029
        SRCH_IDX_INSERT_006: Document without id gets generated id."""
        docs = [{"text": "Document without id"}]
        mock_embedding_service.embed_documents = MagicMock(return_value=[[0.1]])
        mock_index.add_documents.return_value = 1
        
        count = await search_service.index_documents(docs)
        
        assert count == 1
        # Verify add_documents was called with id present
        call_args = mock_index.add_documents.call_args[0][0]
        assert hasattr(call_args[0], "id") and call_args[0].id is not None
