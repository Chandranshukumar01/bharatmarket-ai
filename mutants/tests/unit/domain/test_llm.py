"""Tests for GeminiService in backend/domain/ai/llm.py.

Unit tests for AI content generation service with mocked Gemini API.
"""
import pytest
import asyncio
from unittest.mock import Mock, patch, MagicMock, AsyncMock
from typing import AsyncGenerator

from backend.domain.ai.llm import GeminiService, get_gemini_service, _gemini_service


@pytest.fixture
def mock_genai():
    """Fixture to mock google.genai module (Client-based API)."""
    import sys
    
    # Create mock response object that mimics genai types
    mock_response = MagicMock()
    mock_response.text = "Generated test content"
    
    # Create mock for models interface (has generate_content and generate_content_stream)
    mock_models = MagicMock()
    mock_models.generate_content = MagicMock(return_value=mock_response)
    
    # For streaming, create default chunks (tests can override return_value)
    default_chunks = [
        MagicMock(text="First chunk "),
        MagicMock(text="Second chunk "),
        MagicMock(text="Third chunk")
    ]
    mock_models.generate_content_stream = MagicMock(return_value=iter(default_chunks))
    
    # Create mock Client class
    mock_client_instance = MagicMock()
    mock_client_instance.models = mock_models
    
    mock_client_class = MagicMock(return_value=mock_client_instance)
    
    # Create fake genai module
    fake_genai = MagicMock()
    fake_genai.Client = mock_client_class
    
    # Store original module if it exists
    original_google = sys.modules.get('google')
    
    # Set up fake google namespace package
    fake_google = MagicMock()
    fake_google.genai = fake_genai
    
    # Inject mock into sys.modules
    sys.modules['google.genai'] = fake_genai
    sys.modules['google'] = fake_google
    
    yield fake_genai
    
    # Cleanup: restore or remove injected modules
    if 'google.genai' in sys.modules:
        del sys.modules['google.genai']
        
    if original_google is not None:
        sys.modules['google'] = original_google
    elif 'google' in sys.modules:
        del sys.modules['google']


@pytest.fixture
def gemini_service(mock_genai):
    """Create a GeminiService instance with mocked dependencies."""
    # Reset singleton for test isolation
    import backend.domain.ai.llm as llm_module
    llm_module._gemini_service = None
    
    service = GeminiService(api_key="test-api-key", model="gemini-1.5-flash")
    return service


class TestGeminiServiceInitialization:
    """Test GeminiService initialization and configuration."""
    
    def test_init_with_api_key(self):
        """Test initialization with explicit API key."""
        service = GeminiService(api_key="test-key", model="gemini-pro")
        assert service.api_key == "test-key"
        assert service.model_name == "gemini-pro"
        assert service._model is None
        assert service._genai is None
    
    def test_init_defaults(self):
        """Test initialization with default values."""
        service = GeminiService()
        assert service.api_key is None
        assert service.model_name == "gemini-1.5-flash"
        assert service._model is None
        assert service._genai is None


class TestGeminiServiceLazyLoading:
    """Test lazy loading of generativeai module and model."""
    
    def test_get_genai_lazy_loads(self, gemini_service, mock_genai):
        """Test that _get_genai loads module only on first call."""
        # First call should import and create client
        genai = gemini_service._get_genai()
        mock_genai.Client.assert_called_once_with(api_key="test-api-key")
        
        # Second call should return cached instance
        genai2 = gemini_service._get_genai()
        mock_genai.Client.assert_called_once()  # Still only once
        assert genai is genai2
    
    def test_get_genai_without_api_key(self, mock_genai):
        """Test _get_genai when no API key provided."""
        service = GeminiService()
        genai = service._get_genai()
        # Client is called without api_key argument (uses env var)
        mock_genai.Client.assert_called_once_with()
    
    def test_get_model_lazy_loads(self, gemini_service, mock_genai):
        """Test that _get_model returns genai client (deprecated pattern)."""
        model = gemini_service._get_model()
        # _get_model now just delegates to _get_genai
        mock_genai.Client.assert_called_once_with(api_key="test-api-key")
        
        # Second call returns cached model
        model2 = gemini_service._get_model()
        assert model is model2


class TestGenerateContent:
    """Test generate_content method with mocked responses."""
    
    @pytest.mark.asyncio
    async def test_generate_content_success(self, gemini_service, mock_genai):
        """Test successful content generation."""
        # Setup mock response for client.models.generate_content
        mock_response = MagicMock()
        mock_response.text = "Generated marketing content for Diwali campaign"
        
        # Configure the mock chain: Client() -> client.models.generate_content
        mock_client = mock_genai.Client.return_value
        mock_client.models.generate_content.return_value = mock_response
        
        result = await gemini_service.generate_content(
            prompt="Create a Diwali campaign for jewelry store",
            temperature=0.7,
            max_tokens=1000
        )
        
        assert result["text"] == "Generated marketing content for Diwali campaign"
        assert result["metadata"]["ai_generated"] is True
        assert result["metadata"]["model"] == "gemini-1.5-flash"
        assert result["metadata"]["labeled_per"] == "IN-IT-Rules-2026"
    
    @pytest.mark.asyncio
    async def test_generate_content_empty_response(self, gemini_service, mock_genai):
        """Test handling of empty response from API."""
        mock_response = MagicMock()
        mock_response.text = None
        
        mock_client = mock_genai.Client.return_value
        mock_client.models.generate_content.return_value = mock_response
        
        result = await gemini_service.generate_content("Test prompt")
        
        assert result["text"] == ""
        assert result["metadata"] == {}
    
    @pytest.mark.asyncio
    async def test_generate_content_retry_on_failure(self, gemini_service, mock_genai):
        """Test retry logic on API failure."""
        mock_client = mock_genai.Client.return_value
        # First two calls fail, third succeeds
        mock_client.models.generate_content.side_effect = [
            Exception("API Error 1"),
            Exception("API Error 2"),
            MagicMock(text="Success after retries")
        ]
        
        result = await gemini_service.generate_content("Test prompt")
        
        assert result["text"] == "Success after retries"
        assert mock_client.models.generate_content.call_count == 3
    
    @pytest.mark.asyncio
    async def test_generate_content_max_retries_exceeded(self, gemini_service, mock_genai):
        """Test that RuntimeError is raised after max retries."""
        mock_client = mock_genai.Client.return_value
        mock_client.models.generate_content.side_effect = Exception("Persistent API Error")
        
        with pytest.raises(RuntimeError) as exc_info:
            await gemini_service.generate_content("Test prompt")
        
        assert "Failed to generate content" in str(exc_info.value)
        assert mock_client.models.generate_content.call_count == 3  # Max retries


class TestStreamContent:
    """Test stream_content method for streaming generation."""
    
    @pytest.mark.asyncio
    async def test_stream_content_success(self, gemini_service, mock_genai):
        """Test successful streaming content generation."""
        # Create mock chunks for generate_content_stream
        chunks = [
            MagicMock(text="First chunk "),
            MagicMock(text="Second chunk "),
            MagicMock(text="Third chunk")
        ]
        
        mock_client = mock_genai.Client.return_value
        mock_client.models.generate_content_stream.return_value = iter(chunks)
        
        result_text = ""
        async for chunk in gemini_service.stream_content("Test prompt"):
            result_text += chunk
        
        assert result_text == "First chunk Second chunk Third chunk"
    
    @pytest.mark.asyncio
    async def test_stream_content_empty_chunks(self, gemini_service, mock_genai):
        """Test streaming with some empty chunks."""
        chunks = [
            MagicMock(text="Hello "),
            MagicMock(text=None),  # Empty chunk
            MagicMock(text="World")
        ]
        
        mock_client = mock_genai.Client.return_value
        mock_client.models.generate_content_stream.return_value = iter(chunks)
        
        result_text = ""
        async for chunk in gemini_service.stream_content("Test prompt"):
            result_text += chunk
        
        assert result_text == "Hello World"
    
    @pytest.mark.asyncio
    async def test_stream_content_failure(self, gemini_service, mock_genai):
        """Test error handling in streaming."""
        mock_client = mock_genai.Client.return_value
        mock_client.models.generate_content_stream.side_effect = Exception("Streaming failed")
        
        with pytest.raises(RuntimeError) as exc_info:
            async for _ in gemini_service.stream_content("Test prompt"):
                pass
        
        assert "Streaming failed" in str(exc_info.value)


class TestGenerateStructured:
    """Test generate_structured method for JSON output."""
    
    @pytest.mark.asyncio
    async def test_generate_structured_valid_json(self, gemini_service, mock_genai):
        """Test successful structured JSON generation."""
        json_response = '{"campaign_title": "Diwali Special", "target_audience": "Families"}'
        
        mock_response = MagicMock()
        mock_response.text = json_response
        
        mock_client = mock_genai.Client.return_value
        mock_client.models.generate_content.return_value = mock_response
        
        schema = {
            "type": "object",
            "properties": {
                "campaign_title": {"type": "string"},
                "target_audience": {"type": "string"}
            }
        }
        
        result = await gemini_service.generate_structured(
            prompt="Create campaign metadata",
            output_schema=schema
        )
        
        assert result["campaign_title"] == "Diwali Special"
        assert result["target_audience"] == "Families"
    
    @pytest.mark.asyncio
    async def test_generate_structured_strips_markdown(self, gemini_service, mock_genai):
        """Test that markdown code blocks are stripped from response."""
        mock_response = MagicMock()
        mock_response.text = '```json\n{"key": "value"}\n```'
        
        mock_client = mock_genai.Client.return_value
        mock_client.models.generate_content.return_value = mock_response
        
        result = await gemini_service.generate_structured(
            prompt="Test",
            output_schema={"type": "object"}
        )
        
        assert result["key"] == "value"
    
    @pytest.mark.asyncio
    async def test_generate_structured_invalid_json(self, gemini_service, mock_genai):
        """Test error handling for invalid JSON response."""
        mock_response = MagicMock()
        mock_response.text = "Not valid JSON"
        
        mock_client = mock_genai.Client.return_value
        mock_client.models.generate_content.return_value = mock_response
        
        with pytest.raises(RuntimeError) as exc_info:
            await gemini_service.generate_structured(
                prompt="Test",
                output_schema={"type": "object"}
            )
        
        assert "Invalid JSON response" in str(exc_info.value)


class TestSingleton:
    """Test get_gemini_service singleton behavior."""
    
    def test_singleton_returns_same_instance(self):
        """Test that singleton returns the same instance."""
        import backend.domain.ai.llm as llm_module
        
        # Reset singleton
        llm_module._gemini_service = None
        
        service1 = get_gemini_service()
        service2 = get_gemini_service()
        
        assert service1 is service2
    
    def test_new_instance_with_api_key(self):
        """Test that providing API key creates new instance."""
        import backend.domain.ai.llm as llm_module
        
        # Reset singleton
        llm_module._gemini_service = None
        
        service1 = get_gemini_service()
        service2 = get_gemini_service(api_key="new-key")
        
        assert service1 is not service2
        assert service2.api_key == "new-key"
    
    def teardown_method(self):
        """Reset singleton after each test."""
        import backend.domain.ai.llm as llm_module
        llm_module._gemini_service = None


class TestCacheIntegration:
    """Test caching decorator integration."""
    
    @pytest.mark.asyncio
    async def test_cache_decorator_applied(self, gemini_service, mock_genai):
        """Test that @cache_ai_call decorator is applied to generate_content."""
        # The decorator should wrap the method
        assert hasattr(gemini_service.generate_content, '__wrapped__')
    
    @pytest.mark.asyncio  
    async def test_different_params_different_cache_keys(self, gemini_service, mock_genai):
        """Test that different parameters generate different cache keys."""
        mock_response = MagicMock()
        mock_response.text = "Response"
        
        mock_client = mock_genai.Client.return_value
        mock_client.models.generate_content.return_value = mock_response
        
        # Two calls with different parameters
        await gemini_service.generate_content("Prompt 1", temperature=0.5)
        await gemini_service.generate_content("Prompt 1", temperature=0.7)
        
        # Both should be called (different cache keys)
        assert mock_client.models.generate_content.call_count == 2
