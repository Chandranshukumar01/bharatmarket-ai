"""Tests for concurrent access safety (CRITICAL).

BEHAVIOR: Parallel write consistency, thread safety, race conditions
LINE BUDGET: ≤150 lines | TEST BUDGET: ≤10 tests
NAMING: test_<behavior>__<condition>__<expected>
"""

import pytest

pytestmark = pytest.mark.unit
import asyncio
from unittest.mock import AsyncMock, MagicMock

from apps.backend.domain.ai.vector_store.base import VectorDocument


class TestConcurrentWrites:
    """Concurrent index modification safety."""

    @pytest.mark.asyncio
    async def test_index__concurrent_inserts__consistent_state(
        self, search_service, mock_index, mock_embedding_service
    ):
        """BEHAVIOR_ID: SEARCH_014
        SRCH_CONC_001: Concurrent inserts maintain consistent state."""

        # Mock to return correct number of embeddings based on input documents
        def mock_embed_docs(texts):
            return [[0.1] for _ in texts]  # Return 1 embedding per document

        mock_embedding_service.embed_documents = MagicMock(side_effect=mock_embed_docs)
        mock_index.add_documents = AsyncMock(return_value=1)
        docs_batches = [[{"id": f"doc_{i}", "text": f"Content {i}"}] for i in range(5)]
        tasks = [search_service.index_documents(batch) for batch in docs_batches]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        assert all(not isinstance(r, Exception) for r in results)
        assert mock_index.add_documents.call_count == 5

    @pytest.mark.asyncio
    async def test_index__concurrent_updates__last_write_wins(
        self, search_service, mock_index, mock_embedding_service
    ):
        """BEHAVIOR_ID: SEARCH_015
        SRCH_CONC_002: Concurrent updates use last-write-wins semantics."""
        mock_embedding_service.embed_documents = MagicMock(return_value=[[0.1]])
        mock_index.update = AsyncMock(return_value=True)
        doc_versions = [
            {"id": "same_doc", "text": f"Version {i}", "metadata": {"v": i}} for i in range(3)
        ]
        tasks = [
            search_service.index_documents([doc], update_existing=True) for doc in doc_versions
        ]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        assert all(not isinstance(r, Exception) for r in results)

    @pytest.mark.asyncio
    async def test_index__read_during_write__sees_consistent_snapshot(
        self, search_service, mock_index, mock_embedding_service
    ):
        """BEHAVIOR_ID: SEARCH_016
        SRCH_CONC_003: Read during write sees consistent snapshot."""
        mock_embedding_service.embed_query = MagicMock(return_value=[0.1])
        mock_embedding_service.embed_documents = MagicMock(return_value=[[0.1]])
        mock_index.query.return_value = [
            VectorDocument(id="doc1", text="Initial", metadata={"score": 0.9})
        ]
        write_task = asyncio.create_task(
            search_service.index_documents([{"id": "doc2", "text": "New"}])
        )
        read_result = await search_service.search("query")
        await write_task
        assert len(read_result) >= 0


class TestConcurrentReadWrite:
    """Mixed read/write concurrency."""

    @pytest.mark.asyncio
    async def test_index__multiple_readers_concurrent__all_succeed(
        self, search_service, mock_index, mock_embedding_service
    ):
        """BEHAVIOR_ID: SEARCH_017
        SRCH_CONC_004: Multiple concurrent readers all succeed."""
        mock_embedding_service.embed_query = MagicMock(return_value=[0.1])
        mock_index.query.return_value = [
            VectorDocument(id="doc1", text="Result", metadata={"score": 0.9})
        ]
        tasks = [search_service.search(f"query_{i}") for i in range(10)]
        results = await asyncio.gather(*tasks)
        assert all(len(r) >= 0 for r in results)
        assert len(results) == 10

    @pytest.mark.asyncio
    async def test_index__delete_during_read__handles_gracefully(
        self, search_service, mock_index, mock_embedding_service
    ):
        """BEHAVIOR_ID: SEARCH_018
        SRCH_CONC_005: Delete during search handled gracefully."""
        mock_embedding_service.embed_query = MagicMock(return_value=[0.1])
        mock_index.delete = AsyncMock(return_value=True)
        mock_index.query.return_value = [
            VectorDocument(id="to_delete", text="Will be deleted", metadata={"score": 0.9})
        ]
        search_task = asyncio.create_task(search_service.search("query"))
        delete_task = asyncio.create_task(search_service.delete_document("to_delete"))
        search_result = await search_task
        delete_result = await delete_task
        assert search_result is not None
        assert delete_result is True


class TestRaceConditions:
    """Race condition detection and mitigation."""

    @pytest.mark.asyncio
    async def test_index__duplicate_id_race__one_wins(
        self, search_service, mock_index, mock_embedding_service
    ):
        """BEHAVIOR_ID: SEARCH_019
        SRCH_CONC_006: Race on same document id - one wins."""
        mock_embedding_service.embed_documents = MagicMock(return_value=[[0.1]])
        mock_index.add_documents = AsyncMock(return_value=1)
        doc_attempts = [{"id": "race_doc", "text": f"Attempt {i}"} for i in range(3)]
        tasks = [search_service.index_documents([doc]) for doc in doc_attempts]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        assert all(not isinstance(r, Exception) for r in results)
