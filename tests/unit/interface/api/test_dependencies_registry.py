"""
Unit Tests: API Dependencies - Registry & Singleton Management

B-004 Coverage: Dependency injection registry and singleton lifecycle
"""

import pytest
from unittest.mock import Mock

from apps.backend.api.dependencies import (
    register_reset,
    reset_singletons,
    _RESET_REGISTRY,
)


class TestRegisterReset:
    """Test the reset registry system."""

    def test_register_reset_adds_function(self):
        """
        BEHAVIOR_ID: INT_API_204
        BEHAVIOR: BEHAVIOR_ID: INT_API_132
        """
        # Clear registry first
        _RESET_REGISTRY.clear()
        
        def local_reset_fn():
            """Local test reset function."""
            pass
        
        register_reset(local_reset_fn)
        
        assert local_reset_fn in _RESET_REGISTRY
        
        # Cleanup
        _RESET_REGISTRY.remove(local_reset_fn)

    def test_register_reset_multiple_functions(self):
        """
        BEHAVIOR_ID: INT_API_205
        BEHAVIOR: BEHAVIOR_ID: INT_API_133
        """
        # Clear registry
        _RESET_REGISTRY.clear()
        
        def reset_fn_one():
            """First test reset function."""
            pass
        
        def reset_fn_two():
            """Second test reset function."""
            pass
        
        register_reset(reset_fn_one)
        register_reset(reset_fn_two)
        
        assert len(_RESET_REGISTRY) == 2
        assert reset_fn_one in _RESET_REGISTRY
        assert reset_fn_two in _RESET_REGISTRY
        
        # Cleanup
        _RESET_REGISTRY.clear()


class TestResetSingletons:
    """Test the singleton reset orchestration."""

    def test_reset_singletons_calls_registered_functions(self):
        """
        BEHAVIOR_ID: INT_API_206
        BEHAVIOR: BEHAVIOR_ID: INT_API_134
        """
        # Clear registry
        _RESET_REGISTRY.clear()
        
        mock_reset = Mock()
        register_reset(mock_reset)
        
        reset_singletons()
        
        # Verify mock was called
        assert mock_reset.call_count == 1, "Reset function should be called once"
        
        # Cleanup
        _RESET_REGISTRY.clear()

    def test_reset_singletons_handles_reset_failures(self):
        """
        BEHAVIOR_ID: INT_API_207
        BEHAVIOR: BEHAVIOR_ID: INT_API_135
        """
        # Clear registry
        _RESET_REGISTRY.clear()
        
        failing_reset = Mock(side_effect=Exception("Reset failed"))
        successful_reset = Mock()
        
        register_reset(failing_reset)
        register_reset(successful_reset)
        
        # Should not raise exception
        reset_singletons()
        
        # Both should be called
        assert failing_reset.call_count == 1, "Failing reset should be called once"
        assert successful_reset.call_count == 1, "Successful reset should be called once"
        
        # Cleanup
        _RESET_REGISTRY.clear()

    def test_reset_singletons_clears_analytics_store(self):
        """
        BEHAVIOR_ID: INT_API_208
        BEHAVIOR: BEHAVIOR_ID: INT_API_136
        """
        from apps.backend.api.routes import analytics as analytics_route
        analytics_route._analytics_store = Mock()
        
        reset_singletons()
        
        assert analytics_route._analytics_store is None

    def test_reset_singletons_clears_auto_optimizer(self):
        """
        BEHAVIOR_ID: INT_API_209
        BEHAVIOR: BEHAVIOR_ID: INT_API_137
        """
        from apps.backend.domain.analytics import auto_optimizer
        auto_optimizer._auto_optimizer = Mock()
        
        reset_singletons()
        
        assert auto_optimizer._auto_optimizer is None
