"""Tests for Search API routes (backend/api/routes/search.py).

Tests for search endpoints and vector store integration.
"""
import pytest
from unittest.mock import Mock, patch, AsyncMock
from fastapi import HTTPException

from backend.api.routes.search import (
    SearchRequest,
    SearchResult,
    SearchResponse,
    search,
    semantic_search,
    search_health,
)


class TestSearchRequest:
    """Test SearchRequest model."""
    
    def test_search_request_creation(self):
        """Test creating search request."""
        req = SearchRequest(
            query="Diwali campaigns in Mumbai",
            filters={"city": "mumbai"},
            limit=10,
            hybrid=True
        )
        assert req.query == "Diwali campaigns in Mumbai"
        assert req.filters["city"] == "mumbai"
        assert req.limit == 10
        assert req.hybrid is True
    
    def test_search_request_defaults(self):
        """Test search request defaults."""
        req = SearchRequest(query="test query")
        assert req.filters is None
        assert req.limit == 10  # Default
        assert req.hybrid is False  # Default


class TestSearchResult:
    """Test SearchResult model."""
    
    def test_search_result_creation(self):
        """Test creating search result."""
        result = SearchResult(
            id="doc1",
            text="Diwali festival campaign",
            score=0.95,
            metadata={"city": "Mumbai", "festival": "Diwali"},
            type="festival"
        )
        assert result.id == "doc1"
        assert result.score == 0.95
        assert result.metadata["city"] == "Mumbai"
        assert result.type == "festival"


class TestSearchEndpoint:
    """Test search endpoint."""
    
    @pytest.mark.asyncio
    @patch('backend.api.routes.search.get_search_service')
    async def test_search_success(self, mock_get_service):
        """Test successful search."""
        # Mock document result with required attributes
        mock_doc = Mock()
        mock_doc.id = "doc1"
        mock_doc.text = "Result 1"
        mock_doc.distance = 0.1
        mock_doc.metadata = {"type": "festival"}
        
        mock_service = AsyncMock()
        mock_service.search.return_value = [mock_doc]
        mock_get_service.return_value = mock_service
        
        req = SearchRequest(query="Diwali campaign", filters={"city": "mumbai"})
        result = await search(req)
        
        assert len(result.results) == 1
        assert result.results[0].id == "doc1"
        assert result.total == 1
        mock_service.search.assert_called_once()
    
    @pytest.mark.asyncio
    @patch('backend.api.routes.search.get_search_service')
    async def test_search_no_results(self, mock_get_service):
        """Test search with no results."""
        mock_service = AsyncMock()
        mock_service.search.return_value = []
        mock_get_service.return_value = mock_service
        
        req = SearchRequest(query="xyz unknown", limit=5)
        result = await search(req)
        
        assert len(result.results) == 0
        assert result.total == 0


class TestSemanticSearch:
    """Test semantic_search endpoint."""
    
    @pytest.mark.asyncio
    @patch('backend.api.routes.search.get_search_service')
    async def test_semantic_search_success(self, mock_get_service):
        """Test successful semantic search."""
        # Mock document result with required attributes
        mock_doc = Mock()
        mock_doc.id = "vec1"
        mock_doc.text = "Festival result"
        mock_doc.distance = 0.05
        mock_doc.metadata = {"festival": "Diwali"}
        
        mock_service = AsyncMock()
        mock_service.search.return_value = [mock_doc]
        mock_get_service.return_value = mock_service
        
        req = SearchRequest(query="festival campaigns", limit=5)
        result = await semantic_search(req)
        
        assert len(result.results) == 1
        assert result.results[0].score == 0.95  # 1.0 - 0.05 distance
        assert result.total == 1
    
    @pytest.mark.asyncio
    @patch('backend.api.routes.search.get_search_service')
    async def test_semantic_search_empty(self, mock_get_service):
        """Test semantic search with empty results."""
        mock_service = AsyncMock()
        mock_service.semantic_search.return_value = []
        mock_get_service.return_value = mock_service
        
        req = SearchRequest(query="unknown query")
        result = await semantic_search(req)
        
        assert len(result.results) == 0
