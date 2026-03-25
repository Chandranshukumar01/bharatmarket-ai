"""Deep behavioral tests for RAG Chroma Service.

Coverage Goal: 90%+ for rag_chroma.py
"""

import pytest
from unittest.mock import patch, MagicMock
from typing import Dict, Any, List

from backend.services.rag_chroma import (
    index_campaign_examples,
    query_similar_campaigns,
)
from backend.services.vector_store.base import VectorDocument


# =============================================================================
# Test index_campaign_examples
# =============================================================================

def test_index_campaign_examples_success():
    """Test index_campaign_examples with valid examples (Lines 10-25)."""
    mock_store = MagicMock()
    mock_store.add_documents.return_value = 3
    
    with patch("backend.services.rag_chroma.get_vector_store", return_value=mock_store):
        examples = [
            {"id": "1", "text": "Diwali sale in Jaipur", "metadata": {"city": "jaipur"}},
            {"id": "2", "content": "Holi offers in Delhi", "metadata": {"city": "delhi"}},
            {"id": "3", "text": "Eid celebration Mumbai", "metadata": {"city": "mumbai"}},
        ]
        
        result = index_campaign_examples(examples)
        
        assert result == 3
        mock_store.add_documents.assert_called_once()
        
        # Verify VectorDocuments were created
        call_args = mock_store.add_documents.call_args[0][0]
        assert len(call_args) == 3
        assert all(isinstance(doc, VectorDocument) for doc in call_args)


def test_index_campaign_examples_empty():
    """Test index_campaign_examples with empty list."""
    mock_store = MagicMock()
    mock_store.add_documents.return_value = 0
    
    with patch("backend.services.rag_chroma.get_vector_store", return_value=mock_store):
        result = index_campaign_examples([])
        
        assert result == 0
        mock_store.add_documents.assert_called_once()


def test_index_campaign_examples_missing_text():
    """Test index_campaign_examples skips examples without text (Lines 17-18)."""
    mock_store = MagicMock()
    mock_store.add_documents.return_value = 1
    
    with patch("backend.services.rag_chroma.get_vector_store", return_value=mock_store):
        examples = [
            {"id": "1", "text": "Valid text"},
            {"id": "2", "metadata": {}},  # Missing text and content
            {"id": "3"},  # Missing text field entirely
        ]
        
        result = index_campaign_examples(examples)
        
        # Only 1 valid example
        call_args = mock_store.add_documents.call_args[0][0]
        assert len(call_args) == 1
        assert call_args[0].text == "Valid text"


def test_index_campaign_examples_with_content():
    """Test index_campaign_examples uses 'content' field (Lines 16)."""
    mock_store = MagicMock()
    mock_store.add_documents.return_value = 1
    
    with patch("backend.services.rag_chroma.get_vector_store", return_value=mock_store):
        examples = [
            {"id": "1", "content": "Content field text"},
        ]
        
        result = index_campaign_examples(examples)
        
        call_args = mock_store.add_documents.call_args[0][0]
        assert call_args[0].text == "Content field text"


def test_index_campaign_examples_text_priority():
    """Test index_campaign_examples prioritizes 'text' over 'content'."""
    mock_store = MagicMock()
    mock_store.add_documents.return_value = 1
    
    with patch("backend.services.rag_chroma.get_vector_store", return_value=mock_store):
        examples = [
            {"id": "1", "text": "Text field", "content": "Content field"},
        ]
        
        result = index_campaign_examples(examples)
        
        call_args = mock_store.add_documents.call_args[0][0]
        # Should use 'text' field
        assert call_args[0].text == "Text field"


def test_index_campaign_examples_empty_metadata():
    """Test index_campaign_examples with empty metadata."""
    mock_store = MagicMock()
    mock_store.add_documents.return_value = 1
    
    with patch("backend.services.rag_chroma.get_vector_store", return_value=mock_store):
        examples = [
            {"id": "1", "text": "Test", "metadata": {}},
        ]
        
        result = index_campaign_examples(examples)
        
        call_args = mock_store.add_documents.call_args[0][0]
        assert call_args[0].metadata == {}


# =============================================================================
# Test query_similar_campaigns
# =============================================================================

def test_query_similar_campaigns_success():
    """Test query_similar_campaigns (Lines 28-44)."""
    mock_doc1 = MagicMock()
    mock_doc1.text = "Diwali sale"
    mock_doc1.metadata = {"city": "jaipur", "festival": "diwali"}
    mock_doc1.distance = 0.1
    
    mock_doc2 = MagicMock()
    mock_doc2.text = "Holi offers"
    mock_doc2.metadata = {"city": "delhi", "festival": "holi"}
    mock_doc2.distance = 0.2
    
    mock_store = MagicMock()
    mock_store.query.return_value = [mock_doc1, mock_doc2]
    
    with patch("backend.services.rag_chroma.get_vector_store", return_value=mock_store):
        result = query_similar_campaigns(
            query_text="Festival sale in Jaipur",
            filters={"city": "jaipur"},
            n_results=2
        )
        
        assert len(result) == 2
        assert result[0]["text"] == "Diwali sale"
        assert result[0]["metadata"] == {"city": "jaipur", "festival": "diwali"}
        assert result[0]["distance"] == 0.1
        
        # Verify store was called
        mock_store.query.assert_called_once_with("Festival sale in Jaipur", 2, {"city": "jaipur"})


def test_query_similar_campaigns_no_filters():
    """Test query_similar_campaigns without filters."""
    mock_doc = MagicMock()
    mock_doc.text = "Test campaign"
    mock_doc.metadata = {}
    mock_doc.distance = 0.0
    
    mock_store = MagicMock()
    mock_store.query.return_value = [mock_doc]
    
    with patch("backend.services.rag_chroma.get_vector_store", return_value=mock_store):
        result = query_similar_campaigns(
            query_text="Test query",
            n_results=3
        )
        
        assert len(result) == 1
        mock_store.query.assert_called_once_with("Test query", 3, None)


def test_query_similar_campaigns_empty_results():
    """Test query_similar_campaigns with no results."""
    mock_store = MagicMock()
    mock_store.query.return_value = []
    
    with patch("backend.services.rag_chroma.get_vector_store", return_value=mock_store):
        result = query_similar_campaigns(
            query_text="Nonexistent query",
            n_results=3
        )
        
        assert result == []


def test_query_similar_campaigns_default_n_results():
    """Test query_similar_campaigns uses default n_results (Lines 32)."""
    mock_store = MagicMock()
    mock_store.query.return_value = []
    
    with patch("backend.services.rag_chroma.get_vector_store", return_value=mock_store):
        result = query_similar_campaigns(query_text="Test")
        
        # Should use default n_results=3
        mock_store.query.assert_called_once_with("Test", 3, None)
