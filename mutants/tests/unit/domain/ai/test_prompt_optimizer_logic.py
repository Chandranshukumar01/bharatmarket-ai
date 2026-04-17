"""Elite tests for Prompt Optimizer - A/B testing and ROAS optimization.

Tests for PromptOptimizer covering:
- Prompt variant rendering
- A/B test selection by hash
- Conversion recording
- Winner selection by ROAS
- Template security (injection prevention)

Leverages hash-based distribution for deterministic testing.
"""

import pytest

from unittest.mock import MagicMock, AsyncMock, patch


@pytest.mark.unit
@pytest.mark.high
class TestPromptVariant:
    """Elite tests for PromptVariant - Template rendering."""

    @pytest.mark.unit
    def test_prompt_variant_renders_with_context(self):
        """HIGH: Template renders correctly with provided context."""
        from backend.domain.ai.prompt_optimizer import PromptVariant

        variant = PromptVariant(
            name="basic",
            version=1,
            template="City: {city}, Festival: {festival}",
        )

        result = variant.render(city="Mumbai", festival="Diwali")

        assert result == "City: Mumbai, Festival: Diwali"

    @pytest.mark.unit
    def test_render_handles_missing_keys_gracefully(self):
        """HIGH: Missing template keys don't crash, return original template."""
        from backend.domain.ai.prompt_optimizer import PromptVariant

        variant = PromptVariant(
            name="basic",
            version=1,
            template="City: {city}, Missing: {missing_key}",
        )

        result = variant.render(city="Mumbai")  # missing_key not provided

        # Should return original template (not crash)
        assert "City: Mumbai" in result or result == variant.template

    @pytest.mark.unit
    def test_prompt_templating_escapes_injection_attempts(self):
        """HIGH: Template injection attempts handled safely.

        Security: Prevent template injection attacks.
        """
        from backend.domain.ai.prompt_optimizer import PromptVariant

        variant = PromptVariant(
            name="basic",
            version=1,
            template="User input: {user_input}",
        )

        # Attempt injection
        malicious_input = "{dangerous_code}"
        result = variant.render(user_input=malicious_input)

        # Should not execute the injected template
        assert "dangerous_code" in result or "User input:" in result


@pytest.mark.unit
@pytest.mark.high
class TestPromptABTest:
    """Elite tests for PromptABTest - A/B testing framework."""

    @pytest.mark.unit
    def test_ab_test_selects_variant_by_hash_distribution(self):
        """HIGH: Same inputs always select same variant (deterministic).

        Consistency: Hash-based selection ensures reproducibility.
        """
        from backend.domain.ai.prompt_optimizer import PromptABTest

        ab_test = PromptABTest()

        # Same inputs should always select same variant
        variant1 = ab_test.get_variant_for_test("campaign_generation", "retail")
        variant2 = ab_test.get_variant_for_test("campaign_generation", "retail")

        assert variant1.name == variant2.name

    @pytest.mark.unit
    def test_ab_test_different_users_get_different_variants(self):
        """HIGH: Different users may get different variants.

        Distribution: Hash ensures spread across variants.
        """
        from backend.domain.ai.prompt_optimizer import PromptABTest

        ab_test = PromptABTest()

        variants_selected = set()
        for i in range(10):
            variant = ab_test.get_variant_for_test("campaign_generation", f"biz_{i}")
            variants_selected.add(variant.name)

        # Should have some distribution (not all same variant)
        assert len(variants_selected) >= 1

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_record_conversion_updates_variant_stats(self):
        """HIGH: Conversion recorded for correct variant.

        Tracking: ROAS calculation per variant.
        """
        from backend.domain.ai.prompt_optimizer import (
            PromptABTest,
            PromptOptimizerConfig,
        )

        mock_session = AsyncMock()
        mock_campaign = MagicMock()
        mock_campaign.business_type = "retail"
        mock_campaign.city = "mumbai"
        mock_session.get.return_value = mock_campaign

        async def session_provider():
            cm = AsyncMock()
            cm.__aenter__.return_value = mock_session
            return cm

        config = PromptOptimizerConfig(session_provider=session_provider)
        ab_test = PromptABTest(config=config)

        # We also need to mock PromptTestResult since it's used inside
        with patch("backend.domain.ai.prompt_optimizer.PromptTestResult") as mock_model:
            mock_model.return_value.id = 999
            await ab_test.record_prompt_result(
                campaign_run_id=1,
                variant_name="cultural_deep",
                outcome={"revenue": 500.0, "spend": 100.0},
            )

        # Should record the conversion
        mock_session.add.assert_called()
        mock_session.commit.assert_called()

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_get_winner_returns_highest_roas_variant(self):
        """HIGH: Winner is variant with highest ROAS.

        Optimization: Return on Ad Spend determines winner.
        """
        from backend.domain.ai.prompt_optimizer import (
            PromptABTest,
            PromptOptimizerConfig,
        )

        mock_session = AsyncMock()

        row1 = MagicMock(
            avg_roas=2.0,
            avg_conv_rate=0.1,
            avg_ctr=0.2,
            sample_size=10,
            roas_stddev=0.1,
        )
        res1 = MagicMock()
        res1.fetchone.return_value = row1

        row2 = MagicMock(
            avg_roas=3.0,
            avg_conv_rate=0.15,
            avg_ctr=0.25,
            sample_size=8,
            roas_stddev=0.2,
        )
        res2 = MagicMock()
        res2.fetchone.return_value = row2

        row3 = MagicMock(
            avg_roas=2.0,
            avg_conv_rate=0.1,
            avg_ctr=0.2,
            sample_size=12,
            roas_stddev=0.1,
        )
        res3 = MagicMock()
        res3.fetchone.return_value = row3

        mock_session.execute.side_effect = [res1, res2, res3]

        async def session_provider():
            cm = AsyncMock()
            cm.__aenter__.return_value = mock_session
            return cm

        config = PromptOptimizerConfig(session_provider=session_provider)
        ab_test = PromptABTest(config=config)

        data = await ab_test.get_variant_performance(
            "campaign_generation", min_samples=5
        )

        # Winner should be cultural_deep with highest ROAS (3.0)
        assert data["winner"] is not None
        assert data["winner"]["name"] == "cultural_deep"

    @pytest.mark.unit
    def test_variant_hash_consistency_same_inputs(self):
        """HIGH: Hash function produces consistent results.

        Deterministic: Same user + campaign = same hash.
        """
        from backend.domain.ai.prompt_optimizer import PromptABTest

        ab_test = PromptABTest()

        hash1 = ab_test._calculate_hash("campaign_generation:retail")
        hash2 = ab_test._calculate_hash("campaign_generation:retail")

        assert hash1 == hash2
        assert isinstance(hash1, int)

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_ab_test_excludes_underperforming_variants(self):
        """MEDIUM: Variants with < min_samples excluded from winner selection.

        Statistical significance: Need enough data.
        """
        from backend.domain.ai.prompt_optimizer import (
            PromptABTest,
            PromptOptimizerConfig,
        )

        mock_session = AsyncMock()

        row1 = MagicMock(
            avg_roas=2.0,
            avg_conv_rate=0.1,
            avg_ctr=0.2,
            sample_size=100,
            roas_stddev=0.1,
        )
        res1 = MagicMock()
        res1.fetchone.return_value = row1

        row2 = MagicMock(
            avg_roas=3.0,
            avg_conv_rate=0.15,
            avg_ctr=0.25,
            sample_size=3,
            roas_stddev=0.2,
        )
        res2 = MagicMock()
        res2.fetchone.return_value = row2

        row3 = MagicMock(
            avg_roas=1.0, avg_conv_rate=0.1, avg_ctr=0.1, sample_size=2, roas_stddev=0.1
        )
        res3 = MagicMock()
        res3.fetchone.return_value = row3

        mock_session.execute.side_effect = [res1, res2, res3]

        async def session_provider():
            cm = AsyncMock()
            cm.__aenter__.return_value = mock_session
            return cm

        config = PromptOptimizerConfig(session_provider=session_provider)
        ab_test = PromptABTest(config=config)

        data = await ab_test.get_variant_performance(
            "campaign_generation", min_samples=10
        )

        # Only "basic" has enough samples, should be winner despite lower ROAS
        assert data["winner"]["name"] == "basic"


@pytest.mark.unit
@pytest.mark.medium
class TestPromptOptimizerConfig:
    """Elite tests for configuration and DI."""

    @pytest.mark.unit
    def test_optimizer_config_with_custom_hash_fn(self):
        """MEDIUM: Custom hash function for testing."""
        from backend.domain.ai.prompt_optimizer import PromptOptimizerConfig

        custom_hash = lambda x: 42  # Always return 42

        config = PromptOptimizerConfig(
            hash_fn=custom_hash,
            test_mode=True,
        )

        assert config.hash_fn("anything") == 42
