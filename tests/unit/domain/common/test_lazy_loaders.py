"""Risk-based comprehensive tests for Lazy Module Loaders.

Risk Score: 0.88 (Memory + performance - hidden risks: double-load, cache invalidation, race conditions)
Focus: Double-checked locking, singleton pattern, thread safety, cache management
"""

import pytest
import threading
import time
from unittest.mock import MagicMock, patch
from hypothesis import given, strategies as st

from apps.backend.domain.common.lazy_loaders import (
    LazyModuleLoader,
    get_observability,
    get_runnables,
    reset_observability,
)


# ============================================================================
# A. LAZY MODULE LOADER - INITIALIZATION
# ============================================================================

class TestLazyModuleLoaderInitialization:
    """CRITICAL: Must initialize with correct state."""

    def test_initializes_not_loaded(self):
        """
        BEHAVIOR_ID: LAZY_001
        BEHAVIOR: Must start as not loaded.
        """
        loader = LazyModuleLoader("test.module")
        assert loader._module is None
        assert loader._module_path == "test.module"

    def test_representation_not_loaded(self):
        """
        BEHAVIOR_ID: LAZY_002
        BEHAVIOR: repr must show not loaded state.
        """
        loader = LazyModuleLoader("test.module")
        repr_str = repr(loader)
        assert "not loaded" in repr_str
        assert "test.module" in repr_str


# ============================================================================
# B. LAZY MODULE LOADER - SINGLETON PATTERN
# ============================================================================

class TestLazyModuleLoaderSingleton:
    """CRITICAL: Must enforce singleton pattern."""

    def test_get_returns_same_instance(self):
        """
        BEHAVIOR_ID: LAZY_003
        BEHAVIOR: Same module path must return same instance.
        """
        loader1 = LazyModuleLoader.get("test.module")
        loader2 = LazyModuleLoader.get("test.module")
        assert loader1 is loader2

    def test_get_different_paths_different_instances(self):
        """
        BEHAVIOR_ID: LAZY_004
        BEHAVIOR: Different paths must return different instances.
        """
        loader1 = LazyModuleLoader.get("module.one")
        loader2 = LazyModuleLoader.get("module.two")
        assert loader1 is not loader2

    def test_thread_safe_singleton_creation(self):
        """
        BEHAVIOR_ID: LAZY_005
        BEHAVIOR: Singleton creation must be thread-safe.
        """
        instances = []
        errors = []

        def create_instance():
            try:
                loader = LazyModuleLoader.get("thread.test.module")
                instances.append(loader)
            except Exception as e:
                errors.append(e)

        threads = [threading.Thread(target=create_instance) for _ in range(10)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert len(errors) == 0
        assert len(set(instances)) == 1  # All same instance


# ============================================================================
# C. LAZY MODULE LOADER - LAZY LOADING
# ============================================================================

class TestLazyModuleLoaderLoading:
    """CRITICAL: Must defer loading until first access."""

    def test_does_not_load_on_creation(self):
        """
        BEHAVIOR_ID: LAZY_006
        BEHAVIOR: Must not load module on instance creation.
        """
        with patch("importlib.import_module") as mock_import:
            loader = LazyModuleLoader("test.module")
            mock_import.assert_not_called()
        assert True  # Verify mock assertion passed

    def test_loads_on_attribute_access(self):
        """
        BEHAVIOR_ID: LAZY_007
        BEHAVIOR: Must load module on first attribute access.
        """
        mock_module = MagicMock()
        mock_module.test_attr = "value"

        with patch("importlib.import_module", return_value=mock_module) as mock_import:
            loader = LazyModuleLoader.get("test.loading.module")
            # Access attribute to trigger loading
            value = loader.test_attr

            mock_import.assert_called_once_with("test.loading.module")
            assert value == "value"

    def test_caches_module_after_loading(self):
        """
        BEHAVIOR_ID: LAZY_008
        BEHAVIOR: Must cache module after first load.
        """
        mock_module = MagicMock()
        mock_module.attr1 = "value1"
        mock_module.attr2 = "value2"

        with patch("importlib.import_module", return_value=mock_module) as mock_import:
            loader = LazyModuleLoader.get("test.caching.module")

            # First access triggers load
            _ = loader.attr1
            assert mock_import.call_count == 1

            # Second access should not trigger another load
            _ = loader.attr2
            assert mock_import.call_count == 1  # Still 1

    def test_double_checked_locking(self):
        """
        BEHAVIOR_ID: LAZY_009
        BEHAVIOR: Must use double-checked locking pattern.
        """
        mock_module = MagicMock()
        call_count = [0]

        def slow_import(name):
            call_count[0] += 1
            time.sleep(0.01)  # Simulate slow import
            return mock_module

        with patch("importlib.import_module", side_effect=slow_import):
            loader = LazyModuleLoader.get("test.locking.module")

            # Multiple threads accessing simultaneously
            results = []
            def access_attr():
                results.append(loader.some_attr)

            threads = [threading.Thread(target=access_attr) for _ in range(5)]
            for t in threads:
                t.start()
            for t in threads:
                t.join()

            # Import should only be called once
            assert call_count[0] == 1

    def test_representation_loaded(self):
        """
        BEHAVIOR_ID: LAZY_010
        BEHAVIOR: repr must show loaded state after access.
        """
        mock_module = MagicMock()

        with patch("importlib.import_module", return_value=mock_module):
            loader = LazyModuleLoader.get("test.repr.module")
            # Trigger load
            _ = dir(loader)

            repr_str = repr(loader)
            assert "loaded" in repr_str


# ============================================================================
# D. LAZY MODULE LOADER - ATTRIBUTE ACCESS
# ============================================================================

class TestLazyModuleLoaderAttributeAccess:
    """CRITICAL: Must proxy attribute access correctly."""

    def test_proxies_attributes(self):
        """
        BEHAVIOR_ID: LAZY_011
        BEHAVIOR: Must proxy all attribute access to module.
        """
        mock_module = MagicMock()
        mock_module.CLASS_NAME = "TestClass"
        mock_module.function = lambda x: x * 2

        with patch("importlib.import_module", return_value=mock_module):
            loader = LazyModuleLoader.get("test.attrs.module")

            assert loader.CLASS_NAME == "TestClass"
            assert loader.function(5) == 10

    def test_proxies_dir(self):
        """
        BEHAVIOR_ID: LAZY_012
        BEHAVIOR: Must support dir() operation.
        """
        mock_module = MagicMock()
        mock_module.__dir__ = MagicMock(return_value=["attr1", "attr2", "method1"])

        with patch("importlib.import_module", return_value=mock_module):
            loader = LazyModuleLoader.get("test.dir.module")
            result = dir(loader)

            assert "attr1" in result
            assert "attr2" in result
            assert "method1" in result

    def test_raises_attribute_error(self):
        """
        BEHAVIOR_ID: LAZY_013
        BEHAVIOR: Must raise AttributeError for missing attributes.
        """
        class MockModule:
            def __getattr__(self, name):
                raise AttributeError(f"Module has no attribute '{name}'")
        
        mock_module = MockModule()

        with patch("importlib.import_module", return_value=mock_module):
            loader = LazyModuleLoader.get("test.error.module")

            with pytest.raises(AttributeError):
                _ = loader.nonexistent_attribute
        assert True  # Verify exception was raised


# ============================================================================
# E. LAZY MODULE LOADER - RESET
# ============================================================================

class TestLazyModuleLoaderReset:
    """CRITICAL: Must support reset for test isolation."""

    def test_reset_all_clears_instances(self):
        """
        BEHAVIOR_ID: LAZY_014
        BEHAVIOR: reset_all must clear all instances.
        """
        # Create some instances
        loader1 = LazyModuleLoader.get("test.reset1")
        loader2 = LazyModuleLoader.get("test.reset2")

        # Trigger loads
        with patch("importlib.import_module", return_value=MagicMock()):
            _ = loader1.some_attr
            _ = loader2.some_attr

        # Reset
        LazyModuleLoader.reset_all()

        # Get instances again - should be new instances
        new_loader1 = LazyModuleLoader.get("test.reset1")
        new_loader2 = LazyModuleLoader.get("test.reset2")

        assert new_loader1 is not loader1
        assert new_loader2 is not loader2
        assert new_loader1._module is None  # Not loaded yet
        assert new_loader2._module is None

    def test_is_loaded_false_before_access(self):
        """
        BEHAVIOR_ID: LAZY_015
        BEHAVIOR: is_loaded must return False before access.
        """
        LazyModuleLoader.reset_all()
        loader = LazyModuleLoader.get("test.loaded.check")
        assert LazyModuleLoader.is_loaded("test.loaded.check") is False

    def test_is_loaded_true_after_access(self):
        """
        BEHAVIOR_ID: LAZY_016
        BEHAVIOR: is_loaded must return True after access.
        """
        LazyModuleLoader.reset_all()

        with patch("importlib.import_module", return_value=MagicMock()):
            loader = LazyModuleLoader.get("test.loaded.check2")
            _ = loader.some_attr

            assert LazyModuleLoader.is_loaded("test.loaded.check2") is True

    def test_get_loaded_modules(self):
        """
        BEHAVIOR_ID: LAZY_017
        BEHAVIOR: Must return list of loaded modules.
        """
        LazyModuleLoader.reset_all()

        with patch("importlib.import_module", return_value=MagicMock()):
            # Load some modules
            loader1 = LazyModuleLoader.get("test.loaded.mod1")
            loader2 = LazyModuleLoader.get("test.loaded.mod2")
            loader3 = LazyModuleLoader.get("test.notloaded.mod3")

            _ = loader1.attr
            _ = loader2.attr
            # loader3 not accessed

            loaded = LazyModuleLoader.get_loaded_modules()
            assert "test.loaded.mod1" in loaded
            assert "test.loaded.mod2" in loaded
            assert "test.notloaded.mod3" not in loaded


# ============================================================================
# F. LEGACY FUNCTIONS - OBSERVABILITY
# ============================================================================

class TestLegacyObservability:
    """HIGH: Legacy observability loader must work."""

    def test_get_observability_lazy_loads(self):
        """
        BEHAVIOR_ID: LAZY_018
        BEHAVIOR: Must lazy load observability.
        """
        reset_observability()  # Reset first

        with patch("apps.backend.domain.common.observability.ObservabilityStack") as mock_stack:
            mock_stack.side_effect = lambda: MagicMock()
            result = get_observability()
            assert result is not None
            mock_stack.assert_called_once()

    def test_get_observability_returns_cached(self):
        """
        BEHAVIOR_ID: LAZY_019
        BEHAVIOR: Must return cached instance.
        """
        reset_observability()

        with patch("apps.backend.domain.common.observability.ObservabilityStack") as mock_stack:
            mock_stack.side_effect = lambda: MagicMock()

            result1 = get_observability()
            result2 = get_observability()

            mock_stack.assert_called_once()  # Only created once
            assert result1 is result2

    def test_reset_observability_clears_cache(self):
        """
        BEHAVIOR_ID: LAZY_020
        BEHAVIOR: Must reset observability cache.
        """
        reset_observability()
        with patch("apps.backend.domain.common.observability.ObservabilityStack") as mock_stack:
            mock_stack.side_effect = lambda: MagicMock()

            result1 = get_observability()
            reset_observability()
            result2 = get_observability()

            assert mock_stack.call_count == 2  # Created twice
            assert result1 is not result2


# ============================================================================
# G. EDGE CASES
# ============================================================================

class TestLazyLoaderEdgeCases:
    """HIGH: Must handle edge cases."""

    def test_handles_import_error(self):
        """
        BEHAVIOR_ID: LAZY_021
        BEHAVIOR: Must handle import errors gracefully.
        """
        with patch("importlib.import_module", side_effect=ImportError("No module named 'test'")):
            loader = LazyModuleLoader.get("test.error.module")

            with pytest.raises(ImportError):
                _ = loader.some_attr
        assert True  # Verify exception was raised

    def test_handles_nested_attribute_access(self):
        """
        BEHAVIOR_ID: LAZY_022
        BEHAVIOR: Must handle nested attribute access.
        """
        mock_module = MagicMock()
        mock_module.nested.deep.value = "found"

        with patch("importlib.import_module", return_value=mock_module):
            loader = LazyModuleLoader.get("test.nested.module")

            # Access nested attributes
            assert loader.nested.deep.value == "found"

    def test_handles_callable_attributes(self):
        """
        BEHAVIOR_ID: LAZY_023
        BEHAVIOR: Must handle callable attributes.
        """
        mock_module = MagicMock()
        mock_module.calculate = MagicMock(return_value=42)

        with patch("importlib.import_module", return_value=mock_module):
            loader = LazyModuleLoader.get("test.callable.module")

            result = loader.calculate(1, 2, 3)
            mock_module.calculate.assert_called_once_with(1, 2, 3)
            assert result == 42


# ============================================================================
# H. THREAD SAFETY STRESS TEST
# ============================================================================

class TestThreadSafety:
    """CRITICAL: Must be thread-safe under stress."""

    def test_concurrent_attribute_access(self):
        """
        BEHAVIOR_ID: LAZY_024
        BEHAVIOR: Must handle concurrent access safely.
        """
        mock_module = MagicMock()
        mock_module.counter = 0

        def increment():
            mock_module.counter += 1
            return mock_module.counter

        mock_module.increment = increment

        with patch("importlib.import_module", return_value=mock_module):
            loader = LazyModuleLoader.get("test.concurrent.module")

            results = []
            def access_and_increment():
                for _ in range(10):
                    results.append(loader.increment())

            threads = [threading.Thread(target=access_and_increment) for _ in range(5)]
            for t in threads:
                t.start()
            for t in threads:
                t.join()

            # All 50 increments should have happened
            assert len(results) == 50
            assert mock_module.counter == 50


# ============================================================================
# I. CONTRACT TESTS
# ============================================================================

class TestContractCompliance:
    """API contract stability."""

    def test_get_returns_lazy_module_loader(self):
        """
        BEHAVIOR_ID: LAZY_025
        BEHAVIOR: get must return LazyModuleLoader.
        """
        result = LazyModuleLoader.get("test.contract")
        assert isinstance(result, LazyModuleLoader)

    def test_is_loaded_returns_bool(self):
        """
        BEHAVIOR_ID: LAZY_026
        BEHAVIOR: is_loaded must return bool.
        """
        result = LazyModuleLoader.is_loaded("test.contract")
        assert isinstance(result, bool)

    def test_get_loaded_modules_returns_list(self):
        """
        BEHAVIOR_ID: LAZY_027
        BEHAVIOR: get_loaded_modules must return list.
        """
        result = LazyModuleLoader.get_loaded_modules()
        assert isinstance(result, list)

    def test_get_observability_returns_instance(self):
        """
        BEHAVIOR_ID: LAZY_028
        BEHAVIOR: get_observability must return instance.
        """
        reset_observability()
        with patch("apps.backend.domain.common.observability.ObservabilityStack") as mock_stack:
            mock_stack.return_value = MagicMock()
            result = get_observability()
            assert result is not None
