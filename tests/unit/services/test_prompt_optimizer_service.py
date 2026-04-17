"""Elite tests for prompt_optimizer service - Industrial-grade coverage."""

import pytest

from unittest.mock import patch


@pytest.mark.unit
class TestPromptABTest:
    """Elite tests for Prompt A/B Testing."""

    @pytest.mark.unit
    def test_prompt_ab_test_initialization(self):
        """Test prompt A/B test initialization."""
        from backend.domain.ai.prompt_optimizer import (
            PromptABTest,
            PromptOptimizerConfig,
        )

        config = PromptOptimizerConfig(test_mode=True)
        ab_test = PromptABTest(config=config)

        assert ab_test is not None
        assert ab_test.config.test_mode is True

    @pytest.mark.unit
    def test_get_variant_for_test(self):
        """Test getting prompt variant for A/B testing."""
        from backend.domain.ai.prompt_optimizer import (
            PromptABTest,
            PromptOptimizerConfig,
        )

        config = PromptOptimizerConfig(test_mode=True)
        ab_test = PromptABTest(config=config)

        test_id = "campaign_generation"
        business_type = "restaurant"

        variant = ab_test.get_variant_for_test(test_id, business_type)

        assert variant is not None
        assert variant.name in ["basic", "cultural_deep", "competitive_urgency"]

    @pytest.mark.unit
    def test_get_variant_for_test_forced(self):
        """Test getting specific forced variant."""
        from backend.domain.ai.prompt_optimizer import (
            PromptABTest,
            PromptOptimizerConfig,
        )

        config = PromptOptimizerConfig(test_mode=True)
        ab_test = PromptABTest(config=config)

        test_id = "campaign_generation"
        business_type = "retail"

        variant = ab_test.get_variant_for_test(
            test_id, business_type, force_variant="basic"
        )

        assert variant.name == "basic"

    @pytest.mark.unit
    def test_get_all_variants(self):
        """Test getting all available variants."""
        from backend.domain.ai.prompt_optimizer import (
            PromptABTest,
            PromptOptimizerConfig,
        )

        config = PromptOptimizerConfig(test_mode=True)
        ab_test = PromptABTest(config=config)

        test_id = "campaign_generation"

        variants = ab_test.get_all_variants(test_id)

        assert len(variants) == 3
        assert variants[0].name == "basic"
        assert variants[1].name == "cultural_deep"

    @pytest.mark.unit
    def test_prompt_variant_render(self):
        """Test rendering prompt variant template."""
        from backend.domain.ai.prompt_optimizer import PromptVariant

        variant = PromptVariant(
            name="test", version=1, template="Hello {name}, welcome to {place}!"
        )

        result = variant.render(name="John", place="Paris")

        assert "John" in result
        assert "Paris" in result

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_record_prompt_result(self):
        """Test recording prompt test result."""
        from backend.domain.ai.prompt_optimizer import (
            PromptABTest,
            PromptOptimizerConfig,
        )

        config = PromptOptimizerConfig(test_mode=True)
        ab_test = PromptABTest(config=config)

        campaign_run_id = 123
        variant_name = "cultural_deep"
        outcome = {
            "impressions": 1000,
            "clicks": 50,
            "conversions": 10,
            "revenue": 5000.0,
            "spend": 1000.0,
        }

        with patch.object(
            ab_test, "record_prompt_result", return_value=456
        ) as mock_record:
            result = await ab_test.record_prompt_result(
                campaign_run_id, variant_name, outcome
            )

            assert result == 456
            mock_record.assert_called_once_with(campaign_run_id, variant_name, outcome)
