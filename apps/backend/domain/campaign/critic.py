"""Campaign output critic and validator for quality assurance."""

import re
from typing import Dict, List, Tuple
from dataclasses import dataclass
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class ValidationSeverity(Enum):
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


@dataclass
class ValidationIssue:
    severity: ValidationSeverity
    category: str
    message: str
    suggestion: str


class CampaignCritic:
    """Critique and validate generated campaign content."""

    # Quality thresholds
    MIN_LENGTH_WHATSAPP = 100
    MAX_LENGTH_WHATSAPP = 4096
    MIN_LENGTH_SMS = 50
    MAX_LENGTH_SMS = 1600

    # Required elements
    REQUIRED_ELEMENTS = ["offer", "call_to_action", "contact_info", "urgency"]

    def validate_campaign(self, campaign: Dict) -> Tuple[bool, List[ValidationIssue]]:
        """Validate a generated campaign."""
        issues = []

        # Check WhatsApp content
        whatsapp = campaign.get("whatsapp_text", "")
        issues.extend(self._validate_whatsapp(whatsapp))

        # Check SMS content
        sms = campaign.get("sms_text", "")
        issues.extend(self._validate_sms(sms))

        # Check required elements
        issues.extend(self._check_required_elements(whatsapp, sms))

        # Check language appropriateness
        issues.extend(
            self._validate_language(whatsapp, campaign.get("language", "hindi"))
        )

        # Check for prohibited content
        issues.extend(self._check_prohibited_content(whatsapp, sms))

        is_valid = not any(i.severity == ValidationSeverity.ERROR for i in issues)

        return is_valid, issues

    def _validate_whatsapp(self, text: str) -> List[ValidationIssue]:
        """Validate WhatsApp message format."""
        issues = []

        if len(text) < self.MIN_LENGTH_WHATSAPP:
            issues.append(
                ValidationIssue(
                    severity=ValidationSeverity.WARNING,
                    category="length",
                    message=f"WhatsApp text too short ({len(text)} chars)",
                    suggestion="Add more details about the offer",
                )
            )

        if len(text) > self.MAX_LENGTH_WHATSAPP:
            issues.append(
                ValidationIssue(
                    severity=ValidationSeverity.ERROR,
                    category="length",
                    message=f"WhatsApp text is too long (exceeds limit) ({len(text)} chars)",
                    suggestion="Reduce content to under 4096 characters",
                )
            )

        # Check for emojis
        if not self._has_emoji(text):
            issues.append(
                ValidationIssue(
                    severity=ValidationSeverity.INFO,
                    category="engagement",
                    message="No emojis found",
                    suggestion="Add relevant emojis to improve engagement",
                )
            )

        return issues

    def _validate_sms(self, text: str) -> List[ValidationIssue]:
        """Validate SMS message format."""
        issues = []

        if len(text) < self.MIN_LENGTH_SMS:
            issues.append(
                ValidationIssue(
                    severity=ValidationSeverity.WARNING,
                    category="length",
                    message=f"SMS text too short ({len(text)} chars)",
                    suggestion="Add more compelling content",
                )
            )

        if len(text) > self.MAX_LENGTH_SMS:
            issues.append(
                ValidationIssue(
                    severity=ValidationSeverity.ERROR,
                    category="length",
                    message=f"SMS text exceeds limit ({len(text)} chars)",
                    suggestion="Reduce to under 1600 characters",
                )
            )

        return issues

    def _check_required_elements(
        self, whatsapp: str, sms: str
    ) -> List[ValidationIssue]:
        """Check for required campaign elements."""
        issues = []
        combined = (whatsapp + sms).lower()

        # Check for offer
        offer_patterns = ["% off", "discount", "offer", "deal", "save", "free"]
        if not any(p in combined for p in offer_patterns):
            issues.append(
                ValidationIssue(
                    severity=ValidationSeverity.ERROR,
                    category="content",
                    message="No offer or discount mentioned",
                    suggestion="Include specific offer details (discount %, deal, etc.)",
                )
            )

        # Check for call to action
        cta_patterns = ["call", "visit", "order", "buy", "shop", "contact", "whatsapp"]
        if not any(p in combined for p in cta_patterns):
            issues.append(
                ValidationIssue(
                    severity=ValidationSeverity.ERROR,
                    category="content",
                    message="No clear call to action",
                    suggestion="Add explicit call to action (call, visit, order, etc.)",
                )
            )

        # Check for urgency
        urgency_patterns = [
            "limited",
            "today",
            "now",
            "hurry",
            "last chance",
            "expires",
        ]
        if not any(p in combined for p in urgency_patterns):
            issues.append(
                ValidationIssue(
                    severity=ValidationSeverity.WARNING,
                    category="conversion",
                    message="No urgency or scarcity element",
                    suggestion="Add time-limited offer or limited stock message",
                )
            )

        return issues

    def _validate_language(
        self, text: str, expected_lang: str
    ) -> List[ValidationIssue]:
        """Validate language appropriateness."""
        issues = []

        # Check for English words in non-English campaigns
        if expected_lang != "english":
            common_english = ["the", "and", "offer", "discount", "free", "shop", "buy"]
            english_words = [w for w in common_english if f" {w} " in text.lower()]

            if len(english_words) > 3:
                issues.append(
                    ValidationIssue(
                        severity=ValidationSeverity.INFO,
                        category="language",
                        message=f"Multiple English words found: {english_words}",
                        suggestion="Consider using more local language terms",
                    )
                )

        return issues

    def _check_prohibited_content(
        self, whatsapp: str, sms: str
    ) -> List[ValidationIssue]:
        """Check for prohibited or inappropriate content."""
        issues = []
        combined = (whatsapp + sms).lower()

        # Spam indicators
        spam_patterns = [
            "click here",
            "act now",
            "limited time only!!!",
            "winner",
            "congratulations you've won",
        ]

        for pattern in spam_patterns:
            if pattern in combined:
                issues.append(
                    ValidationIssue(
                        severity=ValidationSeverity.ERROR,
                        category="compliance",
                        message=f"Spam indicator detected: '{pattern}'",
                        suggestion="Remove spam-like phrases to avoid filtering",
                    )
                )

        # Check for excessive punctuation
        if combined.count("!") > 5:
            issues.append(
                ValidationIssue(
                    severity=ValidationSeverity.WARNING,
                    category="style",
                    message="Excessive exclamation marks",
                    suggestion="Use 1-2 exclamation marks maximum",
                )
            )

        return issues

    def _has_emoji(self, text: str) -> bool:
        """Check if text contains emojis."""
        emoji_pattern = re.compile(
            "["
            "\U0001f600-\U0001f64f"  # emoticons
            "\U0001f300-\U0001f5ff"  # symbols & pictographs
            "\U0001f680-\U0001f6ff"  # transport & map symbols
            "\U0001f1e0-\U0001f1ff"  # flags
            "\U00002702-\U000027b0"
            "\U000024c2-\U0001f251"
            "]+",
            flags=re.UNICODE,
        )
        return bool(emoji_pattern.search(text))

    def calculate_quality_score(self, campaign: Dict) -> float:
        """Calculate overall quality score (0-100)."""
        is_valid, issues = self.validate_campaign(campaign)

        if not is_valid:
            return 0.0

        score = 100.0

        # Deduct for issues
        for issue in issues:
            if issue.severity == ValidationSeverity.WARNING:
                score -= 10
            elif issue.severity == ValidationSeverity.INFO:
                score -= 5

        return max(0.0, score)


# Global instance
campaign_critic = CampaignCritic()
