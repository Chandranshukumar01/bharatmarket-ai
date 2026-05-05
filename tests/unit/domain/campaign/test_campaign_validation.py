"""
Unit Tests: Campaign Generation - Input Validation Layer

Tests the pure validation logic that runs BEFORE any external
service is called in the campaign generation endpoint.

BEHAVIORS COVERED:
- campaign/create_valid: Valid inputs pass all validation gates
- campaign/create_invalid_budget: Zero/negative budget is rejected

NOTE: Full campaign generation (LangGraph, DPDPA, DB persistence)
requires integration tests in tests/integration/
"""
import pytest
from pydantic import ValidationError

from apps.backend.api.routes.campaigns.models import CampaignGenerationRequest


class TestCampaignRequestValidation:
    """
    TEST IDs: test_campaign_val_001 through test_campaign_val_006
    BEHAVIOR: campaign/create_valid, campaign/create_invalid_budget
    RISK: Critical / High
    TYPE: unit
    """

    def test_valid_campaign_request_model_accepts_correct_input(self):
        """
        BEHAVIOR_ID: CAMPAIGN_001
        BEHAVIOR: Valid campaign request model accepts correct fields.

        Given: All required fields with valid values
        When: CampaignGenerationRequest is constructed
        Then: Model validates without error, fields are correct
        """
        req = CampaignGenerationRequest(
            city="mumbai",
            business_type="retail",
            festival="diwali",
            budget=25000.0,
            languages=["hindi"],
            channels=["whatsapp"],
            tone="balanced",
        )
        assert req.city == "mumbai"
        assert req.business_type == "retail"
        assert req.festival == "diwali"
        assert req.budget == 25000.0
        assert req.languages == ["hindi"]
        assert req.channels == ["whatsapp"]

    def test_budget_must_be_positive(self):
        """
        BEHAVIOR_ID: CAMPAIGN_002
        BEHAVIOR: Zero budget is rejected by Pydantic model.

        Given: Budget value of 0
        When: CampaignGenerationRequest is constructed
        Then: ValidationError raised (Pydantic gt=0 constraint)
        """
        with pytest.raises(ValidationError) as exc_info:
            CampaignGenerationRequest(
                city="delhi",
                business_type="retail",
                festival="holi",
                budget=0,          # violates gt=0
                languages=["hindi"],
                channels=["whatsapp"],
            )
        assert "budget" in str(exc_info.value).lower()

    def test_negative_budget_rejected(self):
        """
        BEHAVIOR_ID: CAMPAIGN_003
        BEHAVIOR: Negative budget is rejected.
        """
        with pytest.raises(ValidationError) as exc_info:
            CampaignGenerationRequest(
                city="delhi",
                business_type="retail",
                festival="holi",
                budget=-5000,
                languages=["hindi"],
                channels=["whatsapp"],
            )
        assert "budget" in str(exc_info.value).lower()

    def test_budget_ceiling_enforced(self):
        """
        BEHAVIOR_ID: CAMPAIGN_004
        BEHAVIOR: Budget over 1,000,000 INR is rejected (model le=1_000_000).
        """
        with pytest.raises(ValidationError) as exc_info:
            CampaignGenerationRequest(
                city="delhi",
                business_type="retail",
                festival="holi",
                budget=1_500_000,   # violates le=1_000_000
                languages=["hindi"],
                channels=["whatsapp"],
            )
        assert "budget" in str(exc_info.value).lower()

    def test_city_required_field(self):
        """
        BEHAVIOR_ID: CAMPAIGN_005
        BEHAVIOR: City is required - missing city raises ValidationError.
        """
        with pytest.raises(ValidationError) as exc_info:
            CampaignGenerationRequest(
                business_type="retail",
                festival="holi",
                budget=10000,
                languages=["hindi"],
                channels=["whatsapp"],
            )
        assert "city" in str(exc_info.value).lower()

    def test_default_languages_and_channels(self):
        """
        BEHAVIOR_ID: CAMPAIGN_006
        BEHAVIOR: Default values for languages and channels are applied when not supplied.
        """
        req = CampaignGenerationRequest(
            city="jaipur",
            business_type="jewelry",
            festival="diwali",
            budget=50000,
        )
        assert req.languages == ["hindi"]
        assert req.channels == ["whatsapp", "sms"]
        assert req.tone == "balanced"
