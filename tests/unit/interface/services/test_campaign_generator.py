"""
Campaign Generator Service Unit Tests
B-004: Coverage increase for services/campaign_generator.py

Tests:
- Campaign generation logic
- Input validation
- Template rendering
- Error handling
"""

import uuid
from unittest.mock import Mock, patch

import pytest

from apps.backend.services.campaign_generator import CampaignGenerator


class TestCampaignGeneratorInit:
    """Test CampaignGenerator initialization."""

    def test_generator_init_with_defaults(self):
        """
        BEHAVIOR_ID: INT_SVC_017
        BEHAVIOR: BEHAVIOR_ID: INT_SVC_009
        """
        # Act
        generator = CampaignGenerator()

        # Assert
        assert generator is not None
        assert hasattr(generator, "templates")

    def test_generator_init_with_custom_config(self):
        """
        BEHAVIOR_ID: INT_SVC_018
        BEHAVIOR: BEHAVIOR_ID: INT_SVC_010
        """
        # Arrange
        config = {"template_dir": "custom/templates"}

        # Act
        generator = CampaignGenerator(config=config)

        # Assert
        assert generator is not None


class TestCampaignGeneration:
    """Test campaign generation methods."""

    @pytest.fixture
    def generator(self):
        """Campaign generator instance."""
        return CampaignGenerator()

    @pytest.fixture
    def valid_campaign_input(self):
        """Valid campaign input data."""
        return {
            "business_id": str(uuid.uuid4()),
            "city": "mumbai",
            "festival": "diwali",
            "business_type": "retail",
            "budget": 50000,
            "target_audience": "young professionals",
            "duration_days": 7,
        }

    @pytest.mark.asyncio
    async def test_generate_campaign_success(self, generator, valid_campaign_input):
        """Test successful campaign generation."""
        # Arrange - Mock the LangGraph workflow
        mock_result = {
            "draft": {
                "whatsapp_text": "Campaign for Mumbai during Diwali",
                "sms_text": "Diwali campaign for Mumbai",
                "offer": "20% off",
                "cta": "Shop Now",
                "disclaimer": "Valid until Diwali",
            }
        }
        with patch(
            "apps.backend.models.campaign.graph.generate_campaign_with_langgraph",
            return_value=mock_result,
        ):
            # Act
            result = await generator.generate_campaign(**valid_campaign_input)

            # Assert
            assert result is not None
            assert "content" in result
            assert "mumbai" in result["content"].lower() or "diwali" in result["content"].lower()

    @pytest.mark.asyncio
    async def test_generate_campaign_invalid_city(self, generator, valid_campaign_input):
        """Test campaign generation with invalid city."""
        # Arrange
        valid_campaign_input["city"] = ""

        # Act & Assert
        with pytest.raises((ValueError, Exception)):
            await generator.generate_campaign(**valid_campaign_input)

    @pytest.mark.asyncio
    async def test_generate_campaign_negative_budget(self, generator, valid_campaign_input):
        """Test campaign generation with negative budget."""
        # Arrange
        valid_campaign_input["budget"] = -1000

        # Act & Assert
        with pytest.raises((ValueError, Exception)):
            await generator.generate_campaign(**valid_campaign_input)

    @pytest.mark.asyncio
    async def test_generate_campaign_template_loading_failure(
        self, generator, valid_campaign_input
    ):
        """Test error handling when campaign generation fails."""
        # Arrange - Mock LangGraph to raise exception
        with patch(
            "apps.backend.models.campaign.graph.generate_campaign_with_langgraph",
            side_effect=Exception("Template not found"),
        ):
            # Act & Assert
            with pytest.raises(Exception) as exc_info:
                await generator.generate_campaign(**valid_campaign_input)

            assert (
                "template" in str(exc_info.value).lower()
                or "not found" in str(exc_info.value).lower()
            )


class TestCampaignValidation:
    """Test campaign input validation."""

    def test_validate_city_valid(self):
        """
        BEHAVIOR_ID: INT_SVC_019
        BEHAVIOR: BEHAVIOR_ID: INT_SVC_011
        """
        # Arrange
        generator = CampaignGenerator()

        # Act & Assert
        valid_cities = ["mumbai", "delhi", "bangalore", "chennai"]
        for city in valid_cities:
            # Should not raise
            result = generator._validate_city(city)
            assert result is True or result == city

    def test_validate_city_invalid(self):
        """
        BEHAVIOR_ID: INT_SVC_020
        BEHAVIOR: BEHAVIOR_ID: INT_SVC_012
        """
        # Arrange
        generator = CampaignGenerator()

        # Act & Assert
        invalid_cities = ["", "   ", None, 123]
        exceptions_raised = 0

        for city in invalid_cities:
            try:
                generator._validate_city(city)
            except (ValueError, TypeError):
                exceptions_raised += 1

        # Verify all invalid cities raised exceptions
        assert exceptions_raised == len(
            invalid_cities
        ), "All invalid cities should raise exceptions"

    def test_validate_budget_valid(self):
        """
        BEHAVIOR_ID: INT_SVC_021
        BEHAVIOR: BEHAVIOR_ID: INT_SVC_013
        """
        # Arrange
        generator = CampaignGenerator()

        # Act & Assert
        valid_budgets = [1000, 50000, 100000, 999999]
        for budget in valid_budgets:
            result = generator._validate_budget(budget)
            assert result is True or result == budget

    def test_validate_budget_invalid(self):
        """
        BEHAVIOR_ID: INT_SVC_022
        BEHAVIOR: BEHAVIOR_ID: INT_SVC_014
        """
        # Arrange
        generator = CampaignGenerator()

        # Act & Assert
        invalid_budgets = [-100, 0, None, "high"]
        exceptions_raised = 0

        for budget in invalid_budgets:
            try:
                generator._validate_budget(budget)
            except (ValueError, TypeError):
                exceptions_raised += 1

        # Verify all invalid budgets raised exceptions
        assert exceptions_raised == len(
            invalid_budgets
        ), "All invalid budgets should raise exceptions"


class TestCampaignTemplates:
    """Test template loading and rendering."""

    @pytest.fixture
    def generator(self):
        """Campaign generator instance."""
        return CampaignGenerator()

    def test_load_template_success(self, generator):
        """
        BEHAVIOR_ID: INT_SVC_023
        BEHAVIOR: BEHAVIOR_ID: INT_SVC_015
        """
        # Arrange
        template_name = "festival_campaign"

        with patch.object(generator, "_template_loader") as mock_loader:
            mock_loader.get_template.return_value = Mock(render=lambda **kwargs: "Rendered content")

            # Act
            result = generator._load_template(template_name)

            # Assert
            assert result is not None

    def test_apply_personalization(self, generator):
        """
        BEHAVIOR_ID: INT_SVC_024
        BEHAVIOR: BEHAVIOR_ID: INT_SVC_016
        """
        # Arrange
        content = "Campaign for {city} during {festival}"
        context = {"city": "Mumbai", "festival": "Diwali"}

        # Act
        result = generator._apply_personalization(content, context)

        # Assert
        assert "Mumbai" in result
        assert "Diwali" in result


# Run tests
if __name__ == "__main__":
    pytest.main([__file__, "-v"])
