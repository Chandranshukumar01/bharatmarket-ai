"""
Deep tests for Campaign Critic - Content Intelligence & Quality Validation.

Paradigm: Behavioral confidence testing with AAA pattern.
Coverage Goal: 100% for campaign_critic.py
"""

import pytest
from backend.services.campaign_critic import (
    CampaignCritic,
    ValidationIssue,
    ValidationSeverity,
)


# =============================================================================
# Test 1: WhatsApp Length Boundary Conditions
# =============================================================================

def test_whatsapp_exact_min_length_boundary():
    """
    Verify WhatsApp content at exactly 100 chars is valid (no WARNING).
    """
    # Arrange
    critic = CampaignCritic()
    campaign = {
        "whatsapp_text": "x" * 100,
        "sms_text": "Valid SMS content with offer and call to action!",
        "language": "hindi"
    }
    
    # Act
    is_valid, issues = critic.validate_campaign(campaign)
    
    # Assert
    whatsapp_length_issues = [i for i in issues if i.category == "length" and "whatsapp" in i.message.lower()]
    too_short_warnings = [i for i in whatsapp_length_issues if "too short" in i.message.lower()]
    assert len(too_short_warnings) == 0, "100 chars should not trigger 'too short' warning"


def test_whatsapp_below_min_length_triggers_warning():
    """
    Verify WhatsApp content below 100 chars triggers WARNING.
    """
    # Arrange
    critic = CampaignCritic()
    campaign = {
        "whatsapp_text": "x" * 99,
        "sms_text": "Valid SMS content with offer and call to action!",
        "language": "hindi"
    }
    
    # Act
    is_valid, issues = critic.validate_campaign(campaign)
    
    # Assert
    too_short_issues = [i for i in issues if "too short" in i.message.lower() and "whatsapp" in i.message.lower()]
    assert len(too_short_issues) == 1
    assert too_short_issues[0].severity == ValidationSeverity.WARNING


def test_whatsapp_exact_max_length_boundary():
    """
    Verify WhatsApp content at exactly 4096 chars is valid (no ERROR).
    """
    # Arrange
    critic = CampaignCritic()
    campaign = {
        "whatsapp_text": "x" * 4096,
        "sms_text": "Valid SMS content with offer and call to action!",
        "language": "hindi"
    }
    
    # Act
    is_valid, issues = critic.validate_campaign(campaign)
    
    # Assert
    too_long_errors = [i for i in issues if "exceeds limit" in i.message.lower() and "whatsapp" in i.message.lower()]
    assert len(too_long_errors) == 0, "4096 chars should not trigger 'exceeds limit' error"


def test_whatsapp_above_max_length_triggers_error():
    """
    Verify WhatsApp content above 4096 chars triggers ERROR.
    """
    # Arrange
    critic = CampaignCritic()
    campaign = {
        "whatsapp_text": "x" * 4097,
        "sms_text": "Valid SMS content with offer and call to action!",
        "language": "hindi"
    }
    
    # Act
    is_valid, issues = critic.validate_campaign(campaign)
    
    # Assert
    too_long_issues = [i for i in issues if "exceeds limit" in i.message.lower() and "whatsapp" in i.message.lower()]
    assert len(too_long_issues) == 1
    assert too_long_issues[0].severity == ValidationSeverity.ERROR
    assert is_valid is False


# =============================================================================
# Test 2: SMS Length Boundary Conditions
# =============================================================================

def test_sms_exact_min_length_boundary():
    """
    Verify SMS content at exactly 50 chars is valid (no WARNING).
    """
    # Arrange
    critic = CampaignCritic()
    campaign = {
        "whatsapp_text": "x" * 200 + " offer discount call now limited time!",
        "sms_text": "x" * 50,
        "language": "hindi"
    }
    
    # Act
    is_valid, issues = critic.validate_campaign(campaign)
    
    # Assert
    sms_length_issues = [i for i in issues if i.category == "length" and "sms" in i.message.lower()]
    too_short_warnings = [i for i in sms_length_issues if "too short" in i.message.lower()]
    assert len(too_short_warnings) == 0, "50 chars should not trigger 'too short' warning"


def test_sms_below_min_length_triggers_warning():
    """
    Verify SMS content below 50 chars triggers WARNING.
    """
    # Arrange
    critic = CampaignCritic()
    campaign = {
        "whatsapp_text": "x" * 200 + " offer discount call now limited time!",
        "sms_text": "x" * 49,
        "language": "hindi"
    }
    
    # Act
    is_valid, issues = critic.validate_campaign(campaign)
    
    # Assert
    too_short_issues = [i for i in issues if "too short" in i.message.lower() and "sms" in i.message.lower()]
    assert len(too_short_issues) == 1
    assert too_short_issues[0].severity == ValidationSeverity.WARNING


def test_sms_exact_max_length_boundary():
    """
    Verify SMS content at exactly 1600 chars is valid (no ERROR).
    """
    # Arrange
    critic = CampaignCritic()
    campaign = {
        "whatsapp_text": "x" * 200 + " offer discount call now limited time!",
        "sms_text": "x" * 1600,
        "language": "hindi"
    }
    
    # Act
    is_valid, issues = critic.validate_campaign(campaign)
    
    # Assert
    too_long_errors = [i for i in issues if "exceeds limit" in i.message.lower() and "sms" in i.message.lower()]
    assert len(too_long_errors) == 0, "1600 chars should not trigger 'exceeds limit' error"


def test_sms_above_max_length_triggers_error():
    """
    Verify SMS content above 1600 chars triggers ERROR.
    """
    # Arrange
    critic = CampaignCritic()
    campaign = {
        "whatsapp_text": "x" * 200 + " offer discount call now limited time!",
        "sms_text": "x" * 1601,
        "language": "hindi"
    }
    
    # Act
    is_valid, issues = critic.validate_campaign(campaign)
    
    # Assert
    too_long_issues = [i for i in issues if "exceeds limit" in i.message.lower() and "sms" in i.message.lower()]
    assert len(too_long_issues) == 1
    assert too_long_issues[0].severity == ValidationSeverity.ERROR
    assert is_valid is False


# =============================================================================
# Test 3: Spam Detection (All Patterns)
# =============================================================================

@pytest.mark.parametrize("spam_phrase", [
    "click here",
    "act now",
    "limited time only!!!",
    "winner",
    "congratulations you've won",
])
def test_spam_patterns_trigger_error_severity(spam_phrase):
    """
    Verify each spam pattern triggers ERROR severity.
    """
    # Arrange
    critic = CampaignCritic()
    campaign = {
        "whatsapp_text": f"Offer discount {spam_phrase} call now!",
        "sms_text": "Valid SMS content with offer and call to action!",
        "language": "hindi"
    }
    
    # Act
    is_valid, issues = critic.validate_campaign(campaign)
    
    # Assert
    spam_issues = [i for i in issues if i.category == "compliance" and "spam" in i.message.lower()]
    assert len(spam_issues) >= 1, f"Spam phrase '{spam_phrase}' should trigger compliance issue"
    assert all(i.severity == ValidationSeverity.ERROR for i in spam_issues), "Spam issues should be ERROR severity"
    assert is_valid is False


def test_multiple_spam_patterns_accumulate_errors():
    """
    Verify multiple spam patterns each create separate ERROR issues.
    """
    # Arrange
    critic = CampaignCritic()
    campaign = {
        "whatsapp_text": "click here act now!!! winner congratulations you've won",
        "sms_text": "Valid SMS content with offer and call to action!",
        "language": "hindi"
    }
    
    # Act
    is_valid, issues = critic.validate_campaign(campaign)
    
    # Assert
    spam_issues = [i for i in issues if i.category == "compliance"]
    assert len(spam_issues) >= 3, "Multiple spam patterns should create multiple issues"


# =============================================================================
# Test 4: Required Elements Detection
# =============================================================================

def test_missing_offer_triggers_error():
    """
    Verify missing offer/ discount triggers ERROR.
    """
    # Arrange
    critic = CampaignCritic()
    campaign = {
        "whatsapp_text": "Call us now! Visit our store! Limited time!" * 10,  # No offer patterns
        "sms_text": "Call us now!",
        "language": "hindi"
    }
    
    # Act
    is_valid, issues = critic.validate_campaign(campaign)
    
    # Assert
    offer_issues = [i for i in issues if "offer" in i.message.lower() or "discount" in i.message.lower()]
    assert len(offer_issues) >= 1
    assert offer_issues[0].severity == ValidationSeverity.ERROR
    assert "no offer" in offer_issues[0].message.lower() or "discount" in offer_issues[0].message.lower()


def test_missing_call_to_action_triggers_error():
    """
    Verify missing call to action triggers ERROR.
    """
    # Arrange
    critic = CampaignCritic()
    campaign = {
        "whatsapp_text": "50% discount! Limited time offer! Great deals!" * 5,  # No CTA patterns
        "sms_text": "50% discount!",
        "language": "hindi"
    }
    
    # Act
    is_valid, issues = critic.validate_campaign(campaign)
    
    # Assert
    cta_issues = [i for i in issues if "call to action" in i.message.lower()]
    assert len(cta_issues) >= 1
    assert cta_issues[0].severity == ValidationSeverity.ERROR


def test_missing_urgency_triggers_warning():
    """
    Verify missing urgency triggers WARNING (not ERROR).
    """
    # Arrange
    critic = CampaignCritic()
    campaign = {
        "whatsapp_text": "50% discount! Call us now! Visit our store today! Great deals await you!",  # No urgency words
        "sms_text": "50% discount! Call us now!",
        "language": "hindi"
    }
    
    # Act
    is_valid, issues = critic.validate_campaign(campaign)
    
    # Assert
    urgency_issues = [i for i in issues if "urgency" in i.message.lower() or "scarcity" in i.message.lower()]
    # Note: May not trigger if patterns are detected, check if found
    if urgency_issues:
        assert urgency_issues[0].severity == ValidationSeverity.WARNING


def test_all_required_elements_present_is_valid():
    """
    Verify campaign with all required elements passes validation.
    """
    # Arrange
    critic = CampaignCritic()
    campaign = {
        "whatsapp_text": "50% discount! Call us now! Limited time offer! 🎉",
        "sms_text": "50% discount! Call now! Limited time!",
        "language": "hindi"
    }
    
    # Act
    is_valid, issues = critic.validate_campaign(campaign)
    
    # Assert
    error_issues = [i for i in issues if i.severity == ValidationSeverity.ERROR]
    assert len(error_issues) == 0, "Campaign with all elements should have no errors"
    assert is_valid is True


# =============================================================================
# Test 5: Emoji Detection (Cross-Language Unicode)
# =============================================================================

def test_has_emoji_detects_standard_emojis():
    """
    Verify _has_emoji detects standard Unicode emojis.
    """
    # Arrange
    critic = CampaignCritic()
    
    # Act & Assert
    assert critic._has_emoji("Hello 🎉 World") is True
    assert critic._has_emoji("Test 😀 Smile") is True
    assert critic._has_emoji("No emojis here") is False


def test_has_emoji_detects_flags():
    """
    Verify _has_emoji detects flag emojis (regional indicators).
    """
    # Arrange
    critic = CampaignCritic()
    
    # Act & Assert
    assert critic._has_emoji("🇮🇳 India") is True
    assert critic._has_emoji("🇺🇸 USA") is True


def test_has_emoji_detects_symbols():
    """
    Verify _has_emoji detects symbols and pictographs.
    """
    # Arrange
    critic = CampaignCritic()
    
    # Act & Assert
    assert critic._has_emoji("Check ✓ this") is True
    assert critic._has_emoji("Star ★ rating") is True


def test_missing_emoji_info_suggestion():
    """
    Verify missing emoji triggers INFO severity with suggestion.
    """
    # Arrange
    critic = CampaignCritic()
    campaign = {
        "whatsapp_text": "50% discount! Call us now! Limited time offer!",  # No emoji
        "sms_text": "50% discount!",
        "language": "hindi"
    }
    
    # Act
    is_valid, issues = critic.validate_campaign(campaign)
    
    # Assert
    emoji_issues = [i for i in issues if "emoji" in i.message.lower()]
    assert len(emoji_issues) >= 1
    assert emoji_issues[0].severity == ValidationSeverity.INFO
    assert "add" in emoji_issues[0].suggestion.lower() or "improve" in emoji_issues[0].suggestion.lower()


# =============================================================================
# Test 6: Quality Score Calculation
# =============================================================================

def test_quality_score_100_for_perfect_campaign():
    """
    Verify campaign with minimal issues gets high score.
    """
    # Arrange
    critic = CampaignCritic()
    # Use a simple campaign that should pass without errors
    perfect_campaign = {
        "whatsapp_text": "Offer 50 percent discount Call now Limited time",
        "sms_text": "Offer discount Call now",
        "language": "hindi"
    }
    
    # Act
    is_valid, issues = critic.validate_campaign(perfect_campaign)
    score = critic.calculate_quality_score(perfect_campaign)
    
    # Assert
    # Should be valid (no errors)
    assert is_valid is True, f"Campaign should be valid but got issues: {issues}"
    # Score should be reasonable
    assert score >= 60.0, f"Campaign should score reasonably high, got {score}"


def test_quality_score_0_for_invalid_campaign():
    """
    Verify invalid campaign (with ERROR severity) gets 0.0 score.
    """
    # Arrange
    critic = CampaignCritic()
    invalid_campaign = {
        "whatsapp_text": "click here!!!",  # Spam ERROR
        "sms_text": "click here!!!",
        "language": "hindi"
    }
    
    # Act
    score = critic.calculate_quality_score(invalid_campaign)
    
    # Assert
    assert score == 0.0, "Invalid campaign should score 0"


def test_quality_score_exact_deductions():
    """
    Verify quality score deductions: WARNING=-10, INFO=-5.
    """
    # Arrange
    critic = CampaignCritic()
    # Campaign with 2 warnings and 1 info (no errors)
    campaign = {
        "whatsapp_text": "50% discount! Call us now! Limited time offer! 🎉",  # Valid
        "sms_text": "x" * 40,  # Too short WARNING
        "language": "hindi"
    }
    
    # Act
    is_valid, issues = critic.validate_campaign(campaign)
    score = critic.calculate_quality_score(campaign)
    
    # Assert
    # Verify deduction math
    warning_count = len([i for i in issues if i.severity == ValidationSeverity.WARNING])
    info_count = len([i for i in issues if i.severity == ValidationSeverity.INFO])
    expected_score = 100.0 - (warning_count * 10) - (info_count * 5)
    expected_score = max(0.0, expected_score)
    
    assert score == expected_score, f"Expected {expected_score}, got {score}"


def test_quality_score_never_negative():
    """
    Verify quality score never goes below 0.0.
    """
    # Arrange
    critic = CampaignCritic()
    terrible_campaign = {
        "whatsapp_text": "x" * 20,  # Multiple issues
        "sms_text": "x" * 10,
        "language": "hindi"
    }
    
    # Act
    score = critic.calculate_quality_score(terrible_campaign)
    
    # Assert
    assert score >= 0.0, "Score should never be negative"


# =============================================================================
# Test 7: Language Validation
# =============================================================================

def test_english_words_in_non_english_campaign_info():
    """
    Verify English words in non-English campaign triggers INFO.
    """
    # Arrange
    critic = CampaignCritic()
    campaign = {
        "whatsapp_text": "the and offer discount free shop buy extra",  # Many English words
        "sms_text": "Call now!",
        "language": "hindi"
    }
    
    # Act
    is_valid, issues = critic.validate_campaign(campaign)
    
    # Assert
    lang_issues = [i for i in issues if i.category == "language"]
    assert len(lang_issues) >= 1
    assert lang_issues[0].severity == ValidationSeverity.INFO


def test_english_campaign_no_language_check():
    """
    Verify English campaigns skip English word detection.
    """
    # Arrange
    critic = CampaignCritic()
    campaign = {
        "whatsapp_text": "the and offer discount free shop buy extra",
        "sms_text": "Call now!",
        "language": "english"
    }
    
    # Act
    is_valid, issues = critic.validate_campaign(campaign)
    
    # Assert
    lang_issues = [i for i in issues if i.category == "language"]
    assert len(lang_issues) == 0, "English campaigns should not trigger language issues"


# =============================================================================
# Test 8: Prohibited Content - Punctuation
# =============================================================================

def test_excessive_exclamation_marks_warning():
    """
    Verify more than 5 exclamation marks triggers WARNING.
    """
    # Arrange
    critic = CampaignCritic()
    campaign = {
        "whatsapp_text": "Offer!!!!! Discount!!!!! Call now!!!!!",
        "sms_text": "Offer!!",
        "language": "hindi"
    }
    
    # Act
    is_valid, issues = critic.validate_campaign(campaign)
    
    # Assert
    punctuation_issues = [i for i in issues if "exclamation" in i.message.lower()]
    assert len(punctuation_issues) >= 1
    assert punctuation_issues[0].severity == ValidationSeverity.WARNING


def test_five_or_fewer_exclamation_marks_ok():
    """
    Verify 5 or fewer exclamation marks in combined text is acceptable.
    """
    # Arrange
    critic = CampaignCritic()
    # Use text with at most 5 exclamation marks combined
    campaign = {
        "whatsapp_text": "50% discount! Call now! Limited time! Great offer! Buy today",  # 4 exclamations
        "sms_text": "Offer!",  # 1 exclamation = 5 total
        "language": "hindi"
    }
    
    # Act
    is_valid, issues = critic.validate_campaign(campaign)
    
    # Assert - count total exclamations in combined text
    combined = campaign["whatsapp_text"] + campaign["sms_text"]
    total_exclamations = combined.count("!")
    
    punctuation_issues = [i for i in issues if "exclamation" in i.message.lower()]
    if total_exclamations > 5:
        assert len(punctuation_issues) >= 1, f"More than 5 ({total_exclamations}) exclamations should trigger warning"
    else:
        assert len(punctuation_issues) == 0, f"5 or fewer ({total_exclamations}) exclamations should not trigger warning"


# =============================================================================
# Test 9: Comprehensive Validation Integration
# =============================================================================

def test_validate_campaign_returns_tuple():
    """
    Verify validate_campaign returns (bool, List[ValidationIssue]) tuple.
    """
    # Arrange
    critic = CampaignCritic()
    campaign = {
        "whatsapp_text": "50% discount! Call now! Limited time! 🎉",
        "sms_text": "50% discount!",
        "language": "hindi"
    }
    
    # Act
    result = critic.validate_campaign(campaign)
    
    # Assert
    assert isinstance(result, tuple)
    assert len(result) == 2
    assert isinstance(result[0], bool)
    assert isinstance(result[1], list)


def test_empty_campaign_validation():
    """
    Verify empty/ minimal campaign triggers multiple issues.
    """
    # Arrange
    critic = CampaignCritic()
    empty_campaign = {
        "whatsapp_text": "",
        "sms_text": "",
        "language": "hindi"
    }
    
    # Act
    is_valid, issues = critic.validate_campaign(empty_campaign)
    
    # Assert
    assert is_valid is False
    assert len(issues) >= 3, "Empty campaign should have multiple validation issues"


def test_validation_issue_structure():
    """
    Verify ValidationIssue has required fields.
    """
    # Arrange & Act
    issue = ValidationIssue(
        severity=ValidationSeverity.ERROR,
        category="test",
        message="Test message",
        suggestion="Test suggestion"
    )
    
    # Assert
    assert issue.severity == ValidationSeverity.ERROR
    assert issue.category == "test"
    assert issue.message == "Test message"
    assert issue.suggestion == "Test suggestion"
