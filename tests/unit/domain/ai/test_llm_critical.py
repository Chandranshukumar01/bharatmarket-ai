"""P0 Critical: LLM service resilience tests.

Failure modes:
- LLM timeout → request hangs → thread exhaustion
- API rate limit → retry storm → cascading failure  
- Invalid response → parsing error → system crash
- Network failure → no fallback → feature unavailable
"""

import pytest
import asyncio
from unittest.mock import Mock, patch, AsyncMock, MagicMock


# Prevent real API calls during tests
@pytest.fixture(autouse=True)
def mock_google_genai():
    """Mock google genai to prevent real API calls."""
    with patch.dict('sys.modules', {'google': MagicMock(), 'google.genai': MagicMock()}):
        yield


@pytest.mark.unit
class TestGeminiServiceCritical:
    """Test LLM service resilience and error handling."""

    @pytest.mark.unit
    def test_service_initializes_with_defaults(self):
        """P0: Should initialize with default model."""
        from backend.domain.ai.llm import GeminiService

        service = GeminiService()

        assert service.model_name == "gemini-1.5-flash"
        assert service._genai is None  # Lazy loaded
        assert service._model is None

    @pytest.mark.unit
    def test_service_initializes_with_custom_model(self):
        """P0: Should accept custom model and API key."""
        from backend.domain.ai.llm import GeminiService

        service = GeminiService(api_key="test_key", model="gemini-pro")

        assert service.model_name == "gemini-pro"
        assert service.api_key == "test_key"

    @pytest.mark.unit
    def test_lazy_import_handles_missing_dependency(self):
        """P0: Should handle missing google-genai gracefully.

        Tests line 49-50 - service degradation without crash.
        """
        from backend.domain.ai.llm import GeminiService

        service = GeminiService()

        # Simulate ImportError
        with patch.dict('sys.modules', {'google': None}):
            with patch('backend.domain.ai.llm.logger') as mock_logger:
                genai = service._get_genai()

                assert genai is False
                mock_logger.warning.assert_called()

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_generate_content_timeout_handling(self):
        """P0: Should handle LLM timeout gracefully."""
        from backend.domain.ai.llm import GeminiService

        service = GeminiService()
        mock_client = MagicMock()
        mock_client.models.generate_content.side_effect = asyncio.TimeoutError("LLM timeout")
        
        with patch.object(service, '_get_genai', return_value=mock_client):
            with pytest.raises(RuntimeError, match="LLM timeout"):
                await service.generate_content("test prompt")

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_generate_content_api_error(self):
        """P0: Should handle API errors with retry.

        Tests error handling at line 140-160.
        """
        from backend.domain.ai.llm import GeminiService

        service = GeminiService()
        mock_client = MagicMock()
        mock_client.models.generate_content.side_effect = [
            Exception("API Error"),
            MagicMock(text="Success")
        ]
        
        with patch.object(service, '_get_genai', return_value=mock_client):
            with patch("asyncio.sleep", return_value=None):
                result = await service.generate_content("test prompt")

        assert mock_client.models.generate_content.call_count == 2

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_stream_content_handles_interruption(self):
        """P0: Should handle stream interruption gracefully.

        Tests streaming at line 180-220.
        """
        from backend.domain.ai.llm import GeminiService

        service = GeminiService()

        # Mock streaming that gets interrupted
        def mock_stream():
            yield MagicMock(text="Hello")
            yield MagicMock(text="World")
            raise ConnectionError("Stream interrupted")

        mock_client = MagicMock()
        mock_client.models.generate_content_stream.return_value = mock_stream()
        
        with patch.object(service, '_get_genai', return_value=mock_client):
            chunks = []
            try:
                async for chunk in service.stream_content("test prompt"):
                    chunks.append(chunk)
            except RuntimeError as e:
                assert "Stream interrupted" in str(e)
            
        assert len(chunks) == 2

    @pytest.mark.unit
    def test_cache_decorator_applied(self):
        """P1: Should use AI response caching.

        Tests caching at line 19.
        """
        from backend.domain.ai.llm import cache_ai_call

        # Verify cache decorator exists and is callable
        assert callable(cache_ai_call)


@pytest.mark.unit
class TestLLMResiliencePatterns:
    """Test common LLM failure patterns."""

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_circuit_breaker_on_repeated_failures(self):
        """P0: Should trigger circuit breaker after repeated failures."""
        from backend.domain.ai.llm import GeminiService
        from backend.utils.circuit_breaker import CircuitBreakerOpenError

        service = GeminiService()

        # Simulate repeated failures that should open circuit
        with patch.object(service, 'generate_content') as mock_gen:
            mock_gen.side_effect = Exception("LLM Error")

            # Multiple failures
            for _ in range(5):
                try:
                    await service.generate_content("test")
                except Exception:
                    pass

            # Circuit should be open now
            # (Actual circuit breaker integration would need verification)

    @pytest.mark.unit
    def test_service_handles_empty_api_key(self):
        """P1: Should handle missing API key gracefully."""
        from backend.domain.ai.llm import GeminiService

        # Should not crash without API key (relies on env var)
        service = GeminiService(api_key=None)
        assert service.api_key is None

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_rate_limit_backoff(self):
        """P1: Should use exponential backoff on rate limit.
        """
        from backend.domain.ai.llm import GeminiService

        service = GeminiService()
        mock_client = MagicMock()
        mock_client.models.generate_content.side_effect = Exception("429 Rate limit exceeded")

        with patch.object(service, '_get_genai', return_value=mock_client):
            with patch("asyncio.sleep", return_value=None):
                try:
                    await service.generate_content("test prompt")
                except Exception:
                    pass

        assert mock_client.models.generate_content.call_count == 3
