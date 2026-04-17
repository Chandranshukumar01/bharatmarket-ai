"""Elite tests for gemini_service - Industrial-grade coverage."""

import pytest

import builtins
from unittest.mock import MagicMock, patch, AsyncMock


@pytest.mark.unit
class TestGeminiService:
    """Elite tests for Gemini service."""
    
    @pytest.mark.unit
    @pytest.mark.timeout(5)
    def test_gemini_llm_service_initialization(self):
        """Test Gemini LLM service initialization."""
        from backend.domain.ai.llm import GeminiService
        
        service = GeminiService(api_key="test_key", model="gemini-1.5-flash")
        
        assert service is not None
        assert service.api_key == "test_key"
        assert service.model_name == "gemini-1.5-flash"
        assert service._model is None  # Lazy loaded
        assert service._genai is None  # Lazy loaded
    
    @pytest.mark.unit
    def test_gemini_service_default_initialization(self):
        """Test Gemini service initialization with defaults."""
        from backend.domain.ai.llm import GeminiService
        
        service = GeminiService()
        
        assert service.api_key is None
        assert service.model_name == "gemini-1.5-flash"
    
    @pytest.mark.unit
    def test_gemini_service_lazy_loading(self):
        """Test lazy loading of genai and client."""
        from backend.domain.ai.llm import GeminiService
        
        service = GeminiService(api_key="test_key")
        
        # Initially None (lazy loaded)
        assert service._genai is None
        
        mock_genai = MagicMock(name="mock_genai")
        mock_client = MagicMock(name="mock_client")
        mock_genai.Client.return_value = mock_client
        
        original_import = builtins.__import__
        def mock_import(name, *args, **kwargs):
            if name == 'google.genai' or name == 'google':
                mock_google = MagicMock(name="google_pkg")
                mock_google.genai = mock_genai
                return mock_google
            return original_import(name, *args, **kwargs)

        with patch('builtins.__import__', side_effect=mock_import):
            # Trigger lazy loading
            client = service._get_genai()
            
            assert client is mock_client
            assert service._genai is mock_client
    
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_gemini_service_generate_content(self):
        """Test async content generation."""
        from backend.domain.ai.llm import GeminiService
        
        service = GeminiService(api_key="test_key")
        
        mock_response = MagicMock()
        mock_response.text = "Generated content"
        
        mock_client = MagicMock()
        mock_client.models.generate_content.return_value = mock_response
        
        with patch.object(service, '_get_genai', return_value=mock_client):
            with patch('asyncio.to_thread', return_value=mock_response):
                result = await service.generate_content("Test prompt")
                
                assert result["text"] == "Generated content"
    
    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_gemini_service_generate_with_parameters(self):
        """Test content generation with custom parameters."""
        from backend.domain.ai.llm import GeminiService
        
        service = GeminiService(api_key="test_key")
        
        mock_response = MagicMock()
        mock_response.text = "Custom generated content"
        
        mock_client = MagicMock()
        mock_client.models.generate_content.return_value = mock_response
        
        with patch.object(service, '_get_genai', return_value=mock_client):
            with patch('asyncio.to_thread', return_value=mock_response):
                result = await service.generate_content(
                    "Test prompt",
                    temperature=0.7,
                    max_tokens=100
                )
                
                assert result["text"] == "Custom generated content"
