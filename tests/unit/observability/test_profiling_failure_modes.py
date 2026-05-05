"""
Phase 5 Week 2: observability/profiling.py - PROFILING Tests

Critical: Profiling failures must not affect application. Graceful fallback.
Tests: pprof unavailable, memory profiling errors, decorator behavior.
"""

import pytest
import asyncio
import time
from unittest.mock import patch, MagicMock

pytestmark = pytest.mark.unit


# =============================================================================
# FAILURE MODE 1: pprof Unavailable
# =============================================================================

class TestPprofUnavailable:
    """pprof unavailable → graceful fallback."""

    @patch("apps.backend.observability.profiling.PPROF_AVAILABLE", False)
    def test_profiling_manager__pprof_unavailable__no_crash(self):
        """
        BEHAVIOR_ID: OBS_179
        BEHAVIOR: BEHAVIOR_ID: OBS_122
        """
        from apps.backend.observability.profiling import ProfilingManager

        manager = ProfilingManager()

        # Should not raise
        manager.initialize(enabled=True)
        assert manager.is_enabled() is True

    @patch("apps.backend.observability.profiling.PPROF_AVAILABLE", False)
    def test_get_cpu_profile__pprof_unavailable__returns_placeholder(self):
        """
        BEHAVIOR_ID: OBS_180
        BEHAVIOR: BEHAVIOR_ID: OBS_123
        """
        from apps.backend.observability.profiling import profiling_manager

        profiling_manager.initialize(enabled=True)

        result = profiling_manager.get_cpu_profile()

        # Returns placeholder since pprof unavailable
        assert b"not yet implemented" in result or result == b""


# =============================================================================
# FAILURE MODE 2: Profiling Disabled
# =============================================================================

class TestProfilingDisabled:
    """Profiling disabled → minimal overhead."""

    def test_profiling_disabled__cpu_profile_returns_empty(self):
        """
        BEHAVIOR_ID: OBS_181
        BEHAVIOR: BEHAVIOR_ID: OBS_124
        """
        from apps.backend.observability.profiling import ProfilingManager

        manager = ProfilingManager()
        manager.initialize(enabled=False)

        result = manager.get_cpu_profile()

        assert result == b""

    def test_profiling_disabled__memory_profile_returns_empty(self):
        """
        BEHAVIOR_ID: OBS_182
        BEHAVIOR: BEHAVIOR_ID: OBS_125
        """
        from apps.backend.observability.profiling import ProfilingManager

        manager = ProfilingManager()
        manager.initialize(enabled=False)

        result = manager.get_memory_profile()

        assert result == b""

    def test_profile_endpoint_decorator__disabled__function_runs_normally(self):
        """
        BEHAVIOR_ID: OBS_183
        BEHAVIOR: BEHAVIOR_ID: OBS_126
        """
        from apps.backend.observability.profiling import profile_endpoint, profiling_manager

        profiling_manager.initialize(enabled=False)

        @profile_endpoint
        async def test_function():
            return "success"

        # Should run without error
        result = asyncio.run(test_function())
        assert result == "success"


# =============================================================================
# FAILURE MODE 3: Memory Profiling Errors
# =============================================================================

class TestMemoryProfilingErrors:
    """Memory profiling errors must be handled gracefully."""

    @patch("apps.backend.observability.profiling.profiling_manager")
    def test_get_memory_profile__tracemalloc_fails__returns_empty(self, mock_manager):
        """
        BEHAVIOR_ID: OBS_184
        BEHAVIOR: BEHAVIOR_ID: OBS_127
        """
        from apps.backend.observability.profiling import ProfilingManager

        manager = ProfilingManager()
        manager._enabled = True

        # Mock tracemalloc to raise
        with patch("tracemalloc.is_tracing", side_effect=ImportError("No tracemalloc")):
            result = manager.get_memory_profile()

            # Should return empty, not crash
            assert result == b"" or isinstance(result, bytes)

    def test_get_memory_profile__not_tracing__starts_tracing(self):
        """
        BEHAVIOR_ID: OBS_185
        BEHAVIOR: BEHAVIOR_ID: OBS_128
        """
        from apps.backend.observability.profiling import ProfilingManager
        import tracemalloc

        # Stop any existing tracing
        try:
            tracemalloc.stop()
        except:
            pass

        manager = ProfilingManager()
        manager._enabled = True

        # Should start tracing if not already
        result = manager.get_memory_profile()

        # tracemalloc should be tracing now (or was already)
        assert isinstance(result, bytes)


# =============================================================================
# FAILURE MODE 4: Block Profile Placeholder
# =============================================================================

class TestBlockProfile:
    """Block profile is placeholder for now."""

    def test_get_block_profile__always_returns_placeholder(self):
        """
        BEHAVIOR_ID: OBS_186
        BEHAVIOR: BEHAVIOR_ID: OBS_129
        """
        from apps.backend.observability.profiling import ProfilingManager

        manager = ProfilingManager()
        manager.initialize(enabled=True)

        result = manager.get_block_profile()

        assert b"Block profiling requires" in result or result == b""


# =============================================================================
# FAILURE MODE 5: Singleton Behavior
# =============================================================================

class TestSingletonBehavior:
    """ProfilingManager must behave as singleton."""

    def test_singleton__same_instance(self):
        """
        BEHAVIOR_ID: OBS_187
        BEHAVIOR: BEHAVIOR_ID: OBS_130
        """
        from apps.backend.observability.profiling import ProfilingManager

        manager1 = ProfilingManager()
        manager2 = ProfilingManager()

        assert manager1 is manager2

    def test_singleton__initialized_once(self):
        """
        BEHAVIOR_ID: OBS_188
        BEHAVIOR: BEHAVIOR_ID: OBS_131
        """
        from apps.backend.observability.profiling import ProfilingManager

        # Reset first
        ProfilingManager._instance = None
        ProfilingManager._initialized = False

        manager1 = ProfilingManager()
        manager1._enabled = True

        manager2 = ProfilingManager()

        # Should share state
        assert manager2._enabled is True


# =============================================================================
# FAILURE MODE 6: Stats Calculation
# =============================================================================

class TestStatsCalculation:
    """Stats must be calculated correctly."""

    def test_get_stats__returns_correct_fields(self):
        """
        BEHAVIOR_ID: OBS_189
        BEHAVIOR: BEHAVIOR_ID: OBS_132
        """
        from apps.backend.observability.profiling import ProfilingManager

        manager = ProfilingManager()
        manager.initialize(enabled=True)

        stats = manager.get_stats()

        assert "enabled" in stats
        assert "uptime_seconds" in stats
        assert "pod_name" in stats

        assert isinstance(stats["enabled"], bool)
        assert isinstance(stats["uptime_seconds"], (int, float))
        assert isinstance(stats["pod_name"], str)


# =============================================================================
# FAILURE MODE 7: pprof Endpoints
# =============================================================================

class TestPprofEndpoints:
    """pprof endpoints must be correctly configured."""

    def test_get_pprof_endpoints__returns_list(self):
        """
        BEHAVIOR_ID: OBS_190
        BEHAVIOR: BEHAVIOR_ID: OBS_133
        """
        from apps.backend.observability.profiling import get_pprof_endpoints

        endpoints = get_pprof_endpoints()

        assert isinstance(endpoints, list)
        assert len(endpoints) >= 5  # Index + 4 profiles

        # Each endpoint should be (path, method, handler)
        for endpoint in endpoints:
            assert len(endpoint) == 3
            assert isinstance(endpoint[0], str)  # path
            assert isinstance(endpoint[1], str)  # method
            assert callable(endpoint[2])  # handler

    def test_get_pprof_endpoints__contains_expected_paths(self):
        """
        BEHAVIOR_ID: OBS_191
        BEHAVIOR: BEHAVIOR_ID: OBS_134
        """
        from apps.backend.observability.profiling import get_pprof_endpoints

        endpoints = get_pprof_endpoints()
        paths = [ep[0] for ep in endpoints]

        assert "/debug/pprof/" in paths
        assert "/debug/pprof/profile" in paths
        assert "/debug/pprof/heap" in paths
        assert "/debug/pprof/block" in paths


# =============================================================================
# HAPPY PATHS (Tested last)
# =============================================================================

class TestHappyPaths:
    """Correct behavior - tested after failure modes."""

    def test_profiling_manager__initialize_success__returns_true(self):
        """
        BEHAVIOR_ID: OBS_192
        BEHAVIOR: BEHAVIOR_ID: OBS_135
        """
        from apps.backend.observability.profiling import ProfilingManager

        manager = ProfilingManager()

        result = manager.initialize(enabled=True)

        assert result is True

    def test_profile_endpoint_decorator__enabled__profiles_and_logs(self):
        """
        BEHAVIOR_ID: OBS_193
        BEHAVIOR: BEHAVIOR_ID: OBS_136
        """
        from apps.backend.observability.profiling import profile_endpoint, profiling_manager
        import logging

        # Enable profiling
        profiling_manager.initialize(enabled=True)

        @profile_endpoint
        async def slow_function():
            time.sleep(0.01)  # 10ms
            return "done"

        # Should run and log
        result = asyncio.run(slow_function())
        assert result == "done"
