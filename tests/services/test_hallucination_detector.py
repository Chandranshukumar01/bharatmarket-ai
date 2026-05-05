"""Unit tests for Hallucination Detector."""

import pytest
from apps.backend.services.hallucination_detector import HallucinationDetector


@pytest.fixture
def detector():
    return HallucinationDetector()


def test_festival_hallucinations(detector):
    """Test festival timing and fact checking."""
    context = {"festival": "diwali"}
    
    # Correct text
    clean_text = "Join us this October for Diwali celebrations."
    is_clean, issues, fcs = detector.detect_hallucinations(clean_text, context)
    assert is_clean
    assert len(issues) == 0
    
    # Incorrect text (wrong month) - issues found but FCS may still be above threshold
    hallucinated_text = "Celebrate Diwali in January!"
    is_clean, issues, fcs = detector.detect_hallucinations(hallucinated_text, context)
    assert len(issues) == 1  # Issue detected
    assert issues[0]["type"] == "temporal_hallucination"


def test_city_hallucinations(detector):
    """Test city geography checking."""
    context = {"city": "jaipur"}
    
    # Correct text
    clean_text = "Welcome to Jaipur, Rajasthan."
    is_clean, issues, fcs = detector.detect_hallucinations(clean_text, context)
    assert is_clean
    assert len(issues) == 0
    
    # Incorrect text (wrong state) - issues found but FCS may still be above threshold
    hallucinated_text = "Looking for deals in Jaipur, Gujarat?"
    is_clean, issues, fcs = detector.detect_hallucinations(hallucinated_text, context)
    assert len(issues) == 1  # Issue detected
    assert issues[0]["type"] == "geographical_hallucination"


def test_invented_statistics(detector):
    """Test detection of made-up numbers."""
    context = {}
    text = "We offer 99% off on Rs 5000 items valid for 2 hours only!"
    is_clean, issues, fcs = detector.detect_hallucinations(text, context)
    # Should catch patterns (percentage, price, time limit)
    assert len(issues) >= 1
    assert any(i["type"] == "invented_statistic" for i in issues)


def test_generic_filler(detector):
    """Test generic filler phrase detection."""
    context = {}
    text = "In today's fast-paced world, everyone knows that this is great."
    is_clean, issues, fcs = detector.detect_hallucinations(text, context)
    # Should detect filler phrases
    assert len(issues) == 2
    assert all(i["type"] == "generic_filler" for i in issues)


def test_contradictions(detector):
    """Test detection of contradictory statements within same text."""
    context = {}
    text = "Hurry up for this limited time offer valid for 30 days!"
    is_clean, issues, fcs = detector.detect_hallucinations(text, context)
    # Should detect the contradiction
    assert len(issues) == 1
    assert issues[0]["type"] == "contradiction"


def test_validate_with_sources(detector):
    """Test the main validation wrapper."""
    context = {"festival": "diwali"}
    good_text = "Diwali in October!"
    result = detector.validate_with_sources(good_text, context)
    assert result["is_valid"]
    assert result["confidence_score"] == 1.0
    
    bad_text = "Diwali in January with 99% off valid for 30 days limited time!"
    result = detector.validate_with_sources(bad_text, context)
    # Issues should be detected even if is_valid might be True due to FCS threshold
    assert len(result["issues"]) > 0
    assert len(result["suggestions"]) > 0
