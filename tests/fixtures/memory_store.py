"""Fixture for memory store test isolation.

Prevents state leakage between memory store tests.
"""
import pytest
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

from backend.domain.ai.vector_store.memory_store import MemoryVectorStore
from backend.domain.ai.vector_store.base import VectorDocument


@pytest.fixture
def isolated_memory_store():
    """Create an isolated memory store with mocked persistence."""
    with tempfile.NamedTemporaryFile(suffix='.json', delete=False) as tmp:
        tmp_path = tmp.name
    
    # Create store with unique temp path
    store = MemoryVectorStore(persist_path=tmp_path)
    
    # Clear any loaded data from previous runs
    store.clear()
    
    yield store
    
    # Cleanup
    store.clear()
    if Path(tmp_path).exists():
        Path(tmp_path).unlink()


@pytest.fixture
def mock_embedding_service():
    """Mock embedding service to prevent real API calls."""
    with patch('backend.domain.ai.vector_store.memory_store.get_embedding_service') as mock:
        mock_service = MagicMock()
        mock_service.embed_documents_sync.return_value = [
            [0.1, 0.2, 0.3, 0.4],  # 4-dimensional embeddings
            [0.4, 0.5, 0.6, 0.7],
        ]
        mock_service.embed_query_sync.return_value = [0.1, 0.2, 0.3, 0.4]
        mock.return_value = mock_service
        yield mock_service
