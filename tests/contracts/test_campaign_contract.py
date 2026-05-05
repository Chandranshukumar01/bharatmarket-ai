"""API Contract tests for Campaign Generation.

2026 Industrial Standard: Contracts are the "Source of Truth".
Validates that Pydantic models enforce the business specification accurately.
"""

import pytest
from pydantic import ValidationError

from apps.backend.api.routes.campaigns.models import (
    CampaignGenerationRequest,
    CampaignGenerationResponse,
)


@pytest.mark.contract
class TestCampaignGenerationContract:
    """[CON-01] Validates the Campaign Generation API contract."""

    def test_request_valid_minimal(self):
        """[CON-01.1] Minimal valid request satisfies the contract."""
        data = {
            "city": "jaipur",
            "business_type": "jewelry",
            "festival": "dhanteras_2024",
            "budget": 25000.0,
        }
        req = CampaignGenerationRequest(**data)
        assert req.city == "jaipur"
        assert req.languages == ["hindi"]  # Default
        assert req.channels == ["whatsapp", "sms"]  # Default

    def test_request_valid_full(self):
        """[CON-01.2] Full valid request satisfies the contract."""
        data = {
            "city": "delhi",
            "business_type": "retail",
            "festival": "diwali",
            "budget": 50000.0,
            "languages": ["hindi", "english", "punjabi"],
            "channels": ["whatsapp"],
            "tone": "urgent",
        }
        req = CampaignGenerationRequest(**data)
        assert req.channels == ["whatsapp"]
        assert "punjabi" in req.languages

    def test_budget_boundary_zero_fails(self):
        """[CON-01.3] Budget must be > 0."""
        data = {
            "city": "jaipur",
            "business_type": "jewelry",
            "festival": "diwali",
            "budget": 0.0,
        }
        with pytest.raises(ValidationError) as excinfo:
            CampaignGenerationRequest(**data)
        assert "greater than 0" in str(excinfo.value)

    def test_budget_boundary_max_fails(self):
        """[CON-01.4] Budget must be <= 1,000,000."""
        data = {
            "city": "jaipur",
            "business_type": "jewelry",
            "festival": "diwali",
            "budget": 1_000_001.0,
        }
        with pytest.raises(ValidationError) as excinfo:
            CampaignGenerationRequest(**data)
        assert "less than or equal to 1000000" in str(excinfo.value)

    def test_languages_count_boundary_fails(self):
        """[CON-01.5] Max 4 languages allowed."""
        data = {
            "city": "jaipur",
            "business_type": "jewelry",
            "festival": "diwali",
            "budget": 10000.0,
            "languages": ["hindi", "english", "marathi", "bengali", "tamil"],
        }
        with pytest.raises(ValidationError) as excinfo:
            CampaignGenerationRequest(**data)
        assert "at most 4 items" in str(excinfo.value)

    def test_channels_count_boundary_fails(self):
        """[CON-01.6] Max 2 channels allowed."""
        data = {
            "city": "jaipur",
            "business_type": "jewelry",
            "festival": "diwali",
            "budget": 10000.0,
            "channels": ["whatsapp", "sms", "email"],
        }
        with pytest.raises(ValidationError) as excinfo:
            CampaignGenerationRequest(**data)
        assert "at most 2 items" in str(excinfo.value)

    def test_response_contract_structure(self):
        """[CON-01.7] Response model must have required fields."""
        data = {
            "campaign_plan": {"timeline": "2 weeks"},
            "templates": {"whatsapp": "Hello!"},
            "cultural_validation": {"score": 0.9},
            "expected_roi": {"predicted": 2.5},
        }
        res = CampaignGenerationResponse(**data)
        assert res.cultural_validation["score"] == 0.9
