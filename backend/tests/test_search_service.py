import pytest
import unittest.mock as mock
from backend.services.search_service import SemanticSearchService, get_search_service
from backend.services.vector_store.base import VectorDocument

@pytest.fixture
def service():
    with mock.patch("backend.services.search_service.get_settings") as mock_settings:
        ms = mock.Mock()
        ms.enable_vector_search = True
        mock_settings.return_value = ms
        
        with mock.patch("backend.services.search_service.get_embedding_service") as mock_emb:
            me = mock.Mock()
            me.is_available = True
            mock_emb.return_value = me
            
            yield SemanticSearchService()

@pytest.mark.asyncio
async def test_search_service_initialization(service):
    with mock.patch("backend.services.search_service.ChromaVectorStore") as mock_store:
        await service._initialize()
        assert service.enabled is True
        assert service._initialized is True
        assert service.store is not None

@pytest.mark.asyncio
async def test_index_documents_success(service):
    service.enabled = True
    service._initialized = True
    service.store = mock.Mock()
    service.embedding_service = mock.AsyncMock()
    service.embedding_service.embed_documents.return_value = [[0.1, 0.2]]
    
    docs = [{"text": "hello world", "id": "1"}]
    with mock.patch.object(service, "_add_documents_async", new_callable=mock.AsyncMock) as mock_add:
        mock_add.return_value = 1
        count = await service.index_documents(docs)
        assert count == 1
        mock_add.assert_called_once()

@pytest.mark.asyncio
async def test_search_success(service):
    service.enabled = True
    service._initialized = True
    service.store = mock.Mock()
    service.embedding_service = mock.AsyncMock()
    service.embedding_service.embed_query.return_value = [0.1, 0.2]
    
    mock_doc = VectorDocument(id="1", text="match", metadata={})
    service.store.query.return_value = [mock_doc]
    
    results = await service.search("query")
    assert len(results) == 1
    assert results[0].text == "match"

@pytest.mark.asyncio
async def test_hybrid_search(service):
    service.enabled = True
    service._initialized = True
    
    mock_doc = VectorDocument(id="1", text="festival diwali in jaipur", metadata={})
    mock_doc.distance = 0.1 # High similarity
    
    with mock.patch.object(service, "search", new_callable=mock.AsyncMock) as mock_vsearch:
        mock_vsearch.return_value = [mock_doc]
        
        results = await service.hybrid_search("diwali jaipur")
        assert len(results) == 1
        assert "hybrid_score" in results[0].metadata
        assert results[0].metadata["keyword_score"] == 1.0

@pytest.mark.asyncio
async def test_index_festivals_smoke(service):
    service.enabled = True
    service._initialized = True
    
    with mock.patch("backend.services.search_service.load_festivals") as mock_load:
        mock_load.return_value = {"diwali": {"name": "Diwali", "description": "Festival of lights"}}
        with mock.patch.object(service, "_add_documents_async", new_callable=mock.AsyncMock) as mock_add:
            mock_add.return_value = 1
            count = await service.index_festivals()
            assert count == 1
            mock_add.assert_called_once()
