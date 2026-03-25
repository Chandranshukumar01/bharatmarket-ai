"""Deep behavioral tests for Search Service.

Coverage Goal: 90%+ for search_service.py
"""

import pytest
from unittest.mock import patch, MagicMock, AsyncMock
from typing import Any, Dict, List

from backend.services.search_service import (
    SemanticSearchService,
    get_search_service,
    _search_service,
)
from backend.services.vector_store.base import VectorDocument


# =============================================================================
# Test Service Initialization
# =============================================================================

@pytest.mark.asyncio
async def test_service_initialization_with_dependencies():
    """Test SemanticSearchService initialization with injected dependencies (Lines 35-54)."""
    mock_store = MagicMock()
    mock_embedding = MagicMock()
    
    service = SemanticSearchService(
        vector_store=mock_store,
        embedding_service=mock_embedding
    )
    
    assert service._vector_store is mock_store
    assert service._embedding_service is mock_embedding
    assert service.enabled is False  # Not initialized yet
    assert service._initialized is False


@pytest.mark.asyncio
async def test_service_initialization_no_dependencies():
    """Test SemanticSearchService initialization without dependencies (Lines 35-54)."""
    service = SemanticSearchService()
    
    assert service._vector_store is None
    assert service._embedding_service is None
    assert service.enabled is False


@pytest.mark.asyncio
async def test_store_property_lazy_load():
    """Test store property lazy loading (Lines 55-65)."""
    mock_store = MagicMock()
    service = SemanticSearchService(vector_store=mock_store)
    
    # First access should set _store
    store = service.store
    assert store is mock_store
    assert service._store is mock_store


@pytest.mark.asyncio
async def test_store_property_returns_none():
    """Test store property returns None when no vector_store (Lines 58-60)."""
    service = SemanticSearchService()
    
    store = service.store
    assert store is None


@pytest.mark.asyncio
async def test_store_setter():
    """Test store setter (Lines 62-65)."""
    service = SemanticSearchService()
    mock_store = MagicMock()
    
    service.store = mock_store
    
    assert service._store is mock_store


@pytest.mark.asyncio
async def test_embedding_service_property_lazy_load():
    """Test embedding_service property lazy loading (Lines 67-72)."""
    service = SemanticSearchService()
    
    with patch("backend.services.search_service.get_embedding_service") as mock_get_emb:
        mock_emb = MagicMock()
        mock_get_emb.return_value = mock_emb
        
        emb_service = service.embedding_service
        
        assert emb_service is mock_emb
        mock_get_emb.assert_called_once()


@pytest.mark.asyncio
async def test_embedding_service_property_cached():
    """Test embedding_service property returns cached value (Lines 70-72)."""
    mock_emb = MagicMock()
    service = SemanticSearchService(embedding_service=mock_emb)
    
    emb_service = service.embedding_service
    
    assert emb_service is mock_emb


# =============================================================================
# Test _initialize Method
# =============================================================================

@pytest.mark.asyncio
async def test_initialize_with_injected_store():
    """Test _initialize with injected vector store (Lines 74-95)."""
    mock_store = MagicMock()
    mock_emb = MagicMock()
    mock_emb.is_available = True
    
    service = SemanticSearchService(
        vector_store=mock_store,
        embedding_service=mock_emb
    )
    
    with patch.object(service, "settings") as mock_settings:
        mock_settings.enable_vector_search = True
        
        await service._initialize()
        
        assert service._vector_store is mock_store
        assert service._store is mock_store
        assert service.collection is mock_store
        assert service.enabled is True
        assert service._initialized is True


@pytest.mark.asyncio
async def test_initialize_creates_new_store():
    """Test _initialize creates new store when none injected (Lines 78-81)."""
    mock_emb = MagicMock()
    mock_emb.is_available = True
    
    service = SemanticSearchService(embedding_service=mock_emb)
    
    with patch("backend.services.search_service.ChromaVectorStore") as mock_store_class:
        mock_store = MagicMock()
        mock_store_class.return_value = mock_store
        
        with patch.object(service, "settings") as mock_settings:
            mock_settings.enable_vector_search = True
            
            await service._initialize()
            
            mock_store_class.assert_called_once()
            assert service._store is mock_store


@pytest.mark.asyncio
async def test_initialize_store_runtime_error():
    """Test _initialize handles RuntimeError (Lines 82-86)."""
    mock_emb = MagicMock()
    mock_emb.is_available = True
    
    service = SemanticSearchService(embedding_service=mock_emb)
    
    with patch("backend.services.search_service.ChromaVectorStore") as mock_store_class:
        mock_store_class.side_effect = RuntimeError("ChromaDB unavailable")
        
        with patch.object(service, "settings") as mock_settings:
            mock_settings.enable_vector_search = True
            
            await service._initialize()
            
            assert service._store is None
            assert service._vector_store is None
            assert service.collection is None
            assert service.enabled is False


@pytest.mark.asyncio
async def test_initialize_disabled_via_settings():
    """Test _initialize when disabled via settings (Lines 88-92)."""
    mock_store = MagicMock()
    mock_emb = MagicMock()
    mock_emb.is_available = True
    
    service = SemanticSearchService(
        vector_store=mock_store,
        embedding_service=mock_emb
    )
    
    with patch.object(service, "settings") as mock_settings:
        mock_settings.enable_vector_search = False
        
        await service._initialize()
        
        assert service.enabled is False


@pytest.mark.asyncio
async def test_initialize_embedding_not_available():
    """Test _initialize when embedding not available (Lines 90-92)."""
    mock_store = MagicMock()
    mock_emb = MagicMock()
    mock_emb.is_available = False
    
    service = SemanticSearchService(
        vector_store=mock_store,
        embedding_service=mock_emb
    )
    
    with patch.object(service, "settings") as mock_settings:
        mock_settings.enable_vector_search = True
        
        await service._initialize()
        
        assert service.enabled is False


# =============================================================================
# Test _ensure_initialized Method
# =============================================================================

@pytest.mark.asyncio
async def test_ensure_initialized_calls_initialize():
    """Test _ensure_initialized calls _initialize when not initialized (Lines 97-100)."""
    service = SemanticSearchService()
    
    with patch.object(service, "_initialize") as mock_init:
        mock_init.return_value = None
        
        await service._ensure_initialized()
        
        mock_init.assert_called_once()


@pytest.mark.asyncio
async def test_ensure_initialized_skips_if_initialized():
    """Test _ensure_initialized skips if already initialized (Lines 99-100)."""
    service = SemanticSearchService()
    service._initialized = True
    
    with patch.object(service, "_initialize") as mock_init:
        await service._ensure_initialized()
        
        mock_init.assert_not_called()


# =============================================================================
# Test index_documents Method
# =============================================================================

@pytest.mark.asyncio
async def test_index_documents_success():
    """Test index_documents with valid documents (Lines 102-124)."""
    mock_store = MagicMock()
    mock_emb = MagicMock()
    
    service = SemanticSearchService(
        vector_store=mock_store,
        embedding_service=mock_emb
    )
    service.enabled = True
    service._initialized = True
    
    documents = [
        {"id": "1", "text": "Document 1", "meta": "data"},
        {"id": "2", "text": "Document 2", "other": "info"}
    ]
    
    with patch.object(service, "_add_documents_async", return_value=2):
        count = await service.index_documents(documents)
        
        assert count == 2


@pytest.mark.asyncio
async def test_index_documents_not_enabled():
    """Test index_documents when service not enabled (Lines 105-106)."""
    service = SemanticSearchService()
    service.enabled = False
    service._initialized = True
    
    documents = [{"id": "1", "text": "Document 1"}]
    
    count = await service.index_documents(documents)
    
    assert count == 0


@pytest.mark.asyncio
async def test_index_documents_skips_empty_text():
    """Test index_documents skips documents with empty text (Lines 111-112)."""
    mock_store = MagicMock()
    mock_emb = MagicMock()
    
    service = SemanticSearchService(
        vector_store=mock_store,
        embedding_service=mock_emb
    )
    service.enabled = True
    service._initialized = True
    
    documents = [
        {"id": "1", "text": ""},  # Empty text
        {"id": "2", "text": "Valid document"}
    ]
    
    with patch.object(service, "_add_documents_async", return_value=1) as mock_add:
        count = await service.index_documents(documents)
        
        assert count == 1


@pytest.mark.asyncio
async def test_index_documents_generates_ids():
    """Test index_documents generates IDs when not provided (Lines 119)."""
    mock_store = MagicMock()
    mock_emb = MagicMock()
    
    service = SemanticSearchService(
        vector_store=mock_store,
        embedding_service=mock_emb
    )
    service.enabled = True
    service._initialized = True
    
    documents = [{"text": "Document without ID"}]
    
    with patch.object(service, "_add_documents_async") as mock_add:
        await service.index_documents(documents)
        
        call_args = mock_add.call_args[0][0]
        assert call_args[0].id.startswith("doc_")


# =============================================================================
# Test index_festivals Method
# =============================================================================

@pytest.mark.asyncio
async def test_index_festivals_success():
    """Test index_festivals with valid festival data (Lines 126-191)."""
    mock_store = MagicMock()
    mock_emb = MagicMock()
    
    service = SemanticSearchService(
        vector_store=mock_store,
        embedding_service=mock_emb
    )
    service.enabled = True
    service._initialized = True
    
    mock_festivals = {
        "diwali": {
            "name": "Diwali",
            "description": "Festival of lights",
            "cultural_significance": "Victory of good over evil",
            "regional_variations": {
                "jaipur": {
                    "local_traditions": "Special diyas",
                    "avg_sales_uplift_percent": 50
                }
            },
            "business_insights": {
                "retail": {
                    "key_products": ["Diyas", "Sweets"],
                    "messaging_angle": "Festive offers"
                }
            },
            "tags": ["festival", "lights"]
        }
    }
    
    with patch("backend.services.search_service.load_festivals", return_value=mock_festivals):
        with patch.object(service, "_add_documents_async", AsyncMock(return_value=1)):
            count = await service.index_festivals()
            
            assert count == 1


@pytest.mark.asyncio
async def test_index_festivals_not_enabled():
    """Test index_festivals when service not enabled (Lines 133-135)."""
    service = SemanticSearchService()
    service.enabled = False
    service._initialized = True
    
    count = await service.index_festivals()
    
    assert count == 0


@pytest.mark.asyncio
async def test_index_festivals_no_festivals():
    """Test index_festivals when no festivals found (Lines 137-140)."""
    mock_store = MagicMock()
    mock_emb = MagicMock()
    
    service = SemanticSearchService(
        vector_store=mock_store,
        embedding_service=mock_emb
    )
    service.enabled = True
    service._initialized = True
    
    with patch("backend.services.search_service.load_festivals", return_value={}):
        count = await service.index_festivals()
        
        assert count == 0


@pytest.mark.asyncio
async def test_index_festivals_non_dict_data():
    """Test index_festivals skips non-dict festival data (Lines 144-145)."""
    mock_store = MagicMock()
    mock_emb = MagicMock()
    
    service = SemanticSearchService(
        vector_store=mock_store,
        embedding_service=mock_emb
    )
    service.enabled = True
    service._initialized = True
    
    mock_festivals = {
        "diwali": {
            "name": "Diwali",
            "description": "Festival of lights"
        },
        "invalid": "not a dict"
    }
    
    with patch("backend.services.search_service.load_festivals", return_value=mock_festivals):
        with patch.object(service, "_add_documents_async", AsyncMock(return_value=1)):
            count = await service.index_festivals()
            
            assert count == 1


@pytest.mark.asyncio
async def test_index_festivals_no_documents():
    """Test index_festivals when no valid documents (Lines 186-191)."""
    mock_store = MagicMock()
    mock_emb = MagicMock()
    
    service = SemanticSearchService(
        vector_store=mock_store,
        embedding_service=mock_emb
    )
    service.enabled = True
    service._initialized = True
    
    mock_festivals = {}  # Empty festivals
    
    with patch("backend.services.search_service.load_festivals", return_value=mock_festivals):
        count = await service.index_festivals()
        
        assert count == 0


# =============================================================================
# Test index_cities Method
# =============================================================================

@pytest.mark.asyncio
async def test_index_cities_success():
    """Test index_cities with valid city data (Lines 193-253)."""
    mock_store = MagicMock()
    mock_emb = MagicMock()
    
    service = SemanticSearchService(
        vector_store=mock_store,
        embedding_service=mock_emb
    )
    service.enabled = True
    service._initialized = True
    
    mock_city_config = {
        "jaipur": {
            "state": "Rajasthan",
            "region": "North",
            "tier": 2,
            "primary_language": "Hindi",
            "key_festivals": ["Diwali", "Holi"],
            "key_sectors": ["Tourism", "Textiles"],
            "cultural_notes": {
                "color_preferences": ["Red", "Pink"],
                "pricing_psychology": "Round numbers preferred",
                "communication_style": "Formal"
            }
        }
    }
    
    with patch("config.settings.CITY_CONFIG", mock_city_config):
        with patch.object(service, "_add_documents_async", AsyncMock(return_value=1)):
            count = await service.index_cities()
            
            assert count == 1


@pytest.mark.asyncio
async def test_index_cities_not_enabled():
    """Test index_cities when service not enabled (Lines 200-202)."""
    service = SemanticSearchService()
    service.enabled = False
    service._initialized = True
    
    count = await service.index_cities()
    
    assert count == 0


@pytest.mark.asyncio
async def test_index_cities_no_cultural_notes():
    """Test index_cities without cultural notes (Lines 220-230)."""
    mock_store = MagicMock()
    mock_emb = MagicMock()
    
    service = SemanticSearchService(
        vector_store=mock_store,
        embedding_service=mock_emb
    )
    service.enabled = True
    service._initialized = True
    
    mock_city_config = {
        "mumbai": {
            "state": "Maharashtra",
            "region": "West",
            "tier": 1,
            "primary_language": "Marathi",
            "key_festivals": ["Ganesh Chaturthi"],
            "key_sectors": ["Finance", "Entertainment"]
            # No cultural_notes
        }
    }
    
    with patch("config.settings.CITY_CONFIG", mock_city_config):
        with patch.object(service, "_add_documents_async", return_value=1):
            count = await service.index_cities()
            
            assert count == 1


# =============================================================================
# Test index_campaign Method
# =============================================================================

@pytest.mark.asyncio
async def test_index_campaign_success():
    """Test index_campaign with valid data (Lines 255-325)."""
    mock_store = MagicMock()
    mock_emb = MagicMock()
    
    service = SemanticSearchService(
        vector_store=mock_store,
        embedding_service=mock_emb
    )
    service.enabled = True
    service._initialized = True
    
    campaign_data = {
        "id": "campaign_1",
        "city": "Jaipur",
        "festival": "Diwali",
        "business_type": "Retail",
        "language": "Hindi",
        "content": {
            "headlines": "Big Diwali Sale",
            "ad_copy": "50% off everything",
            "call_to_action": "Shop Now",
            "cultural_elements": "Diyas and lights"
        },
        "strategy": {
            "target_audience": "Families",
            "key_messaging": "Festive savings"
        },
        "created_at": "2024-01-15"
    }
    
    with patch.object(service, "_add_documents_async", AsyncMock(return_value=1)):
        result = await service.index_campaign(campaign_data)
        
        assert result is True


@pytest.mark.asyncio
async def test_index_campaign_not_enabled():
    """Test index_campaign when service not enabled (Lines 264-266)."""
    service = SemanticSearchService()
    service.enabled = False
    service._initialized = True
    
    campaign_data = {"id": "1", "city": "Jaipur"}
    
    result = await service.index_campaign(campaign_data)
    
    assert result is False


@pytest.mark.asyncio
async def test_index_campaign_exception():
    """Test index_campaign handles exceptions (Lines 322-324)."""
    mock_store = MagicMock()
    mock_emb = MagicMock()
    
    service = SemanticSearchService(
        vector_store=mock_store,
        embedding_service=mock_emb
    )
    service.enabled = True
    service._initialized = True
    
    # Invalid data that will cause an error
    campaign_data = None
    
    result = await service.index_campaign(campaign_data)
    
    assert result is False


@pytest.mark.asyncio
async def test_index_campaign_add_fails():
    """Test index_campaign when _add_documents_async returns 0."""
    mock_store = MagicMock()
    mock_emb = MagicMock()
    
    service = SemanticSearchService(
        vector_store=mock_store,
        embedding_service=mock_emb
    )
    service.enabled = True
    service._initialized = True
    
    campaign_data = {
        "id": "campaign_1",
        "city": "Jaipur",
        "festival": "Diwali",
        "business_type": "Retail",
        "content": {"headlines": "Sale"}
    }
    
    with patch.object(service, "_add_documents_async", AsyncMock(return_value=0)):
        result = await service.index_campaign(campaign_data)
        
        assert result is False


# =============================================================================
# Test search Method
# =============================================================================

@pytest.mark.asyncio
async def test_search_success():
    """Test search with valid query (Lines 327-380)."""
    mock_store = MagicMock()
    mock_emb = AsyncMock()
    mock_emb.is_available = True
    
    service = SemanticSearchService(
        vector_store=mock_store,
        embedding_service=mock_emb
    )
    service.enabled = True
    service._initialized = True
    
    mock_results = [
        VectorDocument(id="1", text="Result 1", metadata={}),
        VectorDocument(id="2", text="Result 2", metadata={})
    ]
    
    mock_store.query.return_value = mock_results
    mock_emb.embed_query = AsyncMock(return_value=[0.1, 0.2, 0.3])
    
    results = await service.search("diwali offers", limit=5)
    
    assert len(results) == 2
    mock_emb.embed_query.assert_called_once_with("diwali offers")


@pytest.mark.asyncio
async def test_search_not_enabled():
    """Test search when service not enabled (Lines 355-357)."""
    service = SemanticSearchService()
    service.enabled = False
    service._initialized = True
    
    results = await service.search("diwali")
    
    assert results == []


@pytest.mark.asyncio
async def test_search_empty_query():
    """Test search with empty query (Lines 359-360)."""
    mock_store = MagicMock()
    mock_emb = MagicMock()
    
    service = SemanticSearchService(
        vector_store=mock_store,
        embedding_service=mock_emb
    )
    service.enabled = True
    service._initialized = True
    
    results = await service.search("   ")
    
    assert results == []


@pytest.mark.asyncio
async def test_search_no_embedding():
    """Test search when embedding generation fails (Lines 364-367)."""
    mock_store = MagicMock()
    mock_emb = AsyncMock()
    
    service = SemanticSearchService(
        vector_store=mock_store,
        embedding_service=mock_emb
    )
    service.enabled = True
    service._initialized = True
    
    mock_emb.embed_query = AsyncMock(return_value=None)
    
    results = await service.search("diwali")
    
    assert results == []


@pytest.mark.asyncio
async def test_search_exception():
    """Test search handles exceptions (Lines 378-380)."""
    mock_store = MagicMock()
    mock_emb = AsyncMock()
    
    service = SemanticSearchService(
        vector_store=mock_store,
        embedding_service=mock_emb
    )
    service.enabled = True
    service._initialized = True
    
    mock_emb.embed_query = AsyncMock(side_effect=Exception("Embedding error"))
    
    results = await service.search("diwali")
    
    assert results == []


@pytest.mark.asyncio
async def test_search_n_results_compat():
    """Test search with n_results parameter compatibility (Lines 348-349)."""
    mock_store = MagicMock()
    mock_emb = AsyncMock()
    
    service = SemanticSearchService(
        vector_store=mock_store,
        embedding_service=mock_emb
    )
    service.enabled = True
    service._initialized = True
    
    mock_store.query.return_value = []
    # Explicitly use AsyncMock to prevent "object list can't be used in await"
    mock_emb.embed_query = AsyncMock(return_value=[0.1, 0.2, 0.3])
    
    await service.search("diwali", n_results=5)
    
    # Check that n_results was used as limit
    call_args = mock_store.query.call_args
    assert call_args[1]["n_results"] == 5


@pytest.mark.asyncio
async def test_search_city_filter_compat():
    """Test search with city parameter compatibility (Lines 351-353)."""
    mock_store = MagicMock()
    mock_emb = AsyncMock()
    
    service = SemanticSearchService(
        vector_store=mock_store,
        embedding_service=mock_emb
    )
    service.enabled = True
    service._initialized = True
    
    mock_store.query.return_value = []
    # Explicitly use AsyncMock to prevent "object list can't be used in await"
    mock_emb.embed_query = AsyncMock(return_value=[0.1, 0.2, 0.3])
    
    await service.search("diwali", city="Jaipur")
    
    # Check that city was added to filters
    call_args = mock_store.query.call_args
    assert call_args[1]["filters"]["city"] == "Jaipur"


# =============================================================================
# Test hybrid_search Method
# =============================================================================

@pytest.mark.asyncio
async def test_hybrid_search_success():
    """Test hybrid_search combining vector and keyword scores (Lines 382-445)."""
    mock_store = MagicMock()
    mock_emb = MagicMock()
    
    service = SemanticSearchService(
        vector_store=mock_store,
        embedding_service=mock_emb
    )
    service.enabled = True
    service._initialized = True
    
    mock_results = [
        VectorDocument(id="1", text="diwali offers and sales", metadata={}, distance=0.1),
        VectorDocument(id="2", text="diwali celebration", metadata={}, distance=0.2),
    ]
    
    with patch.object(service, "search", AsyncMock(return_value=mock_results)):
        results = await service.hybrid_search("diwali offers", limit=2)
        
        assert len(results) <= 2
        # Check hybrid scores were calculated
        for doc in results:
            assert "hybrid_score" in doc.metadata
            assert "vector_score" in doc.metadata
            assert "keyword_score" in doc.metadata


@pytest.mark.asyncio
async def test_hybrid_search_not_enabled():
    """Test hybrid_search when service not enabled (Lines 412-413)."""
    service = SemanticSearchService()
    service.enabled = False
    service._initialized = True
    
    results = await service.hybrid_search("diwali")
    
    assert results == []


@pytest.mark.asyncio
async def test_hybrid_search_no_results():
    """Test hybrid_search when no vector results (Lines 418-419)."""
    mock_store = MagicMock()
    mock_emb = MagicMock()
    
    service = SemanticSearchService(
        vector_store=mock_store,
        embedding_service=mock_emb
    )
    service.enabled = True
    service._initialized = True
    
    with patch.object(service, "search", AsyncMock(return_value=[])):
        results = await service.hybrid_search("diwali")
        
        assert results == []


# =============================================================================
# Test _add_documents_async Method
# =============================================================================

@pytest.mark.asyncio
async def test_add_documents_async_success():
    """Test _add_documents_async with valid documents (Lines 447-479)."""
    mock_store = MagicMock()
    mock_emb = MagicMock()
    
    service = SemanticSearchService(
        vector_store=mock_store,
        embedding_service=mock_emb
    )
    service._store = mock_store
    
    mock_emb.embed_documents = AsyncMock(return_value=[[0.1, 0.2], [0.3, 0.4]])
    mock_store.add_documents.return_value = 2
    
    documents = [
        VectorDocument(id="1", text="Doc 1", metadata={}),
        VectorDocument(id="2", text="Doc 2", metadata={})
    ]
    
    count = await service._add_documents_async(documents)
    
    assert count == 2
    assert documents[0].embedding == [0.1, 0.2]
    assert documents[1].embedding == [0.3, 0.4]


@pytest.mark.asyncio
async def test_add_documents_async_empty():
    """Test _add_documents_async with empty list (Lines 456-457)."""
    service = SemanticSearchService()
    
    count = await service._add_documents_async([])
    
    assert count == 0


@pytest.mark.asyncio
async def test_add_documents_async_embedding_mismatch():
    """Test _add_documents_async with embedding mismatch (Lines 464-468)."""
    mock_store = MagicMock()
    mock_emb = MagicMock()
    
    service = SemanticSearchService(
        vector_store=mock_store,
        embedding_service=mock_emb
    )
    service._store = mock_store
    
    # Return fewer embeddings than documents
    mock_emb.embed_documents.return_value = [[0.1, 0.2]]
    
    documents = [
        VectorDocument(id="1", text="Doc 1", metadata={}),
        VectorDocument(id="2", text="Doc 2", metadata={})
    ]
    
    count = await service._add_documents_async(documents)
    
    assert count == 0


@pytest.mark.asyncio
async def test_add_documents_async_exception():
    """Test _add_documents_async handles exceptions (Lines 477-479)."""
    mock_store = MagicMock()
    mock_emb = MagicMock()
    
    service = SemanticSearchService(
        vector_store=mock_store,
        embedding_service=mock_emb
    )
    service._store = mock_store
    
    mock_emb.embed_documents.side_effect = Exception("Embedding error")
    
    documents = [VectorDocument(id="1", text="Doc 1", metadata={})]
    
    count = await service._add_documents_async(documents)
    
    assert count == 0


# =============================================================================
# Test initialize_index Method
# =============================================================================

@pytest.mark.asyncio
async def test_initialize_index_success():
    """Test initialize_index with successful indexing (Lines 481-510)."""
    mock_store = MagicMock()
    mock_emb = MagicMock()
    
    service = SemanticSearchService(
        vector_store=mock_store,
        embedding_service=mock_emb
    )
    service.enabled = True
    
    with patch.object(service, "index_festivals", AsyncMock(return_value=10)):
        with patch.object(service, "index_cities", AsyncMock(return_value=5)):
            results = await service.initialize_index()
            
            assert results["festivals"] == 10
            assert results["cities"] == 5


@pytest.mark.asyncio
async def test_initialize_index_not_enabled():
    """Test initialize_index when service not enabled (Lines 487-489)."""
    service = SemanticSearchService()
    service.enabled = False
    
    results = await service.initialize_index()
    
    assert results == {}


@pytest.mark.asyncio
async def test_initialize_index_festival_exception():
    """Test initialize_index handles festival indexing exception (Lines 497-499)."""
    mock_store = MagicMock()
    mock_emb = MagicMock()
    
    service = SemanticSearchService(
        vector_store=mock_store,
        embedding_service=mock_emb
    )
    service.enabled = True
    
    with patch.object(service, "index_festivals", AsyncMock(side_effect=Exception("Festival error"))):
        with patch.object(service, "index_cities", AsyncMock(return_value=5)):
            results = await service.initialize_index()
            
            assert results["festivals"] == 0
            assert results["cities"] == 5


@pytest.mark.asyncio
async def test_initialize_index_city_exception():
    """Test initialize_index handles city indexing exception (Lines 505-507)."""
    mock_store = MagicMock()
    mock_emb = MagicMock()
    
    service = SemanticSearchService(
        vector_store=mock_store,
        embedding_service=mock_emb
    )
    service.enabled = True
    
    with patch.object(service, "index_festivals", AsyncMock(return_value=10)):
        with patch.object(service, "index_cities", AsyncMock(side_effect=Exception("City error"))):
            results = await service.initialize_index()
            
            assert results["festivals"] == 10
            assert results["cities"] == 0


# =============================================================================
# Test get_search_service Singleton
# =============================================================================

def test_get_search_service_singleton():
    """Test get_search_service returns singleton (Lines 517-522)."""
    # Reset global
    import backend.services.search_service as search_module
    original = search_module._search_service
    search_module._search_service = None
    
    try:
        service1 = get_search_service()
        service2 = get_search_service()
        
        assert service1 is service2
        assert isinstance(service1, SemanticSearchService)
    finally:
        search_module._search_service = original
