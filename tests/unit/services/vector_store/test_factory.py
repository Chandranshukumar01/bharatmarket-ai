"""Tests for vector store factory — singleton, auto-detection, fallback."""

import os
import pytest
from unittest.mock import MagicMock, patch


@pytest.mark.unit
class TestVectorStoreFactory:
    """Tests for vector store factory functions."""

    @pytest.fixture(autouse=True)
    def reset_singleton(self):
        """Reset the module-level singleton before each test."""
        import apps.backend.domain.ai.vector_store.factory as factory_mod

        factory_mod._vector_store_instance = None
        yield
        factory_mod._vector_store_instance = None

    @pytest.mark.unit
    def test_get_vector_store_creates_instance(self):
        """Test get_vector_store calls _create_vector_store on first call."""
        import apps.backend.domain.ai.vector_store.factory as factory_mod

        mock_store = MagicMock()
        with patch.object(
            factory_mod, "_create_vector_store", return_value=mock_store
        ) as mock_create:
            store = factory_mod.get_vector_store()
            assert store is mock_store
            mock_create.assert_called_once()

    @pytest.mark.unit
    def test_get_vector_store_singleton_factory(self):
        """Test that repeated calls return the same instance."""
        import apps.backend.domain.ai.vector_store.factory as factory_mod

        mock_store = MagicMock()
        with patch.object(
            factory_mod, "_create_vector_store", return_value=mock_store
        ) as mock_create:
            store1 = factory_mod.get_vector_store()
            store2 = factory_mod.get_vector_store()
            assert store1 is store2
            mock_create.assert_called_once()

    @pytest.mark.unit
    def test_memory_type(self):
        """Test VECTOR_STORE_TYPE=memory creates MemoryVectorStore."""
        import apps.backend.domain.ai.vector_store.factory as factory_mod

        mock_store = MagicMock()
        with patch.dict(os.environ, {"VECTOR_STORE_TYPE": "memory"}):
            with patch.object(
                factory_mod, "MemoryVectorStore", return_value=mock_store
            ) as mock_cls:
                store = factory_mod._create_vector_store()
                assert store is mock_store
                mock_cls.assert_called_once()

    @pytest.mark.unit
    def test_chroma_type_fallback(self):
        """Test VECTOR_STORE_TYPE=chroma falls back to memory on failure."""
        import apps.backend.domain.ai.vector_store.factory as factory_mod

        mock_store = MagicMock()
        with patch.dict(os.environ, {"VECTOR_STORE_TYPE": "chroma"}):
            # Make the lazy import of ChromaVectorStore fail
            with patch.dict(
                "sys.modules",
                {"apps.backend.domain.ai.vector_store.chroma_store": None},
            ):
                with patch.object(
                    factory_mod, "MemoryVectorStore", return_value=mock_store
                ):
                    store = factory_mod._create_vector_store()
                    assert store is mock_store

    @pytest.mark.unit
    def test_auto_falls_back_to_memory(self):
        """Test auto type falls back to MemoryVectorStore when Chroma unavailable."""
        import apps.backend.domain.ai.vector_store.factory as factory_mod

        mock_store = MagicMock()
        with patch.dict(os.environ, {"VECTOR_STORE_TYPE": "auto"}):
            with patch.dict(
                "sys.modules",
                {"apps.backend.domain.ai.vector_store.chroma_store": None},
            ):
                with patch.object(
                    factory_mod, "MemoryVectorStore", return_value=mock_store
                ):
                    store = factory_mod._create_vector_store()
                    assert store is mock_store

    @pytest.mark.unit
    def test_reset_vector_store(self):
        """Test resetting vector store singleton."""
        import apps.backend.domain.ai.vector_store.factory as factory_mod

        mock_store1 = MagicMock()
        mock_store2 = MagicMock()

        with patch.object(
            factory_mod, "_create_vector_store", side_effect=[mock_store1, mock_store2]
        ):
            s1 = factory_mod.get_vector_store()
            assert s1 is mock_store1

            factory_mod.reset_vector_store()

            s2 = factory_mod.get_vector_store()
            assert s2 is mock_store2
            assert s1 is not s2

    @pytest.mark.unit
    def test_cache_clear_calls_reset(self):
        """Test cache_clear compatibility shim."""
        import apps.backend.domain.ai.vector_store.factory as factory_mod

        mock_store1 = MagicMock()
        mock_store2 = MagicMock()

        with patch.object(
            factory_mod, "_create_vector_store", side_effect=[mock_store1, mock_store2]
        ):
            s1 = factory_mod.get_vector_store()
            factory_mod.get_vector_store.cache_clear()
            s2 = factory_mod.get_vector_store()
            assert s1 is not s2

    @pytest.mark.unit
    def test_factory_logging_on_reset(self):
        """Test factory logs on reset."""
        import apps.backend.domain.ai.vector_store.factory as factory_mod

        with patch.object(factory_mod, "logger") as mock_logger:
            factory_mod.reset_vector_store()
            mock_logger.debug.assert_called_with("Vector store singleton reset")
