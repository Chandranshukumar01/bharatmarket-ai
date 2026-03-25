"""Targeted coverage for gemini_service.py."""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from backend.services.gemini_service import GeminiService, get_gemini_service


class TestGeminiServiceCoverage:

    @pytest.mark.asyncio
    async def test_generate_content_success(self):
        service = GeminiService(api_key="test_key")
        
        # Mock the model and its generate_content method
        mock_model = MagicMock()
        mock_response = MagicMock()
        mock_response.text = "generated text"
        mock_model.generate_content.return_value = mock_response
        
        with patch.object(service, '_get_model', return_value=mock_model):
            result = await service.generate_content("test prompt")
            assert result["text"] == "generated text"
            assert mock_model.generate_content.called

    @pytest.mark.asyncio
    async def test_generate_content_retry_success(self):
        service = GeminiService(api_key="test_key")
        mock_model = MagicMock()
        mock_response = MagicMock()
        mock_response.text = "success"
        
        # Fail once, then succeed
        mock_model.generate_content.side_effect = [Exception("error"), mock_response]
        
        with patch.object(service, '_get_model', return_value=mock_model), \
             patch("asyncio.sleep", return_value=None):
            result = await service.generate_content("test")
            assert result["text"] == "success"
            assert mock_model.generate_content.call_count == 2

    @pytest.mark.asyncio
    async def test_generate_structured_success(self):
        service = GeminiService()
        
        with patch.object(service, 'generate_content', new_callable=AsyncMock) as mock_gen:
            mock_gen.return_value = {"text": '{"key": "value"}', "metadata": {}}
            schema = {"type": "object", "properties": {"key": {"type": "string"}}}
            
            result = await service.generate_structured("prompt", schema)
            assert result == {"key": "value"}

    @pytest.mark.asyncio
    async def test_stream_content_success(self):
        service = GeminiService()
        mock_model = MagicMock()
        
        # Mock streaming response
        mock_chunk1 = MagicMock()
        mock_chunk1.text = "part1 "
        mock_chunk2 = MagicMock()
        mock_chunk2.text = "part2"
        mock_model.generate_content.return_value = [mock_chunk1, mock_chunk2]
        
        with patch.object(service, '_get_model', return_value=mock_model):
            chunks = []
            async for chunk in service.stream_content("prompt"):
                chunks.append(chunk)
            
            assert chunks == ["part1 ", "part2"]

    def test_get_gemini_service_singleton(self):
        s1 = get_gemini_service()
        s2 = get_gemini_service()
        assert s1 is s2
        
    def test_get_gemini_service_with_key(self):
        s1 = get_gemini_service(api_key="new_key")
        assert s1.api_key == "new_key"
