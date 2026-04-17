"""Tests for Pydantic schemas."""

import pytest
from pydantic import ValidationError
from backend.models.schemas import CampaignDraft


class TestCampaignDraft:
    """Test CampaignDraft validation."""

    def test_campaign_draft_valid(self):
        """Should validate correct draft data."""
        data = {
            "whatsapp_text": "Check out our Diwali sale!",
            "sms_text": "Diwali Sale! 50% off",
            "offer": "50% Discount",
            "cta": "Buy Now",
            "disclaimer": "T&C Apply"
        }
        draft = CampaignDraft(**data)
        assert draft.whatsapp_text == data["whatsapp_text"]
        assert draft.sms_text == data["sms_text"]
        assert draft.offer == data["offer"]
        assert draft.cta == data["cta"]
        assert draft.disclaimer == data["disclaimer"]

    def test_campaign_draft_optional_disclaimer(self):
        """Disclaimer should be optional and default to empty string."""
        data = {
            "whatsapp_text": "Check out our Diwali sale!",
            "sms_text": "Diwali Sale! 50% off",
            "offer": "50% Discount",
            "cta": "Buy Now"
        }
        draft = CampaignDraft(**data)
        assert draft.disclaimer == ""

    def test_campaign_draft_missing_required_fields(self):
        """Should raise ValidationError if required fields are missing."""
        with pytest.raises(ValidationError):
            CampaignDraft(whatsapp_text="Missing other fields")

    def test_campaign_draft_empty_strings(self):
        """Should allow empty strings if types match (Pydantic default behavior)."""
        data = {
            "whatsapp_text": "",
            "sms_text": "",
            "offer": "",
            "cta": ""
        }
        draft = CampaignDraft(**data)
        assert draft.whatsapp_text == ""
