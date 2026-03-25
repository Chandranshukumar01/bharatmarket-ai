"""Deep tests for Vector Store Factory (2026 Agentic AI Edition)."""

import pytest
import os
import sys
from unittest.mock import patch, MagicMock
from backend.services.vector_store.factory import get_vector_store
from backend.services.vector_store.memory_store import MemoryVectorStore
from backend.services.vector_store.chroma_store import ChromaVectorStore

class TestVectorFactory:
    def setup_method(self):
        get_vector_store.cache_clear()

    def test_explicit_memory(self, monkeypatch):
        monkeypatch.setenv("VECTOR_STORE_TYPE", "memory")
        store = get_vector_store()
        assert isinstance(store, MemoryVectorStore)

    def test_explicit_chroma_success(self, monkeypatch):
        monkeypatch.setenv("VECTOR_STORE_TYPE", "chroma")
        with patch("backend.services.vector_store.chroma_store.ChromaVectorStore", spec=ChromaVectorStore) as mock_chroma:
            store = get_vector_store()
            assert store is not None
            mock_chroma.assert_called_once()

    def test_auto_linux_3_12_uses_chroma(self, monkeypatch):
        monkeypatch.setenv("VECTOR_STORE_TYPE", "auto")
        with patch("sys.platform", "linux"):
            with patch("sys.version_info", (3, 12, 10)):
                with patch("backend.services.vector_store.chroma_store.ChromaVectorStore", spec=ChromaVectorStore) as mock_chroma:
                    store = get_vector_store()
                    assert store is not None
                    mock_chroma.assert_called_once()

    def test_factory_chroma_to_memory_failover(self, monkeypatch):
        monkeypatch.setenv("VECTOR_STORE_TYPE", "auto")
        with patch("backend.services.vector_store.chroma_store.ChromaVectorStore", side_effect=Exception("Down")):
            store = get_vector_store()
            assert isinstance(store, MemoryVectorStore)

    def test_explicit_chroma_init_failure(self, monkeypatch):
        """Test explicit chroma with init failure falls back to memory."""
        monkeypatch.setenv("VECTOR_STORE_TYPE", "chroma")
        with patch("backend.services.vector_store.chroma_store.ChromaVectorStore", side_effect=RuntimeError("Chroma init failed")):
            store = get_vector_store()
            assert isinstance(store, MemoryVectorStore)

    def test_auto_detect_exception_fallback(self, monkeypatch):
        """Test auto-detect with exception falls back to memory."""
        monkeypatch.setenv("VECTOR_STORE_TYPE", "auto")
        with patch("sys.platform", "linux"):
            with patch("sys.version_info", (3, 12, 10)):
                with patch("backend.services.vector_store.chroma_store.ChromaVectorStore", side_effect=Exception("Auto detect fail")):
                    store = get_vector_store()
                    assert isinstance(store, MemoryVectorStore)

    def test_lru_cache_same_instance(self):
        get_vector_store.cache_clear()
        s1 = get_vector_store()
        s2 = get_vector_store()
        assert s1 is s2
