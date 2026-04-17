"""Semantic Search Service for Cultural/Festival Data.

Provides indexing and search capabilities for:
- Festival descriptions and cultural significance
- City cultural contexts and regional variations
- Campaign templates and generated content

Uses ChromaDB for vector storage and Gemini for embeddings.

Phase 5: Refactored for dependency injection.
Uses: @deep-thinker, @senior-backend-dev
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from backend.core.config.loader import load_cities, load_festivals
from backend.domain.ai.vector_store.chroma_store import ChromaVectorStore
from backend.domain.ai.vector_store.embeddings import get_embedding_service
from backend.domain.ai.vector_store.base import VectorDocument
from backend.core.config.settings import get_settings, CITY_CONFIG

logger = logging.getLogger(__name__)


class SemanticSearchService:
    """Semantic search service with indexing and hybrid search capabilities.
    
    Phase 5: Refactored for dependency injection.
    Dependencies are now injected via constructor for testability.
    """

    def __init__(
        self,
        vector_store: Optional[ChromaVectorStore] = None,
        embedding_service=None
    ):
        """Initialize search service with optional dependencies.
        
        Args:
            vector_store: ChromaDB vector store instance. If None, creates new.
            embedding_service: Embedding service instance. If None, uses default.
        """
        self.settings = get_settings()
        self._vector_store = vector_store
        self._embedding_service = embedding_service
        self._store = None
        self.collection = None  # Mock-compatibility
        self.embedding_model = self._embedding_service  # Mock-compatibility
        self.enabled = False  # Set during _initialize based on actual availability
        self._initialized = False
    
    @property
    def store(self):
        """Lazy-loaded store property."""
        if self._store is None and self._vector_store is not None:
            self._store = self._vector_store
        return self._store
    
    @store.setter
    def store(self, value):
        """Allow setting the store (for testing/DI)."""
        self._store = value
    
    @property
    def embedding_service(self):
        """Lazy-loaded embedding service property."""
        if self._embedding_service is None:
            self._embedding_service = get_embedding_service()
        return self._embedding_service

    async def _initialize(self):
        """Perform actual initialization of vector store and embeddings."""
        try:
            # Use injected vector store or create new
            if self._vector_store is None:
                self._vector_store = ChromaVectorStore()
            self._store = self._vector_store
            self.collection = self._store
        except RuntimeError as e:
            logger.warning(f"ChromaDB unavailable, vector search disabled: {e}")
            self._store = None
            self._vector_store = None
            self.collection = None

        self.enabled = (
            self.settings.enable_vector_search
            and self.embedding_service.is_available
            and self._store is not None
        )
        
        self._initialized = True
        logger.info(f"SemanticSearchService initialized: enabled={self.enabled}")

    async def _ensure_initialized(self):
        """Ensure service is initialized before use."""
        if not self._initialized:
            await self._initialize()

    async def index_documents(self, documents: List[Dict[str, Any]]) -> int:
        """Generic indexing method for documents (used by tests)."""
        await self._ensure_initialized()
        if not self.enabled:
            return 0
        
        vector_docs = []
        for i, d in enumerate(documents):
            text = d.get("text", "")
            if not text:
                continue
            
            # Simple conversion for test/generic usage
            metadata = d.copy()
            metadata.pop("text", None)
            
            vector_docs.append(VectorDocument(
                id=d.get("id", f"doc_{i}"),
                text=text,
                metadata=metadata
            ))
        
        return await self._add_documents_async(vector_docs)

    async def index_festivals(self) -> int:
        """Index all festivals from YAML configuration.

        Returns:
            Number of documents indexed
        """
        await self._ensure_initialized()
        if not self.enabled:
            logger.warning("Vector search disabled, skipping festival indexing")
            return 0

        festivals = load_festivals()
        if not festivals:
            logger.warning("No festivals found to index")
            return 0

        documents = []
        for festival_key, festival_data in festivals.items():
            if not isinstance(festival_data, dict):
                continue

            # Build rich text from festival data
            text_parts = [
                f"Festival: {festival_data.get('name', festival_key)}",
                f"Description: {festival_data.get('description', '')}",
                f"Cultural Significance: {festival_data.get('cultural_significance', '')}",
            ]

            # Add regional variations
            regional = festival_data.get("regional_variations", {})
            for city, city_data in regional.items():
                if isinstance(city_data, dict):
                    text_parts.append(
                        f"In {city}: {city_data.get('local_traditions', '')} "
                        f"Uplift: {city_data.get('avg_sales_uplift_percent', 0)}%"
                    )

            # Add business insights
            business = festival_data.get("business_insights", {})
            for biz_type, biz_data in business.items():
                if isinstance(biz_data, dict):
                    text_parts.append(
                        f"For {biz_type}: {biz_data.get('key_products', [])} "
                        f"Messaging: {biz_data.get('messaging_angle', '')}"
                    )

            text = "\n".join(text_parts)

            doc = VectorDocument(
                id=f"festival_{festival_key}",
                text=text,
                metadata={
                    "type": "festival",
                    "festival": festival_key,
                    "name": festival_data.get("name", festival_key),
                    "tags": festival_data.get("tags", []),
                },
            )
            documents.append(doc)

        if documents:
            count = await self._add_documents_async(documents)
            logger.info(f"Indexed {count} festivals")
            return count

        return 0

    async def index_cities(self) -> int:
        """Index all cities with cultural contexts.

        Returns:
            Number of documents indexed
        """
        await self._ensure_initialized()
        if not self.enabled:
            logger.warning("Vector search disabled, skipping city indexing")
            return 0

        documents = []
        for city_key, city_data in CITY_CONFIG.items():
            # Build rich text from city data
            text_parts = [
                f"City: {city_key.title()}",
                f"State: {city_data.get('state', '')}",
                f"Region: {city_data.get('region', '')}",
                f"Tier: {city_data.get('tier', '')}",
                f"Primary Language: {city_data.get('primary_language', '')}",
                f"Key Festivals: {', '.join(city_data.get('key_festivals', []))}",
                f"Key Sectors: {', '.join(city_data.get('key_sectors', []))}",
            ]

            # Add cultural notes
            cultural = city_data.get("cultural_notes", {})
            if cultural:
                text_parts.append(
                    f"Color Preferences: {', '.join(cultural.get('color_preferences', []))}"
                )
                text_parts.append(
                    f"Pricing Psychology: {cultural.get('pricing_psychology', '')}"
                )
                text_parts.append(
                    f"Communication Style: {cultural.get('communication_style', '')}"
                )

            text = "\n".join(text_parts)

            doc = VectorDocument(
                id=f"city_{city_key}",
                text=text,
                metadata={
                    "type": "city",
                    "city": city_key,
                    "state": city_data.get("state", ""),
                    "region": city_data.get("region", ""),
                    "tier": city_data.get("tier", 2),
                    "primary_language": city_data.get("primary_language", ""),
                },
            )
            documents.append(doc)

        if documents:
            count = await self._add_documents_async(documents)
            logger.info(f"Indexed {count} cities")
            return count

        return 0

    async def index_campaign(self, campaign_data: Dict[str, Any]) -> bool:
        """Index a single campaign for search.

        Args:
            campaign_data: Campaign dictionary with content, metadata

        Returns:
            True if indexed successfully
        """
        await self._ensure_initialized()
        if not self.enabled:
            return False

        try:
            campaign_id = campaign_data.get("id", "")
            city = campaign_data.get("city", "")
            festival = campaign_data.get("festival", "")
            business_type = campaign_data.get("business_type", "")
            language = campaign_data.get("language", "en")

            # Build search text from campaign content
            text_parts = [
                f"Campaign for {festival} in {city}",
                f"Business Type: {business_type}",
            ]

            # Add content sections
            content = campaign_data.get("content", {})
            if isinstance(content, dict):
                if "headlines" in content:
                    text_parts.append(f"Headlines: {content['headlines']}")
                if "ad_copy" in content:
                    text_parts.append(f"Ad Copy: {content['ad_copy']}")
                if "call_to_action" in content:
                    text_parts.append(f"CTA: {content['call_to_action']}")
                if "cultural_elements" in content:
                    text_parts.append(f"Cultural: {content['cultural_elements']}")

            # Add strategy if available
            strategy = campaign_data.get("strategy", {})
            if isinstance(strategy, dict):
                if "target_audience" in strategy:
                    text_parts.append(f"Target: {strategy['target_audience']}")
                if "key_messaging" in strategy:
                    text_parts.append(f"Messaging: {strategy['key_messaging']}")

            text = "\n".join(text_parts)

            doc = VectorDocument(
                id=f"campaign_{campaign_id}",
                text=text,
                metadata={
                    "type": "campaign",
                    "campaign_id": campaign_id,
                    "city": city,
                    "festival": festival,
                    "business_type": business_type,
                    "language": language,
                    "created_at": campaign_data.get("created_at", ""),
                },
            )

            count = await self._add_documents_async([doc])
            if count > 0:
                logger.info(f"Indexed campaign {campaign_id}")
                return True

        except Exception as e:
            logger.error(f"Failed to index campaign: {e}")

        return False

    async def search(
        self,
        query: str,
        filters: Optional[Dict[str, Any]] = None,
        limit: int = 10,
        **kwargs,
    ) -> List[VectorDocument]:
        """Perform semantic search with optional filters.

        Args:
            query: Search query text
            filters: Optional metadata filters (city, festival, type, etc.)
            limit: Maximum number of results
            **kwargs: Additional arguments (n_results, city) for compatibility

        Returns:
            List of matching documents sorted by relevance
        """
        await self._ensure_initialized()
        
        # Handle compatibility with tests
        if "n_results" in kwargs:
            limit = kwargs["n_results"]
        
        if "city" in kwargs and kwargs["city"]:
            filters = filters or {}
            filters["city"] = kwargs["city"]
            
        if not self.enabled:
            logger.warning("Vector search disabled")
            return []

        if not query.strip():
            return []

        try:
            # Generate query embedding
            query_embedding = await self.embedding_service.embed_query(query)
            if not query_embedding:
                logger.warning("Failed to generate query embedding")
                return []

            # Search vector store
            results = self.store.query(
                query_embedding=query_embedding,
                n_results=limit,
                filters=filters,
            )

            return results

        except Exception as e:
            logger.error(f"Search failed: {e}")
            return []

    async def hybrid_search(
        self,
        query: str,
        filters: Optional[Dict[str, Any]] = None,
        limit: int = 10,
        vector_weight: float = 0.7,
        **kwargs,
    ) -> List[VectorDocument]:
        """Perform hybrid search combining vector similarity and keyword matching.

        Args:
            query: Search query text
            filters: Optional metadata filters
            limit: Maximum number of results
            vector_weight: Weight for vector vs keyword score (0-1)
            **kwargs: Additional arguments (n_results, city) for compatibility

        Returns:
            List of matching documents with hybrid scores
        """
        await self._ensure_initialized()

        # Handle compatibility
        if "n_results" in kwargs:
            limit = kwargs["n_results"]
        
        if "city" in kwargs and kwargs["city"]:
            filters = filters or {}
            filters["city"] = kwargs["city"]

        if not self.enabled:
            return []

        # Get vector search results
        vector_results = await self.search(query, filters, limit * 2)

        if not vector_results:
            return []

        # Calculate keyword scores
        query_terms = set(query.lower().split())

        for doc in vector_results:
            text_lower = doc.text.lower()
            keyword_matches = sum(1 for term in query_terms if term in text_lower)
            keyword_score = keyword_matches / len(query_terms) if query_terms else 0

            # Combine scores
            vector_score = 1.0 - (doc.distance or 0)  # Convert distance to similarity
            hybrid_score = (vector_weight * vector_score) + (
                (1 - vector_weight) * keyword_score
            )

            # Store hybrid score in metadata
            doc.metadata["hybrid_score"] = hybrid_score
            doc.metadata["vector_score"] = vector_score
            doc.metadata["keyword_score"] = keyword_score

        # Sort by hybrid score
        vector_results.sort(
            key=lambda x: x.metadata.get("hybrid_score", 0), reverse=True
        )

        return vector_results[:limit]

    async def _add_documents_async(self, documents: List[VectorDocument]) -> int:
        """Add documents to vector store with embedding generation.

        Args:
            documents: List of documents to index

        Returns:
            Number of documents indexed
        """
        if not documents:
            return 0

        try:
            # Generate embeddings
            texts = [doc.text for doc in documents]
            embeddings = await self.embedding_service.embed_documents(texts)

            if not embeddings or len(embeddings) != len(documents):
                logger.error(
                    f"Embedding generation mismatch: {len(embeddings)} vs {len(documents)}"
                )
                return 0

            # Attach embeddings to documents
            for doc, embedding in zip(documents, embeddings):
                doc.embedding = embedding

            # Add to store
            return self.store.add_documents(documents)

        except Exception as e:
            logger.error(f"Failed to add documents: {e}")
            return 0

    async def initialize_index(self) -> Dict[str, int]:
        """Initialize the search index with all available data.

        Returns:
            Dictionary with counts of indexed items by type
        """
        if not self.enabled:
            logger.warning("Vector search disabled, skipping initialization")
            return {}

        results = {}

        # Index festivals
        try:
            festival_count = await self.index_festivals()
            results["festivals"] = festival_count
        except Exception as e:
            logger.error(f"Failed to index festivals: {e}")
            results["festivals"] = 0

        # Index cities
        try:
            city_count = await self.index_cities()
            results["cities"] = city_count
        except Exception as e:
            logger.error(f"Failed to index cities: {e}")
            results["cities"] = 0

        logger.info(f"Search index initialized: {results}")
        return results


# Global service instance
_search_service: Optional[SemanticSearchService] = None


def get_search_service() -> SemanticSearchService:
    """Get or create semantic search service singleton."""
    global _search_service
    if _search_service is None:
        _search_service = SemanticSearchService()
    return _search_service
