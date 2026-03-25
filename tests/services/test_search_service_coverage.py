import pytest
from unittest.mock import MagicMock, patch, AsyncMock
from backend.services.search_service import (
    SemanticSearchService,
    get_search_service,
    VectorDocument
)

@pytest.fixture
def mock_embedding_service():
    service = MagicMock()
    service.is_available = True
    service.embed_query = AsyncMock(return_value=[0.1, 0.2])
    service.embed_documents = AsyncMock(return_value=[[0.1, 0.2]])
    return service

@pytest.fixture
def mock_vector_store():
    store = MagicMock()
    store.add_documents.return_value = 1
    store.query.return_value = [
        VectorDocument(id="doc1", text="text1", metadata={"city": "mumbai"}, distance=0.1)
    ]
    return store

@pytest.mark.asyncio
async def test_search_service_initialization(mock_embedding_service):
    # lines 45-53, 78-79
    with patch("backend.services.search_service.get_settings") as mock_settings:
        mock_settings.return_value.enable_vector_search = True
        
        service = SemanticSearchService(embedding_service=mock_embedding_service)
        assert service._initialized is False
        
        with patch("backend.services.search_service.ChromaVectorStore") as mock_chroma:
            await service._initialize()
            assert service._initialized is True
            assert service.enabled is True
            mock_chroma.assert_called_once()

@pytest.mark.asyncio
async def test_index_festivals_rich_content(mock_embedding_service, mock_vector_store):
    # lines 137-180
    service = SemanticSearchService(vector_store=mock_vector_store, embedding_service=mock_embedding_service)
    service.enabled = True
    service._initialized = True
    
    mock_festivals = {
        "diwali": {
            "name": "Diwali",
            "description": "Festival of lights",
            "cultural_significance": "Victory of light",
            "regional_variations": {
                "mumbai": {"local_traditions": "Fireworks at Marine Drive", "avg_sales_uplift_percent": 30}
            },
            "business_insights": {
                "jewelry": {"key_products": ["Gold"], "messaging_angle": "Invest in future"}
            }
        }
    }
    
    with patch("backend.services.search_service.load_festivals", return_value=mock_festivals):
        count = await service.index_festivals()
        assert count == 1
        # Check if text building was correct (internal call to add_documents)
        args, _ = mock_vector_store.add_documents.call_args
        doc = args[0][0]
        assert "Festival: Diwali" in doc.text
        assert "In mumbai: Fireworks at Marine Drive" in doc.text
        assert "For jewelry: ['Gold']" in doc.text

@pytest.mark.asyncio
async def test_index_cities_rich_content(mock_embedding_service, mock_vector_store):
    # lines 203-241
    service = SemanticSearchService(vector_store=mock_vector_store, embedding_service=mock_embedding_service)
    service.enabled = True
    service._initialized = True
    
    mock_city_config = {
        "mumbai": {
            "state": "Maharashtra",
            "region": "West",
            "tier": 1,
            "primary_language": "Marathi",
            "key_festivals": ["Diwali", "Ganesh Chaturthi"],
            "key_sectors": ["Finance"],
            "cultural_notes": {
                "color_preferences": ["Red", "Gold"],
                "pricing_psychology": "Premium focus",
                "communication_style": "Fast-paced"
            }
        }
    }
    
    with patch("backend.services.search_service.CITY_CONFIG", mock_city_config):
        count = await service.index_cities()
        assert count == 1
        args, _ = mock_vector_store.add_documents.call_args
        doc = args[0][0]
        assert "City: Mumbai" in doc.text
        assert "Color Preferences: Red, Gold" in doc.text

@pytest.mark.asyncio
async def test_index_campaign_coverage(mock_embedding_service, mock_vector_store):
    # lines 269-320
    service = SemanticSearchService(vector_store=mock_vector_store, embedding_service=mock_embedding_service)
    service.enabled = True
    service._initialized = True
    
    campaign = {
        "id": "c1",
        "city": "Mumbai",
        "festival": "Diwali",
        "content": {
            "headlines": "Happy Diwali",
            "ad_copy": "Big Sale",
            "call_to_action": "Buy Now",
            "cultural_elements": "Diyas"
        },
        "strategy": {
            "target_audience": "Families",
            "key_messaging": "Tradition"
        }
    }
    
    success = await service.index_campaign(campaign)
    assert success is True
    args, _ = mock_vector_store.add_documents.call_args
    doc = args[0][0]
    assert "Headlines: Happy Diwali" in doc.text
    assert "Target: Families" in doc.text

@pytest.mark.asyncio
async def test_search_logic_coverage(mock_embedding_service, mock_vector_store):
    service = SemanticSearchService(vector_store=mock_vector_store, embedding_service=mock_embedding_service)
    service.enabled = True
    service._initialized = True
    
    # Empty query (line 359-360)
    assert await service.search("") == []
    
    # Query with compatibility city filter (line 351-354)
    res = await service.search("jewelry", city="Mumbai", n_results=5)
    assert len(res) == 1
    mock_vector_store.query.assert_called_with(
        query_embedding=[0.1, 0.2],
        n_results=5,
        filters={"city": "Mumbai"}
    )

@pytest.mark.asyncio
async def test_hybrid_search_logic(mock_embedding_service, mock_vector_store):
    # lines 405-445
    service = SemanticSearchService(vector_store=mock_vector_store, embedding_service=mock_embedding_service)
    service.enabled = True
    service._initialized = True
    
    # Mock search results for hybrid logic
    docset = [
        VectorDocument(id="d1", text="festival diwali celebration", distance=0.2), # Vector sim 0.8
        VectorDocument(id="d2", text="city mumbai context", distance=0.5) # Vector sim 0.5
    ]
    
    with patch.object(service, 'search', AsyncMock(return_value=docset)):
        # Query: "diwali"
        # d1 keyword score: 1/1 = 1.0
        # d2 keyword score: 0/1 = 0.0
        # Hybrid d1 (0.7*0.8 + 0.3*1.0) = 0.56 + 0.3 = 0.86
        # Hybrid d2 (0.7*0.5 + 0.3*0.0) = 0.35
        
        res = await service.hybrid_search("diwali", limit=5)
        assert res[0].id == "d1"
        assert res[0].metadata["hybrid_score"] == pytest.approx(0.86)
        assert res[1].id == "d2"
        assert res[1].metadata["hybrid_score"] == pytest.approx(0.35)

@pytest.mark.asyncio
async def test_initialize_index_coverage(mock_embedding_service, mock_vector_store):
    service = SemanticSearchService(vector_store=mock_vector_store, embedding_service=mock_embedding_service)
    service.enabled = True
    service._initialized = True
    
    with patch.object(service, 'index_festivals', AsyncMock(return_value=12)):
        with patch.object(service, 'index_cities', AsyncMock(return_value=5)):
            counts = await service.initialize_index()
            assert counts == {"festivals": 12, "cities": 5}

    # Error branches (lines 498, 506)
    with patch.object(service, 'index_festivals', AsyncMock(side_effect=Exception("Failing"))):
        with patch.object(service, 'index_cities', AsyncMock(side_effect=Exception("Failing"))):
            counts = await service.initialize_index()
            assert counts == {"festivals": 0, "cities": 0}

def test_global_singleton():
    # lines 513-523
    from backend.services.search_service import _search_service
    # Ensure it's None initially (or from previous tests)
    with patch("backend.services.search_service._search_service", None):
        s1 = get_search_service()
        s2 = get_search_service()
        assert s1 is s2
        assert isinstance(s1, SemanticSearchService)

@pytest.mark.asyncio
async def test_add_documents_async_mismatch(mock_embedding_service, mock_vector_store):
    # lines 464-468
    service = SemanticSearchService(vector_store=mock_vector_store, embedding_service=mock_embedding_service)
    service.enabled = True
    service._initialized = True
    
    mock_embedding_service.embed_documents = AsyncMock(return_value=[[0.1]]) # Only 1 embedding
    docs = [VectorDocument(id="1", text="a"), VectorDocument(id="2", text="b")] # 2 docs
    
    count = await service._add_documents_async(docs)
    assert count == 0
