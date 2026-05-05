"""Risk-based comprehensive tests for Prompt Optimizer.

Risk Score: 1.68-1.92 (Prompt engineering - output quality)
Focus: A/B testing, variant rendering, ROAS tracking
"""

import pytest
from unittest.mock import patch, AsyncMock, MagicMock
from hypothesis import given, settings
import hypothesis.strategies as st
from apps.backend.infrastructure.ai.prompt_optimizer import (
    PromptABTest,
    PromptVariant,
    PromptOptimizerConfig,
)


# ============================================================================
# A. PROMPT VARIANT RENDERING (CRITICAL)
# ============================================================================

class TestPromptVariantRendering:
    """CRITICAL: Prompt variants must render correctly with context."""

    def test_variant_renders_with_all_variables(self):
        """
        BEHAVIOR_ID: PROMPT_001
        BEHAVIOR: Template must render with all provided variables.
        """
        variant = PromptVariant(
            name="test",
            version=1,
            template="City: {city}, Festival: {festival}"
        )
        
        result = variant.render(city="Mumbai", festival="Diwali")
        
        assert "Mumbai" in result
        assert "Diwali" in result

    def test_variant_handles_missing_keys(self):
        """
        BEHAVIOR_ID: PROMPT_002
        BEHAVIOR: Missing keys should not crash.
        """
        variant = PromptVariant(
            name="test",
            version=1,
            template="City: {city}, Missing: {missing}"
        )
        
        # Should not raise, may return template unchanged or partial
        result = variant.render(city="Mumbai")
        assert isinstance(result, str)


# ============================================================================
# B. A/B TEST VARIANT SELECTION
# ============================================================================

class TestABTestVariantSelection:
    """CRITICAL: A/B test must select variants deterministically."""

    def test_selects_variant_based_on_hash(self):
        """
        BEHAVIOR_ID: PROMPT_003
        BEHAVIOR: Same input = same variant (deterministic).
        """
        ab_test = PromptABTest()
        
        variant1 = ab_test.get_variant_for_test("campaign_generation", "retail")
        variant2 = ab_test.get_variant_for_test("campaign_generation", "retail")
        
        assert variant1.name == variant2.name

    def test_different_inputs_may_select_different_variants(self):
        """
        BEHAVIOR_ID: PROMPT_004
        BEHAVIOR: Different inputs may get different variants.
        """
        ab_test = PromptABTest()
        
        variants = set()
        for i in range(10):
            v = ab_test.get_variant_for_test("campaign_generation", f"business_{i}")
            variants.add(v.name)
        
        assert len(variants) > 1

    def test_force_variant_overrides_hash(self):
        """
        BEHAVIOR_ID: PROMPT_005
        BEHAVIOR: Forced variant must be respected.
        """
        ab_test = PromptABTest()
        
        # force_variant="basic"
        variant = ab_test.get_variant_for_test("campaign_generation", "retail", force_variant="basic")
        
        assert variant.name == "basic"


# ============================================================================
# C. ROAS TRACKING
# ============================================================================

class TestROASTracking:
    """CRITICAL: ROAS must be tracked per variant for comparison."""

    @pytest.mark.asyncio
    async def test_records_prompt_result(self):
        """
        BEHAVIOR_ID: PROMPT_006
        BEHAVIOR: Conversions must be recorded with variant info.
        """
        ab_test = PromptABTest()
        
        with patch.object(ab_test, '_get_session', new_callable=AsyncMock) as mock_session:
            mock_ctx = AsyncMock()
            mock_ctx.add = MagicMock()
            mock_ctx.get = AsyncMock(return_value=MagicMock(business_type="retail", city="Mumbai"))
            mock_session.return_value.__aenter__ = AsyncMock(return_value=mock_ctx)
            mock_session.return_value.__aexit__ = AsyncMock(return_value=False)
            
            outcome = {"revenue": 100.0, "spend": 20.0, "clicks": 10, "impressions": 100, "conversions": 2}
            await ab_test.record_prompt_result(123, "basic", outcome)
            
            assert mock_ctx.add.called

    @pytest.mark.asyncio
    async def test_gets_variant_performance(self):
        """
        BEHAVIOR_ID: PROMPT_007
        BEHAVIOR: Must retrieve performance metrics per variant.
        """
        ab_test = PromptABTest()
        
        with patch.object(ab_test, '_get_session', new_callable=AsyncMock) as mock_session:
            mock_ctx = AsyncMock()
            mock_ctx.execute = AsyncMock()
            mock_result = MagicMock()
            row = MagicMock(avg_roas=5.0, avg_conv_rate=0.05, avg_ctr=0.1, sample_size=15, roas_stddev=1.0)
            mock_result.fetchone.return_value = row
            mock_ctx.execute.return_value = mock_result
            
            mock_session.return_value.__aenter__ = AsyncMock(return_value=mock_ctx)
            mock_session.return_value.__aexit__ = AsyncMock(return_value=False)
            
            result = await ab_test.get_variant_performance("campaign_generation", min_samples=10)
            
            assert result is not None
            assert "variants" in result


# ============================================================================
# D. DEPENDENCY INJECTION
# ============================================================================

class TestDependencyInjection:
    """CRITICAL: DI support for testability."""

    def test_accepts_config_injection(self):
        """
        BEHAVIOR_ID: PROMPT_008
        BEHAVIOR: Must accept config with injected dependencies.
        """
        config = PromptOptimizerConfig(
            session_provider=lambda: MagicMock(),
            test_mode=True
        )
        ab_test = PromptABTest(config=config)
        
        assert ab_test.config is not None
        assert ab_test.config.test_mode is True

    def test_uses_default_config_when_none(self):
        """
        BEHAVIOR_ID: PROMPT_009
        BEHAVIOR: Must use default config when none provided.
        """
        ab_test = PromptABTest()
        
        assert ab_test.config is not None


# ============================================================================
# E. CONTRACT TESTS
# ============================================================================

class TestContractCompliance:
    """API contract stability."""

    def test_variant_render_returns_string(self):
        """
        BEHAVIOR_ID: PROMPT_010
        BEHAVIOR: render() must return string.
        """
        variant = PromptVariant(name="test", version=1, template="Hello {name}")
        
        result = variant.render(name="World")
        assert isinstance(result, str)

    def test_prompt_variant_has_required_fields(self):
        """
        BEHAVIOR_ID: PROMPT_011
        BEHAVIOR: Variant must have required attributes.
        """
        variant = PromptVariant(
            name="test",
            version=1,
            template="Test template",
            description="Test description"
        )
        
        assert hasattr(variant, 'name')
        assert hasattr(variant, 'version')
        assert hasattr(variant, 'template')
