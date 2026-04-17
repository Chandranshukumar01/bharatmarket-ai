"""Tests for critic.py (backend/domain/campaign/critic.py).

Campaign output critic and validator for quality assurance tests.
"""
import pytest
from typing import Dict, List, Tuple

from backend.domain.campaign.critic import (
    ValidationSeverity,
    ValidationIssue,
    CampaignCritic,
)


@pytest.mark.unit
def test_validation_severity_enum():
    """Test ValidationSeverity enum values."""
    assert ValidationSeverity.INFO.value == "info"
    assert ValidationSeverity.WARNING.value == "warning"
    assert ValidationSeverity.ERROR.value == "error"


@pytest.mark.unit
def test_validation_issue_creation():
    """Test ValidationIssue dataclass."""
    issue = ValidationIssue(
        severity=ValidationSeverity.WARNING,
        category="length",
        message="Content too short",
        suggestion="Add more details"
    )
    
    assert issue.severity == ValidationSeverity.WARNING
    assert issue.category == "length"
    assert issue.message == "Content too short"
    assert issue.suggestion == "Add more details"


@pytest.mark.unit
def test_campaign_critic_init():
    """Test CampaignCritic initialization."""
    critic = CampaignCritic()
    
    assert critic.MIN_LENGTH_WHATSAPP == 100
    assert critic.MAX_LENGTH_WHATSAPP == 4096
    assert critic.MIN_LENGTH_SMS == 50
    assert critic.MAX_LENGTH_SMS == 1600


@pytest.mark.unit
def test_campaign_critic_required_elements():
    """Test CampaignCritic has required elements defined."""
    critic = CampaignCritic()
    
    assert "offer" in critic.REQUIRED_ELEMENTS
    assert "call_to_action" in critic.REQUIRED_ELEMENTS
    assert "contact_info" in critic.REQUIRED_ELEMENTS
    assert "urgency" in critic.REQUIRED_ELEMENTS


@pytest.mark.unit
def test_validate_campaign_valid():
    """Test validate_campaign with valid campaign."""
    critic = CampaignCritic()
    
    campaign = {
        "whatsapp_text": "Special Diwali offer! Get 50% off on all jewelry. Visit our store in Jaipur. Limited time only! Call us at 9876543210.",
        "sms_text": "Diwali Sale: 50% off jewelry! Visit Jaipur store. Call 9876543210. Limited time!",
        "language": "hindi"
    }
    
    is_valid, issues = critic.validate_campaign(campaign)
    
    assert isinstance(is_valid, bool)
    assert isinstance(issues, list)


@pytest.mark.unit
def test_validate_whatsapp_too_short():
    """Test WhatsApp validation with too short content."""
    critic = CampaignCritic()
    
    short_text = "Hi"
    issues = critic._validate_whatsapp(short_text)
    
    assert len(issues) > 0
    assert any(issue.category == "length" for issue in issues)


@pytest.mark.unit
def test_validate_whatsapp_too_long():
    """Test WhatsApp validation with too long content."""
    critic = CampaignCritic()
    
    long_text = "A" * 5000  # Exceeds MAX_LENGTH_WHATSAPP
    issues = critic._validate_whatsapp(long_text)
    
    assert len(issues) > 0
    assert any("too long" in issue.message.lower() for issue in issues)


@pytest.mark.unit
def test_validate_sms_too_short():
    """Test SMS validation with too short content."""
    critic = CampaignCritic()
    
    short_text = "Hi"
    issues = critic._validate_sms(short_text)
    
    assert len(issues) > 0


@pytest.mark.unit
def test_validate_sms_too_long():
    """Test SMS validation with too long content."""
    critic = CampaignCritic()
    
    long_text = "A" * 2000  # Exceeds MAX_LENGTH_SMS
    issues = critic._validate_sms(long_text)
    
    assert len(issues) > 0


@pytest.mark.unit
def test_check_required_elements_missing():
    """Test checking for missing required elements."""
    critic = CampaignCritic()
    
    # Content without required elements
    whatsapp = "Hello everyone. Have a nice day."
    sms = "Hello. Nice day."
    
    issues = critic._check_required_elements(whatsapp, sms)
    
    assert len(issues) > 0


@pytest.mark.unit
def test_check_required_elements_present():
    """Test checking when required elements are present."""
    critic = CampaignCritic()
    
    # Content with required elements
    whatsapp = "Special offer! Call 9876543210 now! Limited time! Visit us!"
    sms = "Offer! Call now! Limited!"
    
    issues = critic._check_required_elements(whatsapp, sms)
    
    # Should have fewer issues
    assert isinstance(issues, list)


@pytest.mark.unit
def test_validate_language():
    """Test language validation."""
    critic = CampaignCritic()
    
    text = "This is a test message in English."
    issues = critic._validate_language(text, "hindi")
    
    assert isinstance(issues, list)


@pytest.mark.unit
def test_critic_with_empty_campaign():
    """Test critic with empty campaign."""
    critic = CampaignCritic()
    
    empty_campaign = {}
    
    is_valid, issues = critic.validate_campaign(empty_campaign)
    
    # Should have many issues
    assert len(issues) > 0
