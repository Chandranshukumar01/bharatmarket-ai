"""Unit tests for Gemini Service."""

import pytest
import asyncio
from unittest.mock import patch, MagicMock, AsyncMock

from apps.backend.services.gemini_service import GeminiService, get_gemini_service


@pytest.fixture
def mock_genai():
    with patch("backend.services.gemini_service.genai") as mock:
        yield mock


@pytest.mark.asyncio
async def test_generate_content_success(mock_genai):
    """Test successful generation with caching disabled/mocked out."""
    # We patch AI cache to just pass through
    with patch("backend.services.gemini_service.cache_ai_call", lambda **kw: lambda f: f):
        from backend.services.gemini_service import GeminiService
        service = GeminiService(api_key="fake-key")
        
        # Setup mock model and response
        mock_model = MagicMock()
        mock_response = MagicMock()
        mock_response.text = "Generated text!"
        mock_model.generate_content.return_value = mock_response
        mock_genai.GenerativeModel.return_value = mock_model
        
        result = await service.generate_content("hello")
        assert result["text"] == "Generated text!"
        
        mock_model.generate_content.assert_called_once()
        args, kwargs = mock_model.generate_content.call_args
        assert args[0] == "hello"


@pytest.mark.asyncio
async def test_generate_content_empty_response(mock_genai):
    """Test logic when Gemini returns an empty response."""
    with patch("backend.services.gemini_service.cache_ai_call", lambda **kw: lambda f: f):
        from backend.services.gemini_service import GeminiService
        service = GeminiService(api_key="fake-key")
        
        mock_model = MagicMock()
        mock_response = MagicMock()
        mock_response.text = "" # empty
        mock_model.generate_content.return_value = mock_response
        mock_genai.GenerativeModel.return_value = mock_model
        
        result = await service.generate_content("hello")
        assert result["text"] == ""


@pytest.mark.asyncio
async def test_generate_content_retries_and_fails(mock_genai):
    """Test that it retries and eventually raises RuntimeError on persistent errors."""
    from backend.services.gemini_service import GeminiService
    service = GeminiService()
    
    with patch("backend.services.gemini_service.asyncio.sleep", new_callable=AsyncMock) as mock_sleep, \
         patch("backend.services.gemini_service.asyncio.to_thread") as mock_thread, \
         patch("backend.services.ai_cache.intelligent_cache.get", new_callable=AsyncMock, return_value=None), \
         patch("backend.services.ai_cache.intelligent_cache.set", new_callable=AsyncMock):
        
        # mock_thread handles the actual generation call inside the service
        # to_thread returns an awaitable, so we make it return an exception when awaited
        async def raise_error(*args, **kwargs):
            raise Exception("API Down")
            
        mock_thread.side_effect = raise_error
        
        with pytest.raises(RuntimeError) as exc_info:
            await service.generate_content("hello")
            
        assert "API Down" in str(exc_info.value)
        assert mock_thread.call_count == 3


@pytest.mark.asyncio
async def test_stream_content(mock_genai):
    """Test the streaming generator logic."""
    service = GeminiService()
    
    mock_model = MagicMock()
    mock_response = MagicMock()
    
    # Creating a mock iterable response with chunks
    chunk1, chunk2 = MagicMock(), MagicMock()
    chunk1.text = "Part"
    chunk2.text = " 2"
    mock_response.__iter__.return_value = [chunk1, chunk2]
    
    mock_model.generate_content.return_value = mock_response
    mock_genai.GenerativeModel.return_value = mock_model
    
    # We must collect the async generator
    results = []
    async for chunk in service.stream_content("hello"):
        results.append(chunk)
        
    assert results == ["Part", " 2"]


@pytest.mark.asyncio
async def test_stream_content_failure(mock_genai):
    """Test streaming raising RuntimeError on exception."""
    service = GeminiService()
    
    mock_model = MagicMock()
    mock_model.generate_content.side_effect = Exception("Stream error")
    mock_genai.GenerativeModel.return_value = mock_model
    
    with pytest.raises(RuntimeError) as exc:
        async for chunk in service.stream_content("hello"):
            pass
            
    assert "Streaming failed" in str(exc.value)


@pytest.mark.asyncio
async def test_generate_structured_success():
    """Test JSON structured output parsing cleanup."""
    with patch("backend.services.gemini_service.GeminiService.generate_content") as mock_generate:
        service = GeminiService()
        
        schema = {"type": "object"}
        # Return a markdown-wrapped JSON string within the expected dict structure
        mock_generate.return_value = {
            "text": "```json\n{\"test\": 123}\n```",
            "metadata": {}
        }
        
        result = await service.generate_structured("prompt", schema)
        assert result == {"test": 123}


@pytest.mark.asyncio
async def test_generate_structured_invalid_json():
    """Test JSON structured output parsing failing on bad JSON."""
    with patch("backend.services.gemini_service.GeminiService.generate_content") as mock_generate:
        service = GeminiService()
        
        schema = {"type": "object"}
        mock_generate.return_value = {
            "text": "Not JSON format at all",
            "metadata": {}
        }
        
        with pytest.raises(RuntimeError) as exc:
            await service.generate_structured("prompt", schema)
            
        assert "Invalid JSON response" in str(exc.value)


def test_get_gemini_service_singleton():
    """Test the singleton getter."""
    s1 = get_gemini_service("key1")
    s2 = get_gemini_service()
    
    assert s1 is s2
    
    s3 = get_gemini_service("key2")
    # providing key forces recreate or reassignment based on logic
    assert s3 is not s2
    assert s3.api_key == "key2"
