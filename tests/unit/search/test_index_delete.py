"""Tests for document index deletion behavior.

BEHAVIOR: Document deletion, cleanup, idempotency
LINE BUDGET: ≤150 lines | TEST BUDGET: ≤10 tests
NAMING: test_<behavior>__<condition>__<expected>
"""

import pytest

pytestmark = pytest.mark.unit

from unittest.mock import MagicMock


class TestIndexDeletion:
    """Document deletion operations."""

    @pytest.mark.asyncio
    async def test_index_delete__existing_doc__returns_true(self, search_service, mock_index):
        """BEHAVIOR_ID: SEARCH_020
        SRCH_IDX_DELETE_001: Delete existing document returns success."""
        mock_index.delete.return_value = True
        
        result = await search_service.delete_document("doc1")
        
        assert result is True
        mock_index.delete.assert_called_once_with("doc1")

    @pytest.mark.asyncio
    async def test_index_delete__nonexistent_doc__returns_false_gracefully(self, search_service, mock_index):
        """BEHAVIOR_ID: SEARCH_021
        SRCH_IDX_DELETE_002: Delete non-existent doc returns False gracefully."""
        mock_index.delete.return_value = False
        
        result = await search_service.delete_document("nonexistent")
        
        assert result is False

    @pytest.mark.asyncio
    async def test_index_delete__multiple_docs__all_deleted(self, search_service, mock_index):
        """BEHAVIOR_ID: SEARCH_022
        SRCH_IDX_DELETE_003: Delete multiple documents by ids."""
        mock_index.delete.return_value = True
        
        ids = ["doc1", "doc2", "doc3"]
        results = []
        for doc_id in ids:
            result = await search_service.delete_document(doc_id)
            results.append(result)
        
        assert all(results)
        assert mock_index.delete.call_count == 3

    @pytest.mark.asyncio
    async def test_index_delete__idempotent__second_delete_returns_false(self, search_service, mock_index):
        """BEHAVIOR_ID: SEARCH_023
        SRCH_IDX_DELETE_004: Second delete of same doc returns False."""
        # First delete succeeds
        mock_index.delete.side_effect = [True, False]
        
        result1 = await search_service.delete_document("doc1")
        result2 = await search_service.delete_document("doc1")
        
        assert result1 is True
        assert result2 is False
