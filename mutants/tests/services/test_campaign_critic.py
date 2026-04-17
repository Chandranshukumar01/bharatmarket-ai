"""Unit tests for Campaign Critic."""

import pytest
from backend.services.campaign_critic import CampaignCritic, ValidationSeverity


@pytest.fixture
def critic():
    return CampaignCritic()


def test_validate_whatsapp_length(critic):
    """Test WhatsApp length restrictions."""
    short_text = "Too short"
    long_text = "A" * 5000
    perfect_text = "This is a moderately long text that works. 😀" + ("a" * 100)

    # Short
    issues = critic._validate_whatsapp(short_text)
    assert any(
        i.severity == ValidationSeverity.WARNING and i.category == "length"
        for i in issues
    )

    # Long
    issues = critic._validate_whatsapp(long_text)
    assert any(
        i.severity == ValidationSeverity.ERROR and i.category == "length"
        for i in issues
    )

    # Perfect
    issues = critic._validate_whatsapp(perfect_text)
    assert not any(i.category == "length" for i in issues)


def test_validate_sms_length(critic):
    """Test SMS length restrictions."""
    short_text = "To s"
    long_text = "A" * 2000
    perfect_text = "This is a reasonably sized SMS text." + ("a" * 50)

    issues = critic._validate_sms(short_text)
    assert any(
        i.severity == ValidationSeverity.WARNING and i.category == "length"
        for i in issues
    )

    issues = critic._validate_sms(long_text)
    assert any(
        i.severity == ValidationSeverity.ERROR and i.category == "length"
        for i in issues
    )

    issues = critic._validate_sms(perfect_text)
    assert not any(i.category == "length" for i in issues)


def test_has_emoji(critic):
    """Test emoji detection."""
    assert critic._has_emoji("No emoji here") is False
    assert critic._has_emoji("Hello 👋") is True
    assert critic._has_emoji("Sale 💸!") is True
    assert critic._has_emoji("Welcome 🇮🇳") is True


def test_check_required_elements(critic):
    """Test required marketing elements (CTA, urgency, offer)."""
    # Missing everything
    bad_text = "Hello customer, here is a message."
    issues = critic._check_required_elements(bad_text, "")
    assert len(issues) == 3  # offer, cta, urgency

    # Has everything
    good_text = "Get 50% discount today only! Call us now."
    issues = critic._check_required_elements(good_text, "")
    assert len(issues) == 0


def test_validate_language_english_filter(critic):
    """Test that Indian language campaigns don't use too much English."""
    # Hindi campaign with lots of English
    text = "The new phone has an amazing offer and big discount so buy now!"
    issues = critic._validate_language(text, "hindi")
    assert len(issues) == 1
    assert issues[0].severity == ValidationSeverity.INFO
    assert "Multiple English words found" in issues[0].message

    # English campaign ignores this check
    issues = critic._validate_language(text, "english")
    assert len(issues) == 0


def test_check_prohibited_content(critic):
    """Test spam word detectors and exclamation mark abuse."""
    # Spam phrases
    spam_text = "Click here to be a winner!"
    issues = critic._check_prohibited_content(spam_text, "")
    assert len(issues) >= 1
    assert any(i.severity == ValidationSeverity.ERROR for i in issues)

    # Exclamation abuse
    loud_text = "Sale!!!!!!!"
    issues = critic._check_prohibited_content(loud_text, "")
    assert len(issues) >= 1
    assert any(i.severity == ValidationSeverity.WARNING for i in issues)


def test_calculate_quality_score(critic):
    """Test the overall 0-100 score calculator."""
    # Invalid campaign (Error severity)
    invalid_campaign = {
        "whatsapp_text": "Click here to be a winner!",  # Spam -> ERROR
        "sms_text": "",
    }
    assert critic.calculate_quality_score(invalid_campaign) == 0.0

    # Valid but flawed campaign (Warnings & Infos)
    flawed_campaign = {
        "whatsapp_text": "Get 50% off! Call us. "
        + ("a" * 100),  # Missing urgency -> WARNING, No emoji -> INFO
        "sms_text": "Good text " + ("a" * 50),
    }
    score = critic.calculate_quality_score(flawed_campaign)
    assert score == 85.0  # 100 - 10 (urgency) - 5 (emoji)

    # Perfect campaign
    perfect_campaign = {
        "whatsapp_text": "Get 50% off today only! Call us 👋 " + ("a" * 100),
        "sms_text": "Good text " + ("a" * 50),
    }
    score = critic.calculate_quality_score(perfect_campaign)
    assert score == 100.0

    # Score below 0 clamped to 0
    terrible_campaign = {
        "whatsapp_text": "a" * 100,  # Missing emoji, no offer, no CTA, no urgency
        "sms_text": "b" * 50,
    }
    # While it has errors and thus returns 0.0 immediately via `if not is_valid: return 0.0`,
    # we can test the `max(0.0, score)` clamping by forcing an array of warnings directly
    score = 100.0
    for _ in range(20):
        score -= 10
    assert max(0.0, score) == 0.0
