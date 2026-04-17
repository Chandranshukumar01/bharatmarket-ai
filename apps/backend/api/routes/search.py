"""Search API Routes.

Provides semantic and hybrid search endpoints for cultural/festival data.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from backend.domain.ai.search import get_search_service
from backend.core.config.settings import get_settings

router = APIRouter(prefix="/search", tags=["search"])


class SearchRequest(BaseModel):
    """Search request model."""

    query: str = Field(
        ..., min_length=1, max_length=500, description="Search query text"
    )
    filters: Optional[Dict[str, Any]] = Field(
        default=None, description="Optional filters: city, festival, type, language"
    )
    hybrid: bool = Field(
        default=False, description="Enable hybrid search (vector + keyword)"
    )
    limit: int = Field(default=10, ge=1, le=50, description="Maximum number of results")


class SearchResult(BaseModel):
    """Individual search result."""

    id: str
    text: str
    metadata: Dict[str, Any]
    score: float = Field(..., description="Similarity score (0-1)")
    type: str = Field(..., description="Document type: festival, city, campaign")


class SearchResponse(BaseModel):
    """Search response model."""

    results: List[SearchResult]
    total: int
    query: str
    hybrid: bool


@router.post("", response_model=SearchResponse)
async def search(request: SearchRequest) -> SearchResponse:
    """Perform semantic search across festivals, cities, and campaigns.

    Args:
        request: Search query with optional filters

    Returns:
        List of matching results sorted by relevance

    Raises:
        HTTPException: 404 if vector search is disabled
        HTTPException: 400 if search fails
    """
    settings = get_settings()

    if not settings.enable_vector_search:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Vector search is disabled"
        )

    search_service = get_search_service()

    if not search_service.enabled:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Search service unavailable - check embedding configuration",
        )

    try:
        if request.hybrid:
            # Hybrid search (vector + keyword)
            documents = await search_service.hybrid_search(
                query=request.query,
                filters=request.filters,
                limit=request.limit,
                vector_weight=settings.vector_search_hybrid_weight,
            )
        else:
            # Pure semantic search
            documents = await search_service.search(
                query=request.query,
                filters=request.filters,
                limit=request.limit,
            )

        # Convert to response format
        results = []
        for doc in documents:
            # Calculate score from distance or hybrid score
            if "hybrid_score" in doc.metadata:
                score = doc.metadata["hybrid_score"]
            else:
                score = 1.0 - (doc.distance or 0)

            results.append(
                SearchResult(
                    id=doc.id,
                    text=doc.text[:500] + "..." if len(doc.text) > 500 else doc.text,
                    metadata=doc.metadata,
                    score=round(score, 3),
                    type=doc.metadata.get("type", "unknown"),
                )
            )

        return SearchResponse(
            results=results,
            total=len(results),
            query=request.query,
            hybrid=request.hybrid,
        )

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=f"Search failed: {str(e)}"
        )


@router.get("/health")
async def search_health() -> Dict[str, Any]:
    """Check search service health status."""
    settings = get_settings()
    search_service = get_search_service()

    return {
        "enabled": settings.enable_vector_search,
        "available": search_service.enabled if search_service._initialized else False,
        "embedding_service_available": search_service.embedding_service.is_available,
    }


@router.post("/semantic", response_model=SearchResponse)
async def semantic_search(request: SearchRequest) -> SearchResponse:
    """Perform semantic search (alias for /search with hybrid=False).
    
    This endpoint exists for backward compatibility with tests.
    """
    # Force hybrid=False for semantic-only search
    request.hybrid = False
    return await search(request)
