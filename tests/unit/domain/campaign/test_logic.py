"""Consolidated Domain Logic Tests for Campaigns.

Merges:
- test_campaign_evaluation.py (Cultural Safety)
- test_critic.py (Campaign Quality/Critic)
"""

import pytest
from unittest.mock import patch
from apps.backend.domain.campaign.evaluation import (
    _normalize_key,
    cultural_safety_score,
    compare_campaign_to_experts,
)
from apps.backend.domain.campaign.critic import (
    ValidationSeverity,
    ValidationIssue,
    CampaignCritic,
)


@pytest.mark.unit
class TestCulturalEvaluation:
    """Tests for cultural safety and expert comparison logic."""

    def test_normalization_logic(self):
        """Test key and festival normalization."""
        assert _normalize_key("  Mumbai  ") == "mumbai"
        assert _normalize_key(None) == ""

    def test_cultural_safety_score_calculation(self):
        """Test cultural safety score triggers underlying evaluation."""
        with patch(
            "backend.domain.campaign.evaluation.evaluate_cultural_safety"
        ) as mock_eval:
            mock_eval.return_value = {"score": 0.85, "safe": True}
            result = cultural_safety_score(
                text="text", city="mumbai", cta="cta", offer="offer"
            )
            assert result["score"] == 0.85

    def test_compare_campaign_to_experts_no_data(self):
        """Should handle missing expert data gracefully."""
        with patch(
            "backend.domain.campaign.evaluation.load_expert_campaigns", return_value=[]
        ):
            result = compare_campaign_to_experts(
                text="text",
                city="mumbai",
                festival="diwali",
                business_type="jewelry",
                language="hindi",
            )
            assert result["similarity_score"] == 0.0
            assert "No expert campaigns available" in result["warnings"][0]


@pytest.mark.unit
class TestCampaignCritic:
    """Tests for campaign quality assurance and length constraints."""

    def test_critic_initialization(self):
        """Verify standard 2026 limits for marketing channels."""
        critic = CampaignCritic()
        assert critic.MIN_LENGTH_WHATSAPP == 100
        assert critic.MAX_LENGTH_SMS == 1600

    def test_validate_campaign_rejects_empty(self):
        """Critic should find issues with empty campaign content."""
        critic = CampaignCritic()
        is_valid, issues = critic.validate_campaign({})
        assert is_valid is False
        assert len(issues) > 0

    def test_validation_issue_structure(self):
        """Ensure validation issues follow the standard protocol."""
        issue = ValidationIssue(
            severity=ValidationSeverity.WARNING,
            category="length",
            message="Too short",
            suggestion="Add text",
        )
        assert issue.severity == ValidationSeverity.WARNING


@pytest.mark.unit
class TestExpertMatching:
    """Advanced scenarios for matching expert benchmarks."""

    def test_matches_filters_exact_logic(self):
        from backend.domain.campaign.evaluation import _matches_filters

        example = {
            "city": "mumbai",
            "festival": "diwali",
            "business_type": "jewelry",
            "language": "hindi",
        }
        assert _matches_filters(example, "mumbai", "diwali", "jewelry", "hindi") is True
        assert _matches_filters(example, "delhi", "diwali", "jewelry", "hindi") is False
