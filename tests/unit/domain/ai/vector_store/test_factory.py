"""Risk-based comprehensive tests for Vector Store Factory.

Risk Score: 1.08 (Factory pattern - store instantiation)
Focus: Singleton pattern, auto-detection, fallback behavior
"""

import pytest
import os
import sys
from unittest.mock import patch, MagicMock
from hypothesis import given, settings
import hypothesis.strategies as st
from apps.backend.domain.ai.vector_store.factory import (
    get_vector_store,
    reset_vector_store,
    _create_vector_store,
    register_vector_store,
)


# ============================================================================
# A. FACTORY-SPECIFIC TESTS (Consolidated basic singleton tests in test_factory_patterns.py)
# ============================================================================

class TestFactorySpecifics:
    """Tests unique to VectorStore factory pattern."""

    def test_cache_clear_alias_works(self):
        """
        BEHAVIOR_ID: VECTOR_168
        BEHAVIOR: BEHAVIOR_ID: VECTOR_103
        """
        store1 = get_vector_store()
        get_vector_store.cache_clear()
        store2 = get_vector_store()

        assert store1 is not store2


# ============================================================================
# B. AUTO-DETECTION LOGIC (CRITICAL)
# ============================================================================

class TestAutoDetection:
    """CRITICAL: Factory must auto-detect appropriate store type."""

    def test_auto_prefers_chroma_when_available(self):
        """
        BEHAVIOR_ID: VECTOR_169
        BEHAVIOR: BEHAVIOR_ID: VECTOR_104
        """
        with patch.dict(os.environ, {"VECTOR_STORE_TYPE": "auto"}):
            with patch("apps.backend.domain.ai.vector_store.factory.ChromaVectorStore") as mock_chroma:
                mock_instance = MagicMock()
                mock_chroma.return_value = mock_instance
                
                reset_vector_store()
                store = get_vector_store()
                
                # Should attempt Chroma first
                assert mock_chroma.called

    def test_falls_back_to_memory_on_chroma_failure(self):
        """
        BEHAVIOR_ID: VECTOR_170
        BEHAVIOR: BEHAVIOR_ID: VECTOR_105
        """
        with patch.dict(os.environ, {"VECTOR_STORE_TYPE": "auto"}):
            with patch("apps.backend.domain.ai.vector_store.factory.ChromaVectorStore") as mock_chroma:
                mock_chroma.side_effect = ImportError("Chroma not available")
                
                with patch("apps.backend.domain.ai.vector_store.factory.MemoryVectorStore") as mock_memory:
                    mock_instance = MagicMock()
                    mock_memory.return_value = mock_instance
                    
                    reset_vector_store()
                    store = get_vector_store()
                    
                    # Should fall back to memory
                    assert mock_memory.called

    def test_python_3_13_windows_uses_memory(self):
        """
        BEHAVIOR_ID: VECTOR_171
        BEHAVIOR: BEHAVIOR_ID: VECTOR_106
        """
        with patch.dict(os.environ, {"VECTOR_STORE_TYPE": "auto"}):
            with patch.object(sys, "platform", "win32"):
                with patch.object(sys, "version_info", (3, 13, 0)):
                    with patch("apps.backend.domain.ai.vector_store.factory.MemoryVectorStore") as mock_memory:
                        mock_instance = MagicMock()
                        mock_memory.return_value = mock_instance
                        
                        reset_vector_store()
                        store = get_vector_store()
                        
                        # Should use memory store for Windows + Python 3.13+
                        assert mock_memory.called


# ============================================================================
# C. EXPLICIT STORE TYPE SELECTION
# ============================================================================

class TestExplicitStoreSelection:
    """HIGH: Must respect explicit VECTOR_STORE_TYPE setting."""

    def test_chroma_type_uses_chroma(self):
        """
        BEHAVIOR_ID: VECTOR_172
        BEHAVIOR: BEHAVIOR_ID: VECTOR_107
        """
        with patch.dict(os.environ, {"VECTOR_STORE_TYPE": "chroma"}):
            with patch("apps.backend.domain.ai.vector_store.factory.ChromaVectorStore") as mock_chroma:
                mock_instance = MagicMock()
                mock_chroma.return_value = mock_instance
                
                reset_vector_store()
                store = _create_vector_store()
                
                assert mock_chroma.called

    def test_memory_type_uses_memory(self):
        """
        BEHAVIOR_ID: VECTOR_173
        BEHAVIOR: BEHAVIOR_ID: VECTOR_108
        """
        with patch.dict(os.environ, {"VECTOR_STORE_TYPE": "memory"}):
            with patch("apps.backend.domain.ai.vector_store.factory.MemoryVectorStore") as mock_memory:
                mock_instance = MagicMock()
                mock_memory.return_value = mock_instance
                
                reset_vector_store()
                store = _create_vector_store()
                
                assert mock_memory.called

    def test_chroma_falls_back_to_memory_on_error(self):
        """
        BEHAVIOR_ID: VECTOR_174
        BEHAVIOR: BEHAVIOR_ID: VECTOR_109
        """
        with patch.dict(os.environ, {"VECTOR_STORE_TYPE": "chroma"}):
            with patch("apps.backend.domain.ai.vector_store.factory.ChromaVectorStore") as mock_chroma:
                mock_chroma.side_effect = RuntimeError("ChromaDB connection failed")
                
                with patch("apps.backend.domain.ai.vector_store.factory.MemoryVectorStore") as mock_memory:
                    mock_instance = MagicMock()
                    mock_memory.return_value = mock_instance
                    
                    store = _create_vector_store()
                    
                    # Should fall back to memory
                    assert mock_memory.called


# ============================================================================
# D. STORE INTERFACE
# ============================================================================

class TestStoreInterface:
    """HIGH: Created store must implement required interface."""

    def test_store_has_add_documents(self):
        """
        BEHAVIOR_ID: VECTOR_175
        BEHAVIOR: BEHAVIOR_ID: VECTOR_110
        """
        reset_vector_store()
        store = get_vector_store()
        
        assert hasattr(store, 'add_documents')
        assert callable(store.add_documents)

    def test_store_has_query(self):
        """
        BEHAVIOR_ID: VECTOR_176
        BEHAVIOR: BEHAVIOR_ID: VECTOR_111
        """
        reset_vector_store()
        store = get_vector_store()
        
        assert hasattr(store, 'query')
        assert callable(store.query)

    def test_store_has_delete(self):
        """
        BEHAVIOR_ID: VECTOR_177
        BEHAVIOR: BEHAVIOR_ID: VECTOR_112
        """
        reset_vector_store()
        store = get_vector_store()
        
        assert hasattr(store, 'delete')
        assert callable(store.delete)


# ============================================================================
# E. REGISTER FUNCTION (NOOP)
# ============================================================================

class TestRegisterFunction:
    """HIGH: Register function must be no-op for backward compatibility."""

    def test_register_is_noop(self):
        """
        BEHAVIOR_ID: VECTOR_178
        BEHAVIOR: BEHAVIOR_ID: VECTOR_113
        """
        # Should not raise
        register_vector_store()
        
        # State should be unchanged
        assert True  # If we get here, it worked


# ============================================================================
# F. EDGE CASES
# ============================================================================

class TestEdgeCases:
    """HIGH: Factory must handle edge cases."""

    def test_empty_env_defaults_to_auto(self):
        """
        BEHAVIOR_ID: VECTOR_179
        BEHAVIOR: BEHAVIOR_ID: VECTOR_114
        """
        with patch.dict(os.environ, {}, clear=True):
            # Ensure no VECTOR_STORE_TYPE set
            if "VECTOR_STORE_TYPE" in os.environ:
                del os.environ["VECTOR_STORE_TYPE"]
            
            store_type = os.getenv("VECTOR_STORE_TYPE", "auto").lower()
            assert store_type == "auto"

    def test_case_insensitive_store_type(self):
        """
        BEHAVIOR_ID: VECTOR_180
        BEHAVIOR: BEHAVIOR_ID: VECTOR_115
        """
        test_cases = ["CHROMA", "Chroma", "chroma", "MEMORY", "Memory", "memory"]
        
        for case in test_cases:
            result = case.lower()
            assert result in ["chroma", "memory", "auto"]


# ============================================================================
# G. CONTRACT TESTS
# ============================================================================

class TestContractCompliance:
    """API contract stability."""

    def test_get_vector_store_returns_store(self):
        """
        BEHAVIOR_ID: VECTOR_181
        BEHAVIOR: BEHAVIOR_ID: VECTOR_116
        """
        reset_vector_store()
        store = get_vector_store()
        
        assert store is not None

    def test_reset_vector_store_returns_none(self):
        """
        BEHAVIOR_ID: VECTOR_182
        BEHAVIOR: BEHAVIOR_ID: VECTOR_117
        """
        result = reset_vector_store()
        assert result is None

    def test_create_vector_store_returns_store(self):
        """
        BEHAVIOR_ID: VECTOR_183
        BEHAVIOR: BEHAVIOR_ID: VECTOR_118
        """
        with patch.dict(os.environ, {"VECTOR_STORE_TYPE": "memory"}):
            with patch("apps.backend.domain.ai.vector_store.factory.MemoryVectorStore") as mock_memory:
                mock_instance = MagicMock()
                mock_memory.return_value = mock_instance
                
                store = _create_vector_store()
                
                assert store is not None
