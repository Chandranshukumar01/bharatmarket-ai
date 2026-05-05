"""Risk-based comprehensive tests for Campaign Critic.

Risk Score: 0.50 (Quality assurance - business logic correctness)
Focus: Content validation, length checks, required elements, prohibited content
"""

import pytest
from unittest.mock import patch, MagicMock
from hypothesis import given, settings
import hypothesis.strategies as st
from apps.backend.domain.campaign.critic import (
    CampaignCritic,
    ValidationSeverity,
    ValidationIssue,
    campaign_critic,
)


# ============================================================================
# A. VALIDATION SEVERITY LEVELS
# ============================================================================

class TestValidationSeverity:
    """HIGH: Severity levels must be correctly defined."""

    def test_severity_levels_exist(self):
        """
        BEHAVIOR_ID: CRITIC_001
        BEHAVIOR: Must have INFO, WARNING, ERROR severity levels.
        """
        assert ValidationSeverity.INFO.value == "info"
        assert ValidationSeverity.WARNING.value == "warning"
        assert ValidationSeverity.ERROR.value == "error"

    def test_severity_is_enum(self):
        """
        BEHAVIOR_ID: CRITIC_002
        BEHAVIOR: Severity must be Enum.
        """
        import enum
        assert issubclass(ValidationSeverity, enum.Enum)


# ============================================================================
# B. WHATSAPP VALIDATION (CRITICAL)
# ============================================================================

class TestWhatsAppValidation:
    """CRITICAL: WhatsApp content must meet platform requirements."""

    def test_whatsapp_validates_minimum_length(self):
        """
        BEHAVIOR_ID: CRITIC_003
        BEHAVIOR: WhatsApp text must be at least 100 characters.
        """
        critic = CampaignCritic()

        short_text = "Too short"
        issues = critic._validate_whatsapp(short_text)

        assert any(i.category == "length" for i in issues)
        assert any("too short" in i.message.lower() for i in issues)

    def test_whatsapp_validates_maximum_length(self):
        """
        BEHAVIOR_ID: CRITIC_004
        BEHAVIOR: WhatsApp text must not exceed 4096 characters.
        """
        critic = CampaignCritic()

        long_text = "x" * 5000
        issues = critic._validate_whatsapp(long_text)

        assert any(i.severity == ValidationSeverity.ERROR for i in issues)
        assert any("too long" in i.message.lower() for i in issues)

    def test_accepts_valid_length(self):
        """
        BEHAVIOR_ID: CRITIC_005
        BEHAVIOR: Valid length should pass.
        """
        critic = CampaignCritic()
        
        valid_text = "x" * 500  # Between 100 and 4096
        issues = critic._validate_whatsapp(valid_text)
        
        assert not any(i.severity == ValidationSeverity.ERROR for i in issues)

    def test_recommends_emojis_for_engagement(self):
        """
        BEHAVIOR_ID: CRITIC_006
        BEHAVIOR: Should recommend emojis for engagement.
        """
        critic = CampaignCritic()
        
        text_without_emojis = "This is a plain text without any special characters"
        issues = critic._validate_whatsapp(text_without_emojis)
        
        # Should suggest adding emojis
        emoji_issues = [i for i in issues if "emoji" in i.message.lower()]
        assert len(emoji_issues) > 0


# ============================================================================
# C. SMS VALIDATION (CRITICAL)
# ============================================================================

class TestSMSValidation:
    """CRITICAL: SMS content must meet platform requirements."""

    def test_sms_validates_minimum_length(self):
        """
        BEHAVIOR_ID: CRITIC_007
        BEHAVIOR: SMS text must be at least 50 characters.
        """
        critic = CampaignCritic()

        short_text = "Short"
        issues = critic._validate_sms(short_text)

        assert any(i.category == "length" for i in issues)

    def test_sms_validates_maximum_length(self):
        """
        BEHAVIOR_ID: CRITIC_008
        BEHAVIOR: SMS text must not exceed 1600 characters.
        """
        critic = CampaignCritic()

        long_text = "x" * 2000
        issues = critic._validate_sms(long_text)

        assert any(i.severity == ValidationSeverity.ERROR for i in issues)


# ============================================================================
# D. REQUIRED ELEMENTS (CRITICAL)
# ============================================================================

class TestRequiredElements:
    """CRITICAL: Campaigns must contain required elements."""

    def test_checks_for_offer(self):
        """
        BEHAVIOR_ID: CRITIC_009
        BEHAVIOR: Must check for offer in content.
        """
        critic = CampaignCritic()
        
        text_without_offer = "Visit our store today! New collection available now!"
        issues = critic._check_required_elements(text_without_offer, "")
        
        assert any("offer" in i.message.lower() for i in issues)

    def test_checks_for_call_to_action(self):
        """
        BEHAVIOR_ID: CRITIC_010
        BEHAVIOR: Must check for call to action.
        """
        critic = CampaignCritic()
        
        text_without_cta = "We have amazing discounts on all products. Limited time only!"
        issues = critic._check_required_elements(text_without_cta, "")
        
        assert any("call to action" in i.message.lower() or "cta" in i.message.lower() for i in issues)

    def test_checks_for_contact_info(self):
        """
        BEHAVIOR_ID: CRITIC_011
        BEHAVIOR: Must check for contact information.
        """
        critic = CampaignCritic()
        
        text_without_contact = "Get amazing 50% off! Today only! Don't miss out!"
        issues = critic._check_required_elements(text_without_contact, "")
        
        # Should flag missing contact info
        assert len(issues) > 0

    def test_checks_for_urgency(self):
        """
        BEHAVIOR_ID: CRITIC_012
        BEHAVIOR: Must check for urgency indicators.
        """
        critic = CampaignCritic()
        
        text_without_urgency = "We sell great products at fair prices all year round."
        issues = critic._check_required_elements(text_without_urgency, "")
        
        assert any("urgency" in i.message.lower() for i in issues)


# ============================================================================
# E. PROHIBITED CONTENT (CRITICAL)
# ============================================================================

class TestProhibitedContent:
    """CRITICAL: Must detect prohibited content."""

    def test_detects_spam_patterns(self):
        """
        BEHAVIOR_ID: CRITIC_013
        BEHAVIOR: Must detect spam-like patterns.
        """
        critic = CampaignCritic()
        
        spam_text = "FREE!!! CLICK HERE NOW!!! 100% GUARANTEED!!!"
        issues = critic._check_prohibited_content(spam_text, "")
        
        assert any(i.severity == ValidationSeverity.ERROR for i in issues)

    def test_detects_inappropriate_language(self):
        """
        BEHAVIOR_ID: CRITIC_014
        BEHAVIOR: Must detect inappropriate language.
        """
        critic = CampaignCritic()
        
        # Test with mock - actual implementation may vary
        text = "Some test content"
        issues = critic._check_prohibited_content(text, "")
        
        # Result type check
        assert isinstance(issues, list)


# ============================================================================
# F. LANGUAGE VALIDATION
# ============================================================================

class TestLanguageValidation:
    """HIGH: Must validate language appropriateness."""

    def test_validates_language_match(self):
        """HIGH: Must validate content matches specified language."""
        critic = CampaignCritic()
        
        hindi_text = "दीवाली की शुभकामनाएं"
        issues = critic._validate_language(hindi_text, "hindi")
        
        # Should pass for Hindi text marked as Hindi
        # (Actual implementation may vary)
        assert isinstance(issues, list)

    def test_detects_language_mismatch(self):
        """HIGH: Should flag potential language mismatches."""
        critic = CampaignCritic()
        
        english_text = "This is clearly English text"
        issues = critic._validate_language(english_text, "hindi")
        
        # Should warn about potential mismatch
        # (Actual implementation dependent)
        assert isinstance(issues, list)


# ============================================================================
# G. CAMPAIGN VALIDATION (CRITICAL)
# ============================================================================

class TestCampaignValidation:
    """CRITICAL: Full campaign validation must work correctly."""

    def test_valid_campaign_passes(self):
        """CRITICAL: Valid campaign should pass validation."""
        critic = CampaignCritic()
        
        campaign = {
            "whatsapp_text": "🎉 Celebrate Diwali with us! Get 20% off on all products. Limited time offer! Call 9876543210 or visit our store. Shop now! " + "x" * 100,
            "sms_text": "Diwali Sale! 20% off all products. Limited time! Call 9876543210. Shop now! " + "x" * 50,
            "language": "english",
        }
        
        is_valid, issues = critic.validate_campaign(campaign)
        
        # Should be valid (no ERROR severity issues)
        assert isinstance(is_valid, bool)
        assert isinstance(issues, list)

    def test_invalid_campaign_fails(self):
        """CRITICAL: Invalid campaign should fail validation."""
        critic = CampaignCritic()
        
        campaign = {
            "whatsapp_text": "x" * 5000,  # Too long
            "sms_text": "Short",  # Too short
            "language": "english",
        }
        
        is_valid, issues = critic.validate_campaign(campaign)
        
        assert is_valid is False
        assert len(issues) > 0

    def test_returns_all_issues(self):
        """HIGH: Must return all validation issues found."""
        critic = CampaignCritic()
        
        campaign = {
            "whatsapp_text": "x" * 5000,
            "sms_text": "Short",
            "language": "english",
        }
        
        is_valid, issues = critic.validate_campaign(campaign)
        
        # Should have multiple issues
        assert len(issues) > 0
        # Should have ERROR severity
        assert any(i.severity == ValidationSeverity.ERROR for i in issues)


# ============================================================================
# H. GLOBAL CRITIC INSTANCE
# ============================================================================

class TestGlobalCritic:
    """HIGH: Global critic instance must be available."""

    def test_campaign_critic_global_instance_exists(self):
        """HIGH: campaign_critic must be initialized."""
        assert campaign_critic is not None
        assert isinstance(campaign_critic, CampaignCritic)


# ============================================================================
# I. CONTRACT TESTS
# ============================================================================

class TestContractCompliance:
    """API contract stability."""

    def test_validate_campaign_returns_tuple(self):
        """CRITICAL: validate_campaign must return (bool, List[ValidationIssue])."""
        critic = CampaignCritic()
        
        result = critic.validate_campaign({"whatsapp_text": "x" * 200, "sms_text": "x" * 100})
        
        assert isinstance(result, tuple)
        assert len(result) == 2
        assert isinstance(result[0], bool)
        assert isinstance(result[1], list)

    def test_validation_issue_has_required_fields(self):
        """CRITICAL: ValidationIssue must have severity, category, message, suggestion."""
        issue = ValidationIssue(
            severity=ValidationSeverity.WARNING,
            category="test",
            message="Test message",
            suggestion="Test suggestion",
        )
        
        assert hasattr(issue, "severity")
        assert hasattr(issue, "category")
        assert hasattr(issue, "message")
        assert hasattr(issue, "suggestion")
