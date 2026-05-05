import pytest
from unittest.mock import MagicMock, patch, AsyncMock
import anyio
from datetime import datetime
from apps.backend.services.vector_store.embeddings import (
    GeminiEmbeddingService,
    EmbeddingService,
    UnifiedEmbeddingService,
    get_embedding_service,
    get_gemini_embedding_service
)

@pytest.fixture
def mock_settings():
    with patch("backend.services.vector_store.embeddings.get_settings") as mock:
        settings = MagicMock()
        settings.google_api_key = "test_key"
        settings.gemini_embedding_model = "models/text-embedding-004"
        settings.embedding_batch_size = 100
        mock.return_value = settings
        yield settings

@pytest.mark.asyncio
async def test_gemini_embedding_service_availability(mock_settings):
    # API key missing (lines 34-36)
    mock_settings.google_api_key = None
    service = GeminiEmbeddingService()
    assert service._available is False

    # ImportError (lines 42-46)
    mock_settings.google_api_key = "key"
    with patch("builtins.__import__", side_effect=ImportError("No module named 'google'")):
        service = GeminiEmbeddingService()
        assert service._available is False

    # Generic Exception (lines 47-49)
    with patch("google.generativeai.configure", side_effect=Exception("Config Error")):
        service = GeminiEmbeddingService()
        assert service._available is False

@pytest.mark.asyncio
async def test_gemini_embed_documents_batching(mock_settings):
    service = GeminiEmbeddingService()
    service._available = True
    service.batch_size = 2
    
    texts = ["text1", "text2", "text3"] # 2 batches
    mock_embeddings = [[0.1, 0.2], [0.3, 0.4], [0.5, 0.6]]
    
    with patch("google.generativeai.embed_content") as mock_embed:
        # Mocking return for each batch
        # Batch 1: texts[0:2] -> ["text1", "text2"]
        # Batch 2: texts[2:3] -> ["text3"]
        mock_embed.side_effect = [
            {"embedding": [[0.1, 0.2], [0.3, 0.4]]},
            {"embedding": [[0.5, 0.6]]}
        ]
        
        results = await service.embed_documents(texts)
        assert results == mock_embeddings
        assert mock_embed.call_count == 2

@pytest.mark.asyncio
async def test_gemini_embed_documents_partial_failure(mock_settings):
    service = GeminiEmbeddingService()
    service._available = True
    service.batch_size = 2
    
    texts = ["text1", "text2", "text3", "text4"]
    with patch("google.generativeai.embed_content") as mock_embed:
        # First batch succeeds, second fails (line 86-91)
        mock_embed.side_effect = [
            {"embedding": [[0.1], [0.2]]},
            Exception("Batch 2 Fail")
        ]
        
        results = await service.embed_documents(texts)
        # Should return partial results (lines 91)
        assert results == [[0.1], [0.2]]

@pytest.mark.asyncio
async def test_gemini_embed_query(mock_settings):
    service = GeminiEmbeddingService()
    service._available = True
    
    with patch("google.generativeai.embed_content") as mock_embed:
        mock_embed.return_value = {"embedding": [[0.9]]}
        res = await service.embed_query("hello")
        assert res == [[0.9]]

    # Error case (lines 118-120) - should raise RuntimeError
    with patch("google.generativeai.embed_content", side_effect=Exception("Query Error")):
        with pytest.raises(RuntimeError):
            await service.embed_query("hello")

def test_embedding_service_sentences(mock_settings):
    # ImportError (lines 132-135)
    with patch("builtins.__import__", side_effect=ImportError("No sentence_transformers")):
        service = EmbeddingService()
        assert service._available is False

    # Successful init
    with patch("sentence_transformers.SentenceTransformer") as mock_st:
        service = EmbeddingService()
        assert service._available is True
        
        # embed_documents (sync) (lines 143-152)
        mock_model = mock_st.return_value
        mock_model.encode.return_value = MagicMock(tolist=lambda: [[0.5], [0.6]])
        
        res = service.embed_documents(["a", "b"])
        assert res == [[0.5], [0.6]]
        
        # embed_query (sync) (lines 160-161)
        res_q = service.embed_query("q")
        assert res_q == [0.5]

@pytest.mark.asyncio
async def test_embedding_service_async_wrappers(mock_settings):
    with patch("sentence_transformers.SentenceTransformer") as mock_st:
        service = EmbeddingService()
        mock_model = mock_st.return_value
        mock_model.encode.return_value = MagicMock(tolist=lambda: [[0.7]])
        
        # embed_documents_async (line 156)
        res = await service.embed_documents_async(["x"])
        assert res == [[0.7]]
        
        # embed_query_async (line 165-166)
        res_q = await service.embed_query_async("y")
        assert res_q == [0.7]

@pytest.mark.asyncio
async def test_unified_service_logic(mock_settings):
    # Gemini available (lines 173-176)
    with patch("backend.services.vector_store.embeddings.GeminiEmbeddingService") as mock_gemini_cls:
        with patch("backend.services.vector_store.embeddings.EmbeddingService") as mock_fallback_cls:
            mock_gemini = mock_gemini_cls.return_value
            mock_gemini._available = True
            
            unified = UnifiedEmbeddingService()
            assert unified._use_gemini is True
            
            # Successful gemini call (lines 179-182)
            mock_gemini.embed_documents = AsyncMock(return_value=[[0.1]])
            res = await unified.embed_documents(["test"])
            assert res == [[0.1]]
            
            # Gemini fails -> Fallback (lines 183-186)
            mock_gemini.embed_documents = AsyncMock(return_value=[])
            mock_fallback = mock_fallback_cls.return_value
            mock_fallback.embed_documents_async = AsyncMock(return_value=[[0.2]])
            res = await unified.embed_documents(["test"])
            assert res == [[0.2]]

            # Same for embed_query (lines 190-196)
            mock_gemini.embed_query = AsyncMock(return_value=[0.3])
            res = await unified.embed_query("q")
            assert res == [0.3]
            
            mock_gemini.embed_query = AsyncMock(return_value=[])
            mock_fallback.embed_query_async = AsyncMock(return_value=[0.4])
            res = await unified.embed_query("q")
            assert res == [0.4]

def test_unified_service_sync(mock_settings):
    with patch("backend.services.vector_store.embeddings.GeminiEmbeddingService") as mock_gemini_cls:
        mock_gemini = mock_gemini_cls.return_value
        mock_gemini._available = True
        mock_gemini.batch_size = 100
        mock_gemini.model = "m"
        
        unified = UnifiedEmbeddingService()
        
        # Gemini sync successful (lines 200-213)
        with patch("google.generativeai.embed_content") as mock_genai_embed:
            mock_genai_embed.return_value = {"embedding": [[0.5]]}
            res = unified.embed_documents_sync(["s"])
            assert res == [[0.5]]
            
            # Gemini sync failure -> Fallback (lines 214-218)
            mock_genai_embed.side_effect = Exception("Sync Fail")
            with patch.object(unified.fallback, 'embed_documents', return_value=[[0.6]]):
                res = unified.embed_documents_sync(["s"])
                assert res == [[0.6]]

        # Same for embed_query_sync (lines 222-236)
        with patch("google.generativeai.embed_content") as mock_genai_embed:
            mock_genai_embed.return_value = {"embedding": [0.7]}
            res = unified.embed_query_sync("q")
            assert res == [0.7] # Line 232 handle list vs single
            
            mock_genai_embed.side_effect = Exception("Sync Q Fail")
            with patch.object(unified.fallback, 'embed_query', return_value=[0.8]):
                res = unified.embed_query_sync("q")
                assert res == [0.8]

def test_unified_properties_and_close(mock_settings):
    unified = UnifiedEmbeddingService()
    # is_available (line 241)
    unified._use_gemini = False
    unified.fallback._available = True
    assert unified.is_available is True
    
    # close (lines 245-247)
    unified.close()
    assert unified.fallback is None

def test_container_managed_helpers(mock_settings):
    # lines 262-263, 275-276
    mock_container = MagicMock()
    mock_container.get.side_effect = ["unified_val", "gemini_val"]
    
    assert get_embedding_service(mock_container) == "unified_val"
    assert get_gemini_embedding_service(mock_container) == "gemini_val"
