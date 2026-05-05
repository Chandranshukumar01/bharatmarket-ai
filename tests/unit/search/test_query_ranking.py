"""Tests for query ranking correctness (isolated from matching).

BEHAVIOR: Ranking correctness - score ordering, tie-breaking, limits
LINE BUDGET: ≤150 lines | TEST BUDGET: ≤10 tests
NAMING: test_<behavior>__<condition>__<expected>
"""

import pytest

pytestmark = pytest.mark.unit

from unittest.mock import MagicMock


class TestRankingOrder:
    """Result ordering by relevance score."""

    @pytest.mark.asyncio
    async def test_ranking__multiple_results__ordered_by_score_desc(self, search_service, mock_index, mock_embedding_service):
        """BEHAVIOR_ID: SEARCH_054
        SRCH_RANK_001: Results ordered by score descending."""
        from apps.backend.domain.ai.vector_store.base import VectorDocument
        
        # Arrange: Unordered results
        unordered_results = [
            VectorDocument(id="low", text="low relevance", metadata={"score": 0.5}),
            VectorDocument(id="high", text="high relevance", metadata={"score": 0.95}),
            VectorDocument(id="mid", text="mid relevance", metadata={"score": 0.7}),
        ]
        mock_index.query.return_value = unordered_results
        mock_embedding_service.embed_query = MagicMock(return_value=[0.1, 0.2])
        
        # Act
        results = await search_service.search("query")
        
        # Assert: Ordered by score desc
        scores = [r.metadata.get("score", 0) for r in results]
        assert scores == sorted(scores, reverse=True)

    @pytest.mark.asyncio
    async def test_ranking__equal_scores__maintains_stable_order(self, search_service, mock_index, mock_embedding_service):
        """BEHAVIOR_ID: SEARCH_055
        SRCH_RANK_002: Equal scores maintain stable ordering."""
        from apps.backend.domain.ai.vector_store.base import VectorDocument
        
        equal_results = [
            VectorDocument(id="first", text="first doc", metadata={"score": 0.8}),
            VectorDocument(id="second", text="second doc", metadata={"score": 0.8}),
            VectorDocument(id="third", text="third doc", metadata={"score": 0.8}),
        ]
        mock_index.query.return_value = equal_results
        mock_embedding_service.embed_query = MagicMock(return_value=[0.1])
        
        results = await search_service.search("query")
        
        # All results returned, order preserved
        assert len(results) == 3
        ids = [r.id for r in results]
        assert ids == ["first", "second", "third"]


class TestRankingLimits:
    """Result limiting and top-k selection."""

    @pytest.mark.asyncio
    async def test_ranking__top_k_param__returns_only_k_results(self, search_service, mock_index, mock_embedding_service):
        """BEHAVIOR_ID: SEARCH_056
        SRCH_RANK_003: Top-k parameter limits result count."""
        from apps.backend.domain.ai.vector_store.base import VectorDocument
        
        many_results = [
            VectorDocument(id=f"doc{i}", text=f"doc {i}", metadata={"score": 1.0 - i*0.1})
            for i in range(10)
        ]
        mock_index.query.return_value = many_results
        mock_embedding_service.embed_query = MagicMock(return_value=[0.1])
        
        results = await search_service.search("query", top_k=3)

        assert len(results) == 3
        # Top 3 scores (highest first)
        scores = [r.metadata.get("score", 0) for r in results]
        assert scores == [1.0, 0.9, 0.8]  # Sorted desc, top 3 from [1.0, 0.9, 0.8, 0.7...]

    @pytest.mark.asyncio
    async def test_ranking__top_k_larger_than_results__returns_all(self, search_service, mock_index, mock_embedding_service):
        """BEHAVIOR_ID: SEARCH_057
        SRCH_RANK_004: Top-k > results count returns all available."""
        from apps.backend.domain.ai.vector_store.base import VectorDocument
        
        few_results = [
            VectorDocument(id="doc1", text="doc 1", metadata={"score": 0.9}),
            VectorDocument(id="doc2", text="doc 2", metadata={"score": 0.8}),
        ]
        mock_index.query.return_value = few_results
        mock_embedding_service.embed_query = MagicMock(return_value=[0.1])
        
        results = await search_service.search("query", top_k=100)
        
        assert len(results) == 2


class TestRankingThreshold:
    """Score threshold filtering."""

    @pytest.mark.asyncio
    async def test_ranking__score_threshold__filters_below_threshold(self, search_service, mock_index, mock_embedding_service):
        """BEHAVIOR_ID: SEARCH_058
        SRCH_RANK_005: Score threshold filters low-relevance results."""
        from apps.backend.domain.ai.vector_store.base import VectorDocument
        
        mixed_results = [
            VectorDocument(id="high", text="high", metadata={"score": 0.9}),
            VectorDocument(id="low", text="low", metadata={"score": 0.3}),
            VectorDocument(id="mid", text="mid", metadata={"score": 0.6}),
        ]
        mock_index.query.return_value = mixed_results
        mock_embedding_service.embed_query = MagicMock(return_value=[0.1])
        
        results = await search_service.search("query", score_threshold=0.5)
        
        # Only results with score >= 0.5
        for r in results:
            assert r.metadata.get("score", 0) >= 0.5
