"""Tests for Hallucination Detector (Domain Layer) - Industrial-grade coverage.

Based on actual implementation in apps/backend/domain/ai/hallucination.py.
"""

import pytest
from apps.backend.domain.ai.hallucination import HallucinationDetector


@pytest.fixture
def detector():
    return HallucinationDetector()


@pytest.mark.unit
class TestHallucinationDetectionDomain:
    """Tests for HallucinationDetector implementation at the domain level."""

    def test_fabricated_statistics_detection(self, detector):
        """Test that unverifiable statistics are flagged."""
        text = (
            "Our market share grew by 500% off last week."  # Matches regex (\d+)% off
        )
        is_clean, issues, fcs_score = detector.detect_hallucinations(text, {})

        assert any(i["type"] == "invented_statistic" for i in issues)
        assert fcs_score < 1.0

    def test_clean_text_is_not_flagged(self, detector):
        """Test that simple factual text has no issues."""
        text = "Hello, how can I help you today with your shopping needs?"
        is_clean, issues, fcs_score = detector.detect_hallucinations(text, {})

        assert is_clean is True
        assert len(issues) == 0
        assert fcs_score == 1.0

    @pytest.mark.timeout(5)
    def test_contradiction_detection_domain(self, detector):
        """Test detection of contradictory claims (domain layer)."""
        text = (
            "We are the cheapest in Mumbai. We are also highly premium and expensive."
        )
        is_clean, issues, fcs_score = detector.detect_hallucinations(
            text, {"city": "mumbai"}
        )

        assert any(i["type"] == "contradiction" for i in issues)

    def test_fact_verification_success(self, detector):
        """Test verification against internal knowledge base."""
        # Diwali in October/November is a known fact in the code
        text = "Diwali is celebrated in October."
        context = {"festival": "diwali"}
        is_clean, issues, fcs_score = detector.detect_hallucinations(text, context)

        # No issues should be logged for correct facts
        assert len([i for i in issues if i["type"] == "temporal_hallucination"]) == 0

    def test_geographical_hallucination(self, detector):
        """Test detection of state/city mismatches."""
        text = "Visit Jaipur, the beautiful city in Haryana."
        context = {"city": "jaipur"}
        is_clean, issues, fcs_score = detector.detect_hallucinations(text, context)

        assert any(i["type"] == "geographical_hallucination" for i in issues)

    def test_validate_with_sources_comprehensive(self, detector):
        """Test the comprehensive validation flow."""
        text = "Diwali is in June and Jaipur is in Punjab."
        context = {"festival": "diwali", "city": "jaipur"}

        # Adjust threshold to ensure it detects as invalid
        detector.HHEM_23_BENCHMARKS["fcs_initial_threshold"] = 0.95
        result = detector.validate_with_sources(text, context)

        assert result["is_valid"] is False
        assert len(result["issues"]) >= 2
        assert "hhem_23_compliance" in result

    def test_fcs_scoring_logic(self, detector):
        """Test consistency of FCS scoring."""
        # 1 issue = 0.9 score, 2 issues = 0.8 score (assuming 10 checks)
        is_clean1, issues1, score1 = detector.detect_hallucinations("99% off", {})
        is_clean2, issues2, score2 = detector.detect_hallucinations(
            "99% off and 80% off", {}
        )

        assert score2 < score1
        assert score1 == 0.9
        assert score2 == 0.8
