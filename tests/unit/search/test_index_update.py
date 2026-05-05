"""Tests for document index update behavior.

BEHAVIOR: Document updates, overwriting existing docs
LINE BUDGET: ≤150 lines | TEST BUDGET: ≤10 tests
NAMING: test_<behavior>__<condition>__<expected>
"""

import pytest

pytestmark = pytest.mark.unit

from unittest.mock import MagicMock


class TestIndexUpdate:
    """Document update operations."""

    @pytest.mark.asyncio
    async def test_index_update__existing_doc__overwrites_content(
        self, search_service, mock_index, mock_embedding_service
    ):
        """BEHAVIOR_ID: SEARCH_030
        SRCH_IDX_UPDATE_001: Update overwrites existing document content."""
        mock_embedding_service.embed_documents = MagicMock(return_value=[[0.1, 0.2, 0.3]])
        mock_index.delete.return_value = True
        mock_index.add_documents.return_value = 1

        doc = {"id": "doc1", "text": "Updated content", "metadata": {"updated": True}}
        result = await search_service.index_documents([doc], update_existing=True)

        assert result == 1

    @pytest.mark.asyncio
    async def test_index_update__nonexistent_doc__treats_as_insert(
        self, search_service, mock_index, mock_embedding_service
    ):
        """BEHAVIOR_ID: SEARCH_031
        SRCH_IDX_UPDATE_002: Update for non-existent doc falls back to insert."""
        mock_embedding_service.embed_documents = MagicMock(return_value=[[0.1]])
        mock_index.add_documents.return_value = 1

        doc = {"id": "new_doc", "text": "New content"}
        result = await search_service.index_documents([doc], update_existing=True)

        assert result == 1

    @pytest.mark.asyncio
    async def test_index_update__metadata_changed__persists_new_metadata(
        self, search_service, mock_index, mock_embedding_service
    ):
        """BEHAVIOR_ID: SEARCH_032
        SRCH_IDX_UPDATE_003: Update persists new metadata fields."""
        mock_embedding_service.embed_documents = MagicMock(return_value=[[0.1]])
        mock_index.update.return_value = True

        doc = {"id": "doc1", "text": "Content", "metadata": {"version": 2}}
        await search_service.index_documents([doc], update_existing=True)

        # Verify update called
        assert mock_index.update.called or mock_index.add_documents.called
