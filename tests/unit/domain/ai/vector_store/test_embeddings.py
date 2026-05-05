"""Risk-based comprehensive tests for Embeddings Service (2026 FIX).

Risk Score: 1.40 (Embedding generation)
Focus: Unified service, Gemini primary, Sentence-Transformers fallback, Singleton pattern
"""

import pytest
from unittest.mock import patch, AsyncMock, MagicMock
from apps.backend.domain.ai.vector_store.embeddings import (
    UnifiedEmbeddingService,
    GeminiEmbeddingService,
    EmbeddingService,
    get_embedding_service,
    reset_embedding_services,
)


# ============================================================================
# A. UNIFIED SERVICE (CRITICAL)
# ============================================================================

class TestUnifiedEmbeddingService:
    """CRITICAL: Unified service must handle primary and fallback logic."""

    @pytest.mark.asyncio
    async def test_prefers_gemini_when_available(self):
        """
        BEHAVIOR_ID: EMBED_001
        BEHAVIOR: Should use Gemini if available.
        """
        service = UnifiedEmbeddingService()
        
        # Mock Gemini as available
        service.gemini = MagicMock(spec=GeminiEmbeddingService)
        service.gemini.available = True
        service.gemini.embed_documents = AsyncMock(return_value=[[0.1] * 768])
        
        service.fallback = MagicMock(spec=EmbeddingService)
        
        results = await service.embed_documents(["test"])
        
        assert results == [[0.1] * 768]
        service.gemini.embed_documents.assert_called_once()
        service.fallback.embed_documents_async.assert_not_called()

    @pytest.mark.asyncio
    async def test_falls_back_to_sentence_transformers(self):
        """
        BEHAVIOR_ID: EMBED_002
        BEHAVIOR: Should use fallback if Gemini fails or is unavailable.
        """
        service = UnifiedEmbeddingService()
        
        # Mock Gemini as unavailable
        service.gemini = MagicMock(spec=GeminiEmbeddingService)
        service.gemini.available = False
        
        service.fallback = MagicMock(spec=EmbeddingService)
        service.fallback.embed_documents_async = AsyncMock(return_value=[[0.2] * 384])
        
        results = await service.embed_documents(["test"])
        
        assert results == [[0.2] * 384]
        service.fallback.embed_documents_async.assert_called_once()

    @pytest.mark.asyncio
    async def test_falls_back_on_gemini_error(self):
        """
        BEHAVIOR_ID: EMBED_003
        BEHAVIOR: Should fall back if Gemini raises an error.
        """
        service = UnifiedEmbeddingService()
        
        service.gemini = MagicMock(spec=GeminiEmbeddingService)
        service.gemini.available = True
        service.gemini.embed_documents = AsyncMock(side_effect=RuntimeError("API Key Invalid"))
        
        service.fallback = MagicMock(spec=EmbeddingService)
        service.fallback.embed_documents_async = AsyncMock(return_value=[[0.3] * 384])
        
        results = await service.embed_documents(["test"])
        
        assert results == [[0.3] * 384]
        service.fallback.embed_documents_async.assert_called_once()


# ============================================================================
# B. GEMINI SERVICE
# ============================================================================

class TestGeminiEmbeddingService:
    """HIGH: Gemini-specific logic."""

    @pytest.mark.asyncio
    async def test_gemini_batches_requests(self):
        """
        BEHAVIOR_ID: EMBED_004
        BEHAVIOR: Gemini must batch requests according to batch_size.
        """
        service = GeminiEmbeddingService()
        service.batch_size = 2
        service.available = True
        
        mock_client = MagicMock()
        service._genai = mock_client
        
        def mock_embed(model, contents, config):
            resp = MagicMock()
            embs = []
            # 'contents' can be a list or a single string
            count = len(contents) if isinstance(contents, list) else 1
            for _ in range(count):
                m = MagicMock()
                m.values = [0.1] * 768
                embs.append(m)
            resp.embeddings = embs
            return resp

        mock_client.models.embed_content.side_effect = mock_embed
        
        texts = ["t1", "t2", "t3", "t4", "t5"]
        # With batch_size 2, it should take 3 calls (2+2+1)
        
        with patch("anyio.to_thread.run_sync", side_effect=lambda f: f()):
            results = await service.embed_documents(texts)
            
        assert len(results) == 5
        assert mock_client.models.embed_content.call_count == 3


# ============================================================================
# C. SINGLETON PATTERN
# ============================================================================

class TestSingletonPattern:
    """CRITICAL: Singletons must be stable and resettable."""

    def test_get_embedding_service_is_singleton(self):
        """
        BEHAVIOR_ID: VECTOR_165
        BEHAVIOR: BEHAVIOR_ID: VECTOR_100
        """
        reset_embedding_services()
        s1 = get_embedding_service()
        s2 = get_embedding_service()
        assert s1 is s2

    def test_reset_works(self):
        """
        BEHAVIOR_ID: VECTOR_166
        BEHAVIOR: BEHAVIOR_ID: VECTOR_101
        """
        s1 = get_embedding_service()
        reset_embedding_services()
        s2 = get_embedding_service()
        assert s1 is not s2


# ============================================================================
# D. SYNC METHODS
# ============================================================================

class TestSyncMethods:
    """HIGH: Synchronous methods for legacy compatibility."""

    def test_embed_documents_sync_uses_fallback(self):
        """
        BEHAVIOR_ID: VECTOR_167
        BEHAVIOR: BEHAVIOR_ID: VECTOR_102
        """
        service = UnifiedEmbeddingService()
        service.gemini.available = False
        
        with patch.object(service.fallback, 'embed_documents', return_value=[[0.5]*384]) as mock_sync:
            results = service.embed_documents_sync(["test"])
            assert results == [[0.5]*384]
            mock_sync.assert_called_once()
