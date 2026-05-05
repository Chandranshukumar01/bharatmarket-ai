"""Tests for prompt variant optimization.

BEHAVIOR: Variant selection and confidence calculation
ZERO DB - Pure selection logic
"""

import pytest
from apps.backend.infrastructure.analytics.auto_optimizer import get_auto_optimizer


class TestVariantConfidenceCalculation:
    """Variant confidence based on sample size and consistency (std)"""

    def test_high_sample_low_std_high_confidence(self):
        """
        BEHAVIOR_ID: VAR_001
        BEHAVIOR: Large sample + low std = high confidence
        """
        optimizer = get_auto_optimizer()
        
        confidence = optimizer._calculate_variant_confidence(100, 0.25)
        
        assert confidence > 0.9
        assert confidence <= 1.0

    def test_zero_std_perfect_consistency(self):
        """
        BEHAVIOR_ID: VAR_002
        BEHAVIOR: Zero standard deviation = perfect consistency = 0.99
        """
        optimizer = get_auto_optimizer()
        
        confidence = optimizer._calculate_variant_confidence(50, 0.0)
        
        assert confidence == 0.99

    def test_small_sample_very_low_confidence(self):
        """
        BEHAVIOR_ID: VAR_003
        BEHAVIOR: Sample < 10 gives very low confidence (0.3)
        """
        optimizer = get_auto_optimizer()
        
        confidence = optimizer._calculate_variant_confidence(5, 0.25)
        
        assert confidence == 0.3

    def test_medium_sample_low_confidence(self):
        """
        BEHAVIOR_ID: VAR_004
        BEHAVIOR: Sample 10-19 gives low confidence (0.5)
        """
        optimizer = get_auto_optimizer()
        
        confidence = optimizer._calculate_variant_confidence(15, 0.25)
        
        assert confidence == 0.5

    def test_sample_size_progression(self):
        """
        BEHAVIOR_ID: VAR_005
        BEHAVIOR: Confidence increases with sample size
        """
        optimizer = get_auto_optimizer()
        
        very_low = optimizer._calculate_variant_confidence(5, 0.5)
        low = optimizer._calculate_variant_confidence(15, 0.5)
        medium = optimizer._calculate_variant_confidence(25, 0.5)
        high = optimizer._calculate_variant_confidence(100, 0.5)
        
        assert very_low < low < medium <= high


class TestOptimizationRecommendationDataclass:
    """OptimizationRecommendation structure validation"""

    def test_recommendation_creation(self):
        """
        BEHAVIOR_ID: VAR_006
        BEHAVIOR: Recommendation can be created with all fields
        """
        from apps.backend.infrastructure.analytics.auto_optimizer import OptimizationRecommendation
        
        rec = OptimizationRecommendation(
            type="targeting",
            action="Expand to nearby cities",
            reason="High ROI",
            priority=4,
            expected_impact=0.25,
        )
        
        assert rec.type == "targeting"
        assert rec.priority == 4
        assert rec.expected_impact == 0.25

    def test_recommendation_priority_range(self):
        """
        BEHAVIOR_ID: VAR_007
        BEHAVIOR: Priority is within valid range
        """
        from apps.backend.infrastructure.analytics.auto_optimizer import OptimizationRecommendation
        
        rec = OptimizationRecommendation(
            type="targeting",
            action="Test",
            reason="Test",
            priority=1,
            expected_impact=0.1,
        )
        
        assert 1 <= rec.priority <= 5
