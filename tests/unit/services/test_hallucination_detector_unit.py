"""Tests for Hallucination Detector - Industrial-grade coverage.

Matches the implementation in apps/backend/domain/ai/hallucination.py.
"""

import pytest
from backend.domain.ai.hallucination import HallucinationDetector

@pytest.fixture
def detector():
    return HallucinationDetector()

@pytest.mark.unit
class TestHallucinationDetector:
    """Tests for HallucinationDetector implementation."""
    
    def test_detector_initialization(self, detector):
        """Test hallucination detector initialization."""
        assert detector is not None
        assert detector.known_facts is not None
        assert "diwali" in detector.known_facts

    def test_refusal_detection(self, detector):
        """Test that model refusals are not flagged as hallucinations."""
        refusal_text = "I don't know the answer to that question."
        is_clean, issues, fcs_score = detector.detect_hallucinations(refusal_text, {})
        
        assert is_clean is True
        assert len(issues) == 0
        assert fcs_score == 1.0

    def test_fact_check_festival_success(self, detector):
        """Test successful fact checking for a festival."""
        text = "Diwali is a festival celebrated in November."
        context = {"festival": "diwali"}
        is_clean, issues, fcs_score = detector.detect_hallucinations(text, context)
        
        # Should be clean as November is a valid month
        assert is_clean is True
        assert len(issues) == 0

    def test_fact_check_festival_hallucination(self, detector):
        """Test detection of an incorrect festival fact."""
        text = "Diwali is celebrated in June."
        context = {"festival": "diwali"}
        is_clean, issues, fcs_score = detector.detect_hallucinations(text, context)
        
        assert any(i["type"] == "temporal_hallucination" for i in issues)
        assert fcs_score < 1.0

    def test_fact_check_city_hallucination(self, detector):
        """Test detection of an incorrect city fact."""
        text = "Jaipur is the capital of Punjab."
        context = {"city": "jaipur"}
        is_clean, issues, fcs_score = detector.detect_hallucinations(text, context)
        
        assert any(i["type"] == "geographical_hallucination" for i in issues)

    def test_invented_statistics(self, detector):
        """Test detection of suspicious statistics."""
        text = "We offer a 99% off discount today."
        is_clean, issues, fcs_score = detector.detect_hallucinations(text, {})
        
        assert any(i["type"] == "invented_statistic" for i in issues)

    @pytest.mark.timeout(5)
    def test_contradiction_detection_services(self, detector):
        """Test detection of self-contradicting statements (services layer)."""
        text = "This is a limited time offer available only today. It is valid forever."
        is_clean, issues, fcs_score = detector.detect_hallucinations(text, {})
        
        assert any(i["type"] == "contradiction" for i in issues)

    def test_validate_with_sources(self, detector):
        """Test the high-level validation method."""
        text = "Jaipur is in Gujarat."
        context = {"city": "jaipur"}
        # Use a high threshold to ensure even one issue makes it 'invalid'
        # HHEM_23_BENCHMARKS["fcs_initial_threshold"] is 0.5 by default
        # 1 issue/10 checks = 0.9 score. 0.9 >= 0.5 is True.
        # We temporarily adjust the threshold for the test.
        detector.HHEM_23_BENCHMARKS["fcs_initial_threshold"] = 0.95
        result = detector.validate_with_sources(text, context)
        
        assert result["is_valid"] is False
        assert "fcs_score" in result
        assert "hhem_23_compliance" in result
        assert len(result["issues"]) > 0

    def test_fcs_calculation(self, detector):
        """Test manual FCS calculation."""
        # 2 issues out of 10 checks = 0.8
        score = detector.calculate_fcs_score(2, 10)
        assert score == 0.8
        
        # 12 issues out of 10 checks = 0.0 (clamped)
        score = detector.calculate_fcs_score(12, 10)
        assert score == 0.0
