"""Tests for embeddings.py (backend/domain/ai/vector_store/embeddings.py).

Embedding services for vector search tests.
"""
import pytest
from unittest.mock import MagicMock, patch

from backend.domain.ai.vector_store.embeddings import (
    GeminiEmbeddingService,
)


@pytest.mark.unit
@patch('backend.domain.ai.vector_store.embeddings.get_settings')
def test_gemini_embedding_service_init(mock_get_settings):
    """Test GeminiEmbeddingService initialization."""
    mock_settings = MagicMock()
    mock_settings.gemini_embedding_model = "text-embedding-004"
    mock_settings.embedding_batch_size = 100
    mock_get_settings.return_value = mock_settings
    
    service = GeminiEmbeddingService()
    
    assert service.model == "text-embedding-004"
    assert service.batch_size == 100
    assert service._genai is None  # Lazy loaded


@pytest.mark.unit
@patch('backend.domain.ai.vector_store.embeddings.get_settings')
def test_gemini_embedding_service_init_custom_model(mock_get_settings):
    """Test GeminiEmbeddingService with custom model."""
    mock_settings = MagicMock()
    mock_settings.gemini_embedding_model = "text-embedding-004"
    mock_settings.embedding_batch_size = 50
    mock_get_settings.return_value = mock_settings
    
    service = GeminiEmbeddingService(model="custom-model")
    
    assert service.model == "custom-model"


@pytest.mark.unit
@patch('backend.domain.ai.vector_store.embeddings.get_settings')
def test_gemini_get_genai_lazy_load(mock_get_settings):
    """Test lazy loading of genai module."""
    mock_settings = MagicMock()
    mock_settings.google_api_key = "test-api-key"
    mock_get_settings.return_value = mock_settings
    
    service = GeminiEmbeddingService()
    
    # Initially None
    assert service._genai is None
    
    # After calling _get_genai
    with patch.dict('sys.modules', {'google.generativeai': MagicMock(), 'google.genai': MagicMock()}):
        genai = service._get_genai()
        
    # Should be set after first call
    assert service._genai is not None


@pytest.mark.unit
@patch('backend.domain.ai.vector_store.embeddings.get_settings')
def test_gemini_check_availability_no_api_key(mock_get_settings):
    """Test availability check when no API key."""
    mock_settings = MagicMock()
    mock_settings.google_api_key = None
    mock_get_settings.return_value = mock_settings
    
    service = GeminiEmbeddingService()
    
    available = service._check_availability()
    
    assert available is False


@pytest.mark.unit
@patch('backend.domain.ai.vector_store.embeddings.get_settings')
@patch('backend.domain.ai.vector_store.embeddings.logger')
def test_gemini_get_genai_import_error(mock_logger, mock_get_settings):
    """Test handling of ImportError for google.generativeai."""
    mock_settings = MagicMock()
    mock_get_settings.return_value = mock_settings
    
    service = GeminiEmbeddingService()
    
    # Simulate import error by mocking the import to raise
    with patch('builtins.__import__', side_effect=ImportError("No module named 'google'")):
        genai = service._get_genai()
        
    assert genai is False
