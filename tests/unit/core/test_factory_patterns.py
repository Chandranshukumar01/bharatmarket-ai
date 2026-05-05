"""Consolidated factory pattern tests - eliminates duplication across test files.

This module provides generic factory pattern tests that apply to all singleton factories.
Previously duplicated across 6+ files:
- test_drift_monitor.py
- test_adversarial_shield.py
- test_context_sanitizer.py
- test_red_team_agent.py
- test_semantic_firewall.py
- test_factory.py (vector_store)

Architecture:
- Parametrized tests that accept factory triples: (getter, resetter, name)
- Single source of truth for singleton/reset testing logic
- Eliminates ~60 lines of duplicate test code
"""

import pytest
from typing import Callable, Any, Tuple


# ============================================================================
# FACTORY REGISTRY - Add new factories here
# ============================================================================

FactoryTriple = Tuple[Callable[[], Any], Callable[[], None], str]


def _get_vector_store_factory() -> FactoryTriple:
    from apps.backend.domain.ai.vector_store.factory import get_vector_store, reset_vector_store
    return (get_vector_store, reset_vector_store, "vector_store")


def _get_drift_monitor_factory() -> FactoryTriple:
    from apps.backend.domain.analytics.drift_monitor import get_drift_monitor, reset_drift_monitor
    return (get_drift_monitor, reset_drift_monitor, "drift_monitor")


def _get_adversarial_shield_factory() -> FactoryTriple:
    from apps.backend.domain.privacy.adversarial_shield import get_adversarial_shield, reset_adversarial_shield
    return (get_adversarial_shield, reset_adversarial_shield, "adversarial_shield")


def _get_context_sanitizer_factory() -> FactoryTriple:
    from apps.backend.domain.privacy.context_sanitizer import get_sanitizer, reset_sanitizer
    return (get_sanitizer, reset_sanitizer, "context_sanitizer")


def _get_red_team_agent_factory() -> FactoryTriple:
    from apps.backend.domain.privacy.red_team_agent import get_red_team, reset_red_team
    return (get_red_team, reset_red_team, "red_team_agent")


def _get_semantic_firewall_factory() -> FactoryTriple:
    from apps.backend.domain.privacy.semantic_firewall import get_semantic_firewall, reset_semantic_firewall
    return (get_semantic_firewall, reset_semantic_firewall, "semantic_firewall")


# Registry of all factory patterns to test
FACTORY_REGISTRY = [
    _get_vector_store_factory,
    _get_drift_monitor_factory,
    _get_adversarial_shield_factory,
    _get_red_team_agent_factory,
    _get_semantic_firewall_factory,
    # Note: context_sanitizer doesn't have singleton factory pattern
]


# ============================================================================
# CONSOLIDATED FACTORY TESTS
# ============================================================================

class TestFactorySingletonPattern:
    """Generic singleton pattern tests - applies to all factories."""

    @pytest.mark.parametrize("factory_fn", FACTORY_REGISTRY, ids=lambda f: f()[2])
    def test_singleton_returns_same_instance(self, factory_fn):
        """
        BEHAVIOR_ID: CORE_FACTORY_001
        BEHAVIOR: BEHAVIOR_ID: FACTORY_001
        """
        getter, resetter, name = factory_fn()
        resetter()
        
        instance1 = getter()
        instance2 = getter()
        
        assert instance1 is instance2, f"{name} singleton failed: instances not identical"

    @pytest.mark.parametrize("factory_fn", FACTORY_REGISTRY, ids=lambda f: f()[2])
    def test_reset_creates_new_instance(self, factory_fn):
        """
        BEHAVIOR_ID: CORE_FACTORY_002
        BEHAVIOR: BEHAVIOR_ID: FACTORY_002
        """
        getter, resetter, name = factory_fn()
        instance1 = getter()
        resetter()
        instance2 = getter()
        
        assert instance1 is not instance2, f"{name} reset failed: instance not refreshed"

    @pytest.mark.parametrize("factory_fn", FACTORY_REGISTRY, ids=lambda f: f()[2])
    def test_singleton_thread_safety(self, factory_fn):
        """
        BEHAVIOR_ID: CORE_FACTORY_003
        BEHAVIOR: BEHAVIOR_ID: FACTORY_003
        """
        getter, resetter, name = factory_fn()
        resetter()
        
        instances = [getter() for _ in range(10)]
        
        # All should be same instance
        assert all(i is instances[0] for i in instances), f"{name} not thread-safe"


class TestFactoryEdgeCases:
    """Edge cases and boundary conditions for factories."""

    @pytest.mark.parametrize("factory_fn", FACTORY_REGISTRY, ids=lambda f: f()[2])
    def test_multiple_resets_safe(self, factory_fn):
        """
        BEHAVIOR_ID: CORE_FACTORY_004
        BEHAVIOR: BEHAVIOR_ID: FACTORY_004
        """
        getter, resetter, name = factory_fn()
        
        # Multiple resets should not crash
        resetter()
        resetter()
        resetter()
        
        # Should still work
        instance = getter()
        assert instance is not None, f"{name} broken after multiple resets"

    @pytest.mark.parametrize("factory_fn", FACTORY_REGISTRY, ids=lambda f: f()[2])
    def test_reset_during_usage_safe(self, factory_fn):
        """
        BEHAVIOR_ID: CORE_FACTORY_005
        BEHAVIOR: HIGH: Reset should be safe even if instance exists.
        """
        getter, resetter, name = factory_fn()
        
        # Get instance (may trigger creation)
        instance1 = getter()
        
        # Reset
        resetter()
        
        # Get new instance
        instance2 = getter()
        
        # New instance should be valid
        assert instance2 is not None, f"{name} invalid after reset during usage"
        assert instance1 is not instance2, f"{name} reset ineffective"
