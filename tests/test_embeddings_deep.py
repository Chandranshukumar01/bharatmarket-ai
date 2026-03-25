"""Deep tests for vector store embedding services (2026 Agentic AI Edition)."""

import sys
import pytest
import numpy as np
from unittest.mock import patch, MagicMock

# Create mocks for sentence_transformers
mock_model_class = MagicMock()
mock_sentence_transformers = MagicMock()
mock_sentence_transformers.SentenceTransformer = mock_model_class

# Patch the library module itself before any other imports
import sentence_transformers
sentence_transformers.SentenceTransformer = mock_model_class

# Import the module under test and force its state
import backend.services.vector_store.embeddings as eb_mod
eb_mod.HAS_ST = True
eb_mod.SentenceTransformer = mock_model_class

from backend.services.vector_store.embeddings import (
    GeminiEmbeddingService,
    EmbeddingService,
    UnifiedEmbeddingService,
    get_embedding_service,
    get_gemini_embedding_service
)
from config.settings import Settings

class TestGeminiEmbeddingService:
    @pytest.mark.asyncio
    async def test_gemini_check_availability_no_api_key(self):
        mock_settings = Settings()
        mock_settings.google_api_key = None
        with patch("backend.services.vector_store.embeddings.get_settings", return_value=mock_settings):
            service = GeminiEmbeddingService()
            assert service._available is False

    @pytest.mark.asyncio
    async def test_gemini_check_availability_import_error(self):
        mock_settings = Settings()
        mock_settings.google_api_key = "test_key"
        with patch("backend.services.vector_store.embeddings.get_settings", return_value=mock_settings):
            with patch("builtins.__import__", side_effect=ImportError("No module named 'google'")):
                service = GeminiEmbeddingService()
                assert service._available is False

    @pytest.mark.asyncio
    async def test_gemini_embed_documents_batching(self):
        mock_settings = Settings()
        mock_settings.google_api_key = "test_key"
        mock_settings.embedding_batch_size = 2
        with patch("backend.services.vector_store.embeddings.get_settings", return_value=mock_settings):
            service = GeminiEmbeddingService()
            service._available = True
            texts = ["doc1", "doc2", "doc3"]
            with patch("google.generativeai.embed_content") as mock_embed:
                # Batch of 2 texts should return 2 embeddings
                mock_embed.side_effect = [
                    {"embedding": [[0.1], [0.1]]}, 
                    {"embedding": [[0.1]]}
                ]
                result = await service.embed_documents(texts)
                assert len(result) == 3
                assert mock_embed.call_count == 2

    @pytest.mark.asyncio
    async def test_gemini_embed_documents_empty_input(self):
        service = GeminiEmbeddingService()
        service._available = True
        assert await service.embed_documents([]) == []

    @pytest.mark.asyncio
    async def test_gemini_embed_documents_unavailable(self):
        service = GeminiEmbeddingService()
        service._available = False
        assert await service.embed_documents(["test"]) == []

    @pytest.mark.asyncio
    async def test_gemini_embed_documents_exception_handling(self):
        service = GeminiEmbeddingService()
        service._available = True
        with patch("google.generativeai.embed_content", side_effect=Exception("API Error")):
            assert await service.embed_documents(["test"]) == []

    @pytest.mark.asyncio
    async def test_gemini_embed_query_success(self):
        """Test Gemini query embedding success path."""
        mock_settings = Settings()
        mock_settings.google_api_key = "test_key"
        with patch("backend.services.vector_store.embeddings.get_settings", return_value=mock_settings):
            service = GeminiEmbeddingService()
            service._available = True
            with patch("google.generativeai.embed_content") as mock_embed:
                mock_embed.return_value = {"embedding": [0.1, 0.2, 0.3]}
                result = await service.embed_query("test query")
                assert result == [0.1, 0.2, 0.3]

    @pytest.mark.asyncio
    async def test_gemini_embed_query_unavailable(self):
        """Test Gemini query embedding when service unavailable."""
        service = GeminiEmbeddingService()
        service._available = False
        result = await service.embed_query("test")
        assert result == []

    @pytest.mark.asyncio
    async def test_gemini_embed_query_exception(self):
        """Test Gemini query embedding exception handling."""
        mock_settings = Settings()
        mock_settings.google_api_key = "test_key"
        with patch("backend.services.vector_store.embeddings.get_settings", return_value=mock_settings):
            service = GeminiEmbeddingService()
            service._available = True
            with patch("google.generativeai.embed_content", side_effect=Exception("Query Error")):
                result = await service.embed_query("test")
                assert result == []

    @pytest.mark.asyncio
    async def test_gemini_embed_documents_top_level_exception(self):
        """Test outer try/except block in embed_documents (lines 95-97)."""
        mock_settings = Settings()
        mock_settings.google_api_key = "test_key"
        with patch("backend.services.vector_store.embeddings.get_settings", return_value=mock_settings):
            service = GeminiEmbeddingService()
            service._available = True
            # Mock the embed_content function to raise an exception to trigger outer exception block
            with patch("google.generativeai.embed_content", side_effect=RuntimeError("API fail")):
                result = await service.embed_documents(["test"])
                assert result == []

class TestEmbeddingService:
    def test_fallback_embed_documents_empty(self):
        mock_model = MagicMock()
        mock_sentence_transformers.SentenceTransformer.return_value = mock_model
        service = EmbeddingService()
        service._available = True
        # Result should be exactly []
        assert service.embed_documents([]) == []

    def test_fallback_embed_documents_success(self):
        mock_model = MagicMock()
        mock_model.encode.return_value = np.array([[0.1, 0.2]])
        mock_sentence_transformers.SentenceTransformer.return_value = mock_model
        service = EmbeddingService()
        service._available = True
        assert service.embed_documents(["test"]) == [[0.1, 0.2]]

    def test_fallback_embed_documents_exception(self):
        mock_model = MagicMock()
        mock_model.encode.side_effect = Exception("Encode fail")
        mock_sentence_transformers.SentenceTransformer.return_value = mock_model
        service = EmbeddingService()
        service._available = True
        assert service.embed_documents(["test"]) == []

    def test_fallback_embed_documents_no_model(self):
        """Test embed_documents when model is None (line 146)."""
        mock_sentence_transformers.SentenceTransformer.return_value = MagicMock()
        service = EmbeddingService()
        service._available = True
        service.model = None  # Force model to None
        result = service.embed_documents(["test"])
        assert result == []

    def test_st_embed_query(self):
        """Test Sentence Transformers query embedding."""
        mock_model = MagicMock()
        mock_model.encode.return_value = np.array([[0.3, 0.4, 0.5]])
        mock_sentence_transformers.SentenceTransformer.return_value = mock_model
        service = EmbeddingService()
        service._available = True
        result = service.embed_query("test query")
        assert result == [0.3, 0.4, 0.5]

    def test_st_embed_query_empty(self):
        """Test ST embed_query with empty result."""
        mock_model = MagicMock()
        mock_model.encode.return_value = np.array([])
        mock_sentence_transformers.SentenceTransformer.return_value = mock_model
        service = EmbeddingService()
        service._available = True
        result = service.embed_query("test")
        assert result == []

    def test_embedding_service_init_import_error(self):
        """Test EmbeddingService handles ImportError."""
        with patch.dict('sys.modules', {'sentence_transformers': None}):
            service = EmbeddingService()
            assert service._available is False

class TestUnifiedEmbeddingService:
    @pytest.mark.asyncio
    async def test_unified_embed_documents_gemini_success(self):
        service = UnifiedEmbeddingService()
        service._use_gemini = True
        with patch.object(service.gemini, "embed_documents", return_value=[[0.1]]):
            assert await service.embed_documents(["test"]) == [[0.1]]

    @pytest.mark.chaos
    @pytest.mark.asyncio
    async def test_unified_embed_documents_gemini_fail_fallback(self):
        service = UnifiedEmbeddingService()
        service._use_gemini = True
        with patch.object(service.gemini, "embed_documents", return_value=[]):
            with patch.object(service.fallback, "embed_documents", return_value=[[0.2]]):
                assert await service.embed_documents(["test"]) == [[0.2]]

    @pytest.mark.asyncio
    async def test_unified_embed_query_gemini_success(self):
        """Test Unified embed_query with Gemini success."""
        service = UnifiedEmbeddingService()
        service._use_gemini = True
        with patch.object(service.gemini, "embed_query", return_value=[0.1, 0.2]):
            result = await service.embed_query("test")
            assert result == [0.1, 0.2]

    @pytest.mark.asyncio
    async def test_unified_embed_query_gemini_fail(self):
        """Test Unified embed_query when Gemini fails."""
        service = UnifiedEmbeddingService()
        service._use_gemini = True
        with patch.object(service.gemini, "embed_query", return_value=[]):
            with patch.object(service.fallback, "embed_query_async", return_value=[0.3, 0.4]):
                result = await service.embed_query("test")
                assert result == [0.3, 0.4]

    @pytest.mark.asyncio
    async def test_unified_embed_query_fallback(self):
        """Test Unified embed_query when Gemini not available."""
        service = UnifiedEmbeddingService()
        service._use_gemini = False
        with patch.object(service.fallback, "embed_query_async", return_value=[0.5, 0.6]):
            result = await service.embed_query("test")
            assert result == [0.5, 0.6]

    def test_unified_embed_documents_sync_gemini(self):
        """Test sync document embedding with Gemini."""
        service = UnifiedEmbeddingService()
        service._use_gemini = True
        with patch("google.generativeai.embed_content") as mock_embed:
            mock_embed.return_value = {"embedding": [[0.1], [0.2]]}
            result = service.embed_documents_sync(["doc1", "doc2"])
            assert result == [[0.1], [0.2]]

    def test_unified_embed_documents_sync_exception(self):
        """Test sync document embedding with Gemini exception."""
        service = UnifiedEmbeddingService()
        service._use_gemini = True
        # Set up fallback mock model directly
        mock_model = MagicMock()
        mock_model.encode.return_value = np.array([[0.3], [0.4]])
        service.fallback._available = True
        service.fallback.model = mock_model
        with patch("google.generativeai.embed_content", side_effect=Exception("Gemini fail")):
            result = service.embed_documents_sync(["doc1", "doc2"])
            assert result == [[0.3], [0.4]]

    def test_unified_embed_documents_sync_fallback(self):
        """Test sync document embedding fallback only."""
        service = UnifiedEmbeddingService()
        service._use_gemini = False
        # Set up fallback mock model directly
        mock_model = MagicMock()
        mock_model.encode.return_value = np.array([[0.5], [0.6]])
        service.fallback._available = True
        service.fallback.model = mock_model
        result = service.embed_documents_sync(["doc1", "doc2"])
        assert result == [[0.5], [0.6]]

    def test_unified_embed_query_sync_gemini(self):
        """Test sync query embedding with Gemini."""
        service = UnifiedEmbeddingService()
        service._use_gemini = True
        with patch("google.generativeai.embed_content") as mock_embed:
            mock_embed.return_value = {"embedding": [0.1, 0.2, 0.3]}
            result = service.embed_query_sync("test query")
            assert result == [0.1, 0.2, 0.3]

    def test_unified_embed_query_sync_exception(self):
        """Test sync query embedding with Gemini exception."""
        service = UnifiedEmbeddingService()
        service._use_gemini = True
        # Set up fallback mock model directly
        mock_model = MagicMock()
        mock_model.encode.return_value = np.array([[0.4, 0.5, 0.6]])
        service.fallback._available = True
        service.fallback.model = mock_model
        with patch("google.generativeai.embed_content", side_effect=Exception("Gemini fail")):
            result = service.embed_query_sync("test")
            assert result == [0.4, 0.5, 0.6]

    def test_unified_embed_query_sync_fallback(self):
        """Test sync query embedding fallback only."""
        service = UnifiedEmbeddingService()
        service._use_gemini = False
        # Set up fallback mock model directly
        mock_model = MagicMock()
        mock_model.encode.return_value = np.array([[0.7, 0.8, 0.9]])
        service.fallback._available = True
        service.fallback.model = mock_model
        result = service.embed_query_sync("test")
        assert result == [0.7, 0.8, 0.9]


class Test2026AdvancedVerification:
    @pytest.mark.chaos
    @pytest.mark.asyncio
    async def test_gemini_to_fallback_rotation_429(self):
        service = UnifiedEmbeddingService()
        service._use_gemini = True
        with patch.object(service.gemini, "embed_documents", return_value=[]):
            with patch.object(service.fallback, "embed_documents", return_value=[[0.5]]):
                result = await service.embed_documents(["test"])
                assert result == [[0.5]]

    @pytest.mark.chaos
    @pytest.mark.asyncio
    async def test_batch_partial_failure_50_100(self):
        service = GeminiEmbeddingService()
        service.batch_size = 50
        service._available = True
        with patch("google.generativeai.embed_content") as mock_embed:
            # Batch 1 success (50 docs -> 50 embeddings), Batch 2 fail
            mock_embed.side_effect = [
                {"embedding": [[0.1]] * 50}, 
                Exception("Batch Fail")
            ]
            result = await service.embed_documents(["doc"]*100)
            # Refactored behavior returns partial results
            assert len(result) == 50

    def test_unified_is_available_both_unavailable(self):
        """Test is_available when both services unavailable."""
        service = UnifiedEmbeddingService()
        service._use_gemini = False
        service.fallback._available = False
        assert service.is_available is False

    def test_unified_is_available_gemini_only(self):
        """Test is_available when only Gemini available."""
        service = UnifiedEmbeddingService()
        service._use_gemini = True
        service.fallback._available = False
        assert service.is_available is True

    def test_unified_is_available_fallback_only(self):
        """Test is_available when only fallback available."""
        service = UnifiedEmbeddingService()
        service._use_gemini = False
        service.fallback._available = True
        assert service.is_available is True

    def test_unified_is_available_both_available(self):
        """Test is_available when both services available."""
        service = UnifiedEmbeddingService()
        service._use_gemini = True
        service.fallback._available = True
        assert service.is_available is True

    def test_get_gemini_embedding_service_cached(self):
        """Test get_gemini_embedding_service returns cached instance."""
        # Clear cache first
        from backend.services.vector_store.embeddings import get_gemini_embedding_service
        get_gemini_embedding_service.cache_clear()
        
        service1 = get_gemini_embedding_service()
        service2 = get_gemini_embedding_service()
        assert service1 is service2

    @pytest.mark.chaos
    def test_gemini_check_availability_exception(self):
        """Test Gemini _check_availability with generic exception."""
        mock_settings = Settings()
        mock_settings.google_api_key = "test_key"
        with patch("backend.services.vector_store.embeddings.get_settings", return_value=mock_settings):
            with patch("builtins.__import__", side_effect=Exception("Unexpected error")):
                service = GeminiEmbeddingService()
                assert service._available is False

    @pytest.mark.chaos
    def test_embedding_service_init_exception(self):
        """Test EmbeddingService __init__ with generic exception."""
        mock_sentence_transformers.SentenceTransformer.side_effect = Exception("Model load fail")
        service = EmbeddingService()
        assert service._available is False
        assert service.model is None
        # Reset mock
        mock_sentence_transformers.SentenceTransformer.side_effect = None
