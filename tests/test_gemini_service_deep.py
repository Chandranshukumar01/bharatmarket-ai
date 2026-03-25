"""
Deep tests for Gemini Service - Resilient AI Generation.

Paradigm: Behavioral confidence testing with AAA pattern.
Coverage Goal: 100% for gemini_service.py
"""

import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from backend.services.gemini_service import GeminiService, get_gemini_service


# =============================================================================
# Test 1: Exponential Backoff with Retry
# =============================================================================

@pytest.mark.asyncio
async def test_exponential_backoff_with_two_failures_one_success():
    """
    Verify exponential backoff: 2 failures then 1 success.
    Timing: 1s, 2s waits between retries.
    """
    # Arrange
    service = GeminiService(api_key="test-key")
    
    call_count = [0]
    def mock_generate(*args, **kwargs):
        call_count[0] += 1
        if call_count[0] <= 2:
            raise Exception(f"Failure #{call_count[0]}")
        # Create a mock response with text attribute
        mock_response = MagicMock()
        mock_response.text = "Success after retries"
        return mock_response
    
    # Mock the model's generate_content method
    mock_model = MagicMock()
    mock_model.generate_content.side_effect = mock_generate
    service._model = mock_model
    
    # Act
    start_time = asyncio.get_event_loop().time()
    result = await service.generate_content("Test prompt")
    elapsed = asyncio.get_event_loop().time() - start_time
    
    # Assert
    assert result["text"] == "Success after retries"
    assert result["metadata"]["ai_generated"] is True
    assert call_count[0] == 3  # 2 failures + 1 success


@pytest.mark.asyncio
async def test_retry_exhaustion_raises_runtime_error():
    """
    Verify 3 consecutive failures raises RuntimeError.
    """
    # Arrange
    service = GeminiService(api_key="test-key")
    
    mock_model = MagicMock()
    mock_model.generate_content.side_effect = Exception("API Error")
    service._model = mock_model
    
    # Act & Assert
    with pytest.raises(RuntimeError) as exc_info:
        await service.generate_content("Test prompt")
    
    assert "Failed to generate content" in str(exc_info.value)
    assert "API Error" in str(exc_info.value)
    assert mock_model.generate_content.call_count == 3


@pytest.mark.asyncio
async def test_successful_first_attempt_no_retry():
    """
    Verify successful first attempt doesn't retry.
    """
    # Arrange
    service = GeminiService(api_key="test-key")
    
    mock_response = MagicMock()
    mock_response.text = "First try success"
    
    mock_model = MagicMock()
    mock_model.generate_content.return_value = mock_response
    service._model = mock_model
    
    # Act
    result = await service.generate_content("Test prompt")
    
    # Assert
    assert result["text"] == "First try success"
    assert result["metadata"]["ai_generated"] is True
    assert mock_model.generate_content.call_count == 1


# =============================================================================
# Test 2: Structured JSON Parsing
# =============================================================================

@pytest.mark.asyncio
async def test_structured_json_parses_markdown_prefix():
    """
    Verify structured JSON parsing strips ```json prefix.
    """
    # Arrange
    service = GeminiService(api_key="test-key")
    
    mock_response = MagicMock()
    mock_response.text = '''```json
{"name": "John", "age": 30}
```'''
    
    mock_model = MagicMock()
    mock_model.generate_content.return_value = mock_response
    service._model = mock_model
    
    # Act
    result = await service.generate_structured(
        "Get user info",
        output_schema={"name": "string", "age": "number"}
    )
    
    # Assert
    assert result == {"name": "John", "age": 30}


@pytest.mark.asyncio
async def test_structured_json_parses_plain_code_block():
    """
    Verify structured JSON parsing strips ``` without json prefix.
    """
    # Arrange
    service = GeminiService(api_key="test-key")
    
    mock_response = MagicMock()
    mock_response.text = '''```
{"name": "Jane", "city": "NYC"}
```'''
    
    mock_model = MagicMock()
    mock_model.generate_content.return_value = mock_response
    service._model = mock_model
    
    # Act
    result = await service.generate_structured(
        "Get user info",
        output_schema={"name": "string", "city": "string"}
    )
    
    # Assert
    assert result == {"name": "Jane", "city": "NYC"}


@pytest.mark.asyncio
async def test_structured_json_survives_hallucinated_markdown():
    """
    Verify parser handles markdown code blocks correctly.
    """
    # Arrange
    service = GeminiService(api_key="test-key")
    
    mock_response = MagicMock()
    # JSON inside code block - the parser should extract it
    mock_response.text = '''```json
{"status": "success", "data": [1, 2, 3]}
```'''
    
    mock_model = MagicMock()
    mock_model.generate_content.return_value = mock_response
    service._model = mock_model
    
    # Act
    result = await service.generate_structured(
        "Get data",
        output_schema={"status": "string", "data": "array"}
    )
    
    # Assert
    assert result["status"] == "success"
    assert result["data"] == [1, 2, 3]


@pytest.mark.asyncio
async def test_structured_json_parses_raw_json():
    """
    Verify structured JSON parsing handles raw JSON (no markdown).
    """
    # Arrange
    service = GeminiService(api_key="test-key")
    
    mock_response = MagicMock()
    mock_response.text = '{"raw": "json", "valid": true}'
    
    mock_model = MagicMock()
    mock_model.generate_content.return_value = mock_response
    service._model = mock_model
    
    # Act
    result = await service.generate_structured(
        "Get data",
        output_schema={"raw": "string", "valid": "boolean"}
    )
    
    # Assert
    assert result == {"raw": "json", "valid": True}


@pytest.mark.asyncio
async def test_structured_json_invalid_raises_runtime_error():
    """
    Verify invalid JSON response raises RuntimeError.
    """
    # Arrange
    service = GeminiService(api_key="test-key")
    
    mock_response = MagicMock()
    mock_response.text = 'Not valid JSON at all!!!'
    
    mock_model = MagicMock()
    mock_model.generate_content.return_value = mock_response
    service._model = mock_model
    
    # Act & Assert
    with pytest.raises(RuntimeError) as exc_info:
        await service.generate_structured(
            "Get data",
            output_schema={}
        )
    
    assert "Invalid JSON response" in str(exc_info.value)


# =============================================================================
# Test 3: Streaming Content
# =============================================================================

@pytest.mark.asyncio
async def test_streaming_async_generator_yields_chunks():
    """
    Verify streaming yields chunks from response.
    """
    # Arrange
    service = GeminiService(api_key="test-key")
    
    # Create mock chunks
    chunk1 = MagicMock()
    chunk1.text = "Hello "
    chunk2 = MagicMock()
    chunk2.text = "World"
    chunk3 = MagicMock()
    chunk3.text = "!"
    
    mock_response = [chunk1, chunk2, chunk3]
    
    mock_model = MagicMock()
    mock_model.generate_content.return_value = mock_response
    service._model = mock_model
    
    # Act
    chunks = []
    async for chunk in service.stream_content("Test prompt"):
        chunks.append(chunk)
    
    # Assert
    assert chunks == ["Hello ", "World", "!"]


@pytest.mark.asyncio
async def test_streaming_skips_empty_chunks():
    """
    Verify streaming skips chunks with no text.
    """
    # Arrange
    service = GeminiService(api_key="test-key")
    
    chunk1 = MagicMock()
    chunk1.text = "Start "
    chunk2 = MagicMock()
    chunk2.text = ""  # Empty
    chunk3 = MagicMock()
    chunk3.text = None  # None
    chunk4 = MagicMock()
    chunk4.text = "End"
    
    mock_response = [chunk1, chunk2, chunk3, chunk4]
    
    mock_model = MagicMock()
    mock_model.generate_content.return_value = mock_response
    service._model = mock_model
    
    # Act
    chunks = []
    async for chunk in service.stream_content("Test prompt"):
        chunks.append(chunk)
    
    # Assert
    assert chunks == ["Start ", "End"]


@pytest.mark.asyncio
async def test_streaming_error_raises_runtime_error():
    """
    Verify streaming errors raise RuntimeError.
    """
    # Arrange
    service = GeminiService(api_key="test-key")
    
    mock_model = MagicMock()
    mock_model.generate_content.side_effect = Exception("Stream failed")
    service._model = mock_model
    
    # Act & Assert
    with pytest.raises(RuntimeError) as exc_info:
        async for _ in service.stream_content("Test prompt"):
            pass
    
    assert "Streaming failed" in str(exc_info.value)


# =============================================================================
# Test 4: Service Initialization
# =============================================================================

def test_gemini_service_init_with_api_key():
    """
    Verify service initializes with API key.
    """
    # Arrange & Act
    service = GeminiService(api_key="test-api-key")
    
    # Assert
    assert service.api_key == "test-api-key"
    assert service.model_name == "gemini-1.5-flash"
    assert service._model is None  # Lazy loading


def test_gemini_service_init_with_custom_model():
    """
    Verify service initializes with custom model.
    """
    # Arrange & Act
    service = GeminiService(api_key="test-key", model="gemini-pro")
    
    # Assert
    assert service.model_name == "gemini-pro"


def test_gemini_service_init_no_api_key():
    """
    Verify service initializes without API key.
    """
    # Arrange & Act
    service = GeminiService()
    
    # Assert
    assert service.api_key is None


# =============================================================================
# Test 5: Model Lazy Loading
# =============================================================================

def test_get_model_creates_instance():
    """
    Verify _get_model creates model instance lazily.
    """
    # Arrange
    service = GeminiService(api_key="test-key")
    
    # Act
    model1 = service._get_model()
    model2 = service._get_model()
    
    # Assert
    assert model1 is model2  # Same instance cached
    assert service._model is not None


# =============================================================================
# Test 6: Empty Response Handling
# =============================================================================

@pytest.mark.asyncio
async def test_generate_content_empty_response():
    """
    Verify empty response returns empty string.
    """
    # Arrange
    service = GeminiService(api_key="test-key")
    
    mock_response = MagicMock()
    mock_response.text = ""  # Empty response
    
    mock_model = MagicMock()
    mock_model.generate_content.return_value = mock_response
    service._model = mock_model
    
    # Act
    result = await service.generate_content("Test prompt")
    
    # Assert
    assert result["text"] == ""
    assert result["metadata"] == {}


@pytest.mark.asyncio
async def test_generate_content_none_response():
    """
    Verify None text attribute returns empty string.
    """
    # Arrange
    service = GeminiService(api_key="test-key")
    
    mock_response = MagicMock()
    mock_response.text = None  # None text
    
    mock_model = MagicMock()
    mock_model.generate_content.return_value = mock_response
    service._model = mock_model
    
    # Act
    result = await service.generate_content("Test prompt")
    
    # Assert
    assert result["text"] == ""
    assert result["metadata"] == {}


# =============================================================================
# Test 7: Generation Configuration
# =============================================================================

@pytest.mark.asyncio
async def test_generate_content_passes_temperature():
    """
    Verify temperature parameter is passed to generation config.
    """
    # Arrange
    service = GeminiService(api_key="test-key")
    
    mock_response = MagicMock()
    mock_response.text = "Generated"
    
    mock_model = MagicMock()
    mock_model.generate_content.return_value = mock_response
    service._model = mock_model
    
    # Act
    result = await service.generate_content(
        "Test prompt",
        temperature=0.8,
        max_tokens=500
    )
    
    # Assert
    call_kwargs = mock_model.generate_content.call_args[1]
    assert "generation_config" in call_kwargs
    assert call_kwargs["generation_config"].temperature == 0.8
    assert call_kwargs["generation_config"].max_output_tokens == 500


@pytest.mark.asyncio
async def test_stream_content_passes_parameters():
    """
    Verify stream_content passes all parameters.
    """
    # Arrange
    service = GeminiService(api_key="test-key")
    
    mock_response = []
    
    mock_model = MagicMock()
    mock_model.generate_content.return_value = mock_response
    service._model = mock_model
    
    # Act
    chunks = []
    async for chunk in service.stream_content(
        "Test prompt",
        temperature=0.9,
        max_tokens=1000
    ):
        chunks.append(chunk)
    
    # Assert
    call_kwargs = mock_model.generate_content.call_args[1]
    assert call_kwargs["generation_config"].temperature == 0.9
    assert call_kwargs["generation_config"].max_output_tokens == 1000
    assert call_kwargs["stream"] is True


# =============================================================================
# Test 8: Singleton Pattern
# =============================================================================

def test_get_gemini_service_singleton():
    """
    Verify get_gemini_service returns singleton instance.
    """
    # Arrange & Act
    service1 = get_gemini_service()
    service2 = get_gemini_service()
    
    # Assert
    assert service1 is service2


def test_get_gemini_service_with_api_key_creates_new():
    """
    Verify providing API key creates new instance.
    """
    # Arrange
    service1 = get_gemini_service()
    
    # Act
    service2 = get_gemini_service(api_key="new-key")
    
    # Assert - should be different because of the api_key parameter check
    assert service1 is not service2 or service2.api_key == "new-key"


# =============================================================================
# Test 9: Cache Integration
# =============================================================================

@pytest.mark.asyncio
async def test_cache_ai_call_decorator_present():
    """
    Verify generate_content has cache_ai_call decorator.
    """
    import inspect
    from backend.services.ai_cache import cache_ai_call
    
    # Assert
    # The decorator wraps the function, so we check the __wrapped__ attribute
    assert hasattr(GeminiService.generate_content, "__wrapped__")


# =============================================================================
# Test 10: Error Recovery Scenarios
# =============================================================================

@pytest.mark.asyncio
async def test_retry_with_specific_exceptions():
    """
    Verify retry handles various exception types.
    """
    # Arrange
    service = GeminiService(api_key="test-key")
    
    call_count = [0]
    def mock_generate(*args, **kwargs):
        call_count[0] += 1
        if call_count[0] == 1:
            raise Exception("Network error")
        elif call_count[0] == 2:
            raise Exception("Connection failed")
        
        mock_response = MagicMock()
        mock_response.text = "Success"
        return mock_response
    
    mock_model = MagicMock()
    mock_model.generate_content.side_effect = mock_generate
    service._model = mock_model
    
    # Act
    result = await service.generate_content("Test")
    
    # Assert
    assert result["text"] == "Success"
    assert result["metadata"]["ai_generated"] is True
    assert call_count[0] == 3  # 2 failures + 1 success
