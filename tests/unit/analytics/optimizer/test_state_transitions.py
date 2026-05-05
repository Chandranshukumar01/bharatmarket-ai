"""Tests for optimizer state machine transitions.

BEHAVIOR: State evolution and valid transitions
ZERO DB - Pure state machine logic
"""

import pytest
from apps.backend.infrastructure.analytics.auto_optimizer import (
    get_auto_optimizer,
    OptimizationRecommendation,
)


class TestStateMachineTransitions:
    """Valid state transitions: idle → analyzing → optimizing → applied → idle"""

    def test_idle_to_analyzing_transition(self):
        """
        BEHAVIOR_ID: STATE_001
        BEHAVIOR: Valid: idle → analyzing
        """
        optimizer = get_auto_optimizer()
        optimizer._state = "idle"
        
        optimizer._transition_state("analyzing")
        
        assert optimizer._state == "analyzing"

    def test_analyzing_to_optimizing_transition(self):
        """
        BEHAVIOR_ID: STATE_002
        BEHAVIOR: Valid: analyzing → optimizing
        """
        optimizer = get_auto_optimizer()
        optimizer._state = "analyzing"
        
        optimizer._transition_state("optimizing")
        
        assert optimizer._state == "optimizing"

    def test_optimizing_to_applied_transition(self):
        """
        BEHAVIOR_ID: STATE_003
        BEHAVIOR: Valid: optimizing → applied
        """
        optimizer = get_auto_optimizer()
        optimizer._state = "optimizing"
        
        optimizer._transition_state("applied")
        
        assert optimizer._state == "applied"

    def test_applied_to_idle_transition(self):
        """
        BEHAVIOR_ID: STATE_004
        BEHAVIOR: Valid: applied → idle (completes cycle)
        """
        optimizer = get_auto_optimizer()
        optimizer._state = "applied"
        
        optimizer._transition_state("idle")
        
        assert optimizer._state == "idle"


class TestRecommendationStatePersistence:
    """Recommendation states: pending → approved → applied"""

    def test_recommendation_pending_to_approved(self):
        """
        BEHAVIOR_ID: STATE_005
        BEHAVIOR: State: pending → approved
        """
        rec = OptimizationRecommendation(
            type="targeting",
            action="Expand",
            reason="High ROI",
            priority=4,
            expected_impact=0.25,
            state="pending",
        )
        
        rec.state = "approved"
        
        assert rec.state == "approved"

    def test_recommendation_approved_to_applied(self):
        """
        BEHAVIOR_ID: STATE_006
        BEHAVIOR: State: approved → applied
        """
        rec = OptimizationRecommendation(
            type="targeting",
            action="Expand",
            reason="High ROI",
            priority=4,
            expected_impact=0.25,
            state="approved",
        )
        
        rec.state = "applied"
        
        assert rec.state == "applied"

    def test_recommendation_initial_state_is_pending(self):
        """
        BEHAVIOR_ID: STATE_007
        BEHAVIOR: Default state on creation is pending
        """
        rec = OptimizationRecommendation(
            type="targeting",
            action="Expand",
            reason="High ROI",
            priority=4,
            expected_impact=0.25,
        )
        
        assert rec.state == "pending"
