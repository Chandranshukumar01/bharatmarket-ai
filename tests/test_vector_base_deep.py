"""Deep tests for Vector Store Base (2026 Agentic AI Edition)."""

import pytest
from backend.services.vector_store.base import VectorDocument, VectorStore

class TestVectorBase:
    """Verification for base dataclasses and protocols."""

    def test_vector_document_creation(self):
        """Core: Dataclass initialization."""
        doc = VectorDocument(
            id="1", 
            text="hello", 
            metadata={"a": 1}, 
            embedding=[0.1], 
            distance=0.5
        )
        assert doc.id == "1"
        assert doc.text == "hello"
        assert doc.metadata["a"] == 1
        assert doc.embedding == [0.1]
        assert doc.distance == 0.5

    def test_vector_document_optional_fields(self):
        """Core: Optional fields behavior."""
        doc = VectorDocument(id="2", text="world")
        assert doc.metadata == {}
        assert doc.embedding is None
        assert doc.distance is None

    def test_vector_store_protocol(self):
        """Core: Verify VectorStore is a Protocol (interface)."""
        # VectorStore is a Protocol, so it should not be instantiated
        with pytest.raises(TypeError):
            VectorStore()
