"""Unit tests for prompt_optimizer module with DI support."""

import pytest
from datetime import datetime
from unittest.mock import MagicMock

from apps.backend.domain.ai.prompt_optimizer import (
    PromptABTest,
    PromptOptimizerConfig,
    PromptVariant,
)


class MockSession:
    """Mock database session for testing."""

    def __init__(self):
        self.committed = False
        self.added = []
        self.queries = []
        self._context_entered = False

    async def get(self, model, id):
        mock_campaign = MagicMock()
        mock_campaign.business_type = "retail"
        mock_campaign.city = "mumbai"
        return mock_campaign

    async def execute(self, query):
        """Mock execute — fetchone must be a MagicMock (sync), NOT AsyncMock.

        SQLAlchemy's Result.fetchone() is synchronous. Using AsyncMock causes
        `result.fetchone()` to return a coroutine instead of the row, leading to
        AttributeError: 'coroutine' object has no attribute 'sample_size'.
        """
        self.queries.append(query)
        result = MagicMock()
        row = MagicMock()
        row.sample_size = 15
        row.avg_roas = 2.5
        row.avg_conv_rate = 0.15
        row.avg_ctr = 0.05
        row.roas_stddev = 0.5
        result.fetchone = MagicMock(
            return_value=row
        )  # FIX: sync MagicMock, not AsyncMock
        return result

    async def commit(self):
        self.committed = True

    async def refresh(self, obj):
        obj.id = 1

    def add(self, obj):
        self.added.append(obj)

    async def __aenter__(self):
        self._context_entered = True
        return self

    async def __aexit__(self, *args):
        self._context_entered = False
        return False

    def __await__(self):
        async def _await_impl():
            return self

        return _await_impl().__await__()


def mock_session_provider():
    return MockSession()


class TestPromptOptimizerConfig:
    @pytest.mark.timeout(5)
    def test_prompt_optimizer_default_config(self):
        """Test default configuration values."""
        config = PromptOptimizerConfig()
        assert config.session_provider is None
        assert config.now_fn is None
        assert config.hash_fn is None
        assert config.test_mode is False

    @pytest.mark.timeout(5)
    def test_prompt_optimizer_custom_config(self):
        """Test custom configuration values."""
        fixed_time = datetime(2024, 1, 1, 12, 0, 0)
        config = PromptOptimizerConfig(
            session_provider=mock_session_provider,
            now_fn=lambda: fixed_time,
            hash_fn=lambda s: 42,
            test_mode=True,
        )
        assert config.session_provider is mock_session_provider
        assert config.test_mode is True


class TestPromptVariant:
    def test_variant_creation(self):
        variant = PromptVariant(
            name="test_variant", version=1, template="Hello {name}!", description="Test"
        )
        assert variant.name == "test_variant"
        assert variant.version == 1

    def test_render_success(self):
        variant = PromptVariant(
            name="test", version=1, template="Hello {name}! You are {age} years old."
        )
        assert (
            variant.render(name="Alice", age="30")
            == "Hello Alice! You are 30 years old."
        )

    def test_render_missing_key_returns_template(self):
        variant = PromptVariant(name="test", version=1, template="Hello {name}!")
        assert variant.render() == "Hello {name}!"


class TestPromptABTestInitialization:
    @pytest.mark.timeout(5)
    def test_prompt_abtest_default_initialization(self):
        optimizer = PromptABTest()
        assert optimizer.active_tests == {}
        assert isinstance(optimizer.config, PromptOptimizerConfig)

    def test_custom_config_initialization(self):
        config = PromptOptimizerConfig(test_mode=True)
        optimizer = PromptABTest(config)
        assert optimizer.config is config


class TestDIHelpers:
    def test_now_with_default(self):
        optimizer = PromptABTest()
        result = optimizer._now()
        assert isinstance(result, datetime)
        assert (datetime.utcnow() - result).total_seconds() < 1

    def test_now_with_custom_function(self):
        fixed_time = datetime(2024, 6, 15, 10, 30, 0)
        config = PromptOptimizerConfig(now_fn=lambda: fixed_time)
        assert PromptABTest(config)._now() == fixed_time

    def test_calculate_hash_default(self):
        result = PromptABTest()._calculate_hash("test_input")
        assert isinstance(result, int) and result > 0

    def test_calculate_hash_custom(self):
        config = PromptOptimizerConfig(hash_fn=lambda s: len(s) * 100)
        assert PromptABTest(config)._calculate_hash("hello") == 500

    @pytest.mark.asyncio
    async def test_get_session_default(self):
        assert hasattr(PromptABTest(), "_get_session")

    @pytest.mark.asyncio
    async def test_get_session_custom(self):
        mock_session = MockSession()
        config = PromptOptimizerConfig(session_provider=lambda: mock_session)
        result = await PromptABTest(config)._get_session()
        assert result is mock_session


class TestGetVariantForTest:
    VALID = ["basic", "cultural_deep", "competitive_urgency"]

    def test_get_variant_for_existing_test(self):
        v = PromptABTest().get_variant_for_test("campaign_generation", "retail")
        assert v is not None and v.name in self.VALID

    def test_get_variant_consistency(self):
        opt = PromptABTest()
        assert (
            opt.get_variant_for_test("campaign_generation", "retail").name
            == opt.get_variant_for_test("campaign_generation", "retail").name
        )

    def test_get_variant_different_business_types(self):
        opt = PromptABTest()
        assert (
            opt.get_variant_for_test("campaign_generation", "retail").name in self.VALID
        )
        assert (
            opt.get_variant_for_test("campaign_generation", "food").name in self.VALID
        )

    def test_get_variant_force_variant(self):
        v = PromptABTest().get_variant_for_test(
            "campaign_generation", "retail", force_variant="basic"
        )
        assert v.name == "basic"

    def test_get_variant_force_invalid_fallback(self):
        v = PromptABTest().get_variant_for_test(
            "campaign_generation", "retail", force_variant="nonexistent"
        )
        assert v.name in self.VALID

    def test_get_variant_nonexistent_test(self):
        with pytest.raises(ValueError, match="No variants found"):
            PromptABTest().get_variant_for_test("nonexistent_test", "retail")


class TestGetAllVariants:
    def test_get_all_variants_existing_test(self):
        variants = PromptABTest().get_all_variants("campaign_generation")
        assert len(variants) == 3 and all(
            isinstance(v, PromptVariant) for v in variants
        )

    def test_get_all_variants_nonexistent_test(self):
        assert PromptABTest().get_all_variants("nonexistent") == []


class TestGetWinningVariant:
    def test_get_winning_variant_empty(self):
        assert PromptABTest().get_winning_variant("campaign_generation") is None

    def test_get_winning_variant_set(self):
        opt = PromptABTest()
        opt.active_tests["campaign_generation"] = "cultural_deep"
        assert opt.get_winning_variant("campaign_generation") == "cultural_deep"


class TestRecordPromptResult:
    @pytest.mark.asyncio
    async def test_record_result_success(self):
        mock_session = MockSession()
        config = PromptOptimizerConfig(session_provider=lambda: mock_session)
        optimizer = PromptABTest(config)
        outcome = {
            "revenue": 1000.0,
            "spend": 500.0,
            "clicks": 100,
            "conversions": 10,
            "impressions": 1000,
        }
        result = await optimizer.record_prompt_result(1, "basic", outcome)
        assert result == 1
        assert mock_session.committed is True
        assert len(mock_session.added) == 1

    @pytest.mark.asyncio
    async def test_record_result_with_custom_time(self):
        mock_session = MockSession()
        fixed_time = datetime(2024, 1, 1, 12, 0, 0)
        config = PromptOptimizerConfig(
            session_provider=lambda: mock_session, now_fn=lambda: fixed_time
        )
        outcome = {
            "revenue": 1000,
            "spend": 500,
            "clicks": 100,
            "conversions": 10,
            "impressions": 1000,
        }
        await PromptABTest(config).record_prompt_result(1, "basic", outcome)
        assert mock_session.added[0].timestamp == fixed_time


class TestGetVariantPerformance:
    @pytest.mark.asyncio
    async def test_get_performance_with_sufficient_samples(self):
        config = PromptOptimizerConfig(session_provider=lambda: MockSession())
        result = await PromptABTest(config).get_variant_performance(
            "campaign_generation", min_samples=10
        )
        assert "variants" in result and "winner" in result and "test_status" in result

    @pytest.mark.asyncio
    async def test_get_performance_insufficient_data(self):
        mock_session = MockSession()

        async def custom_execute(query):
            result = MagicMock()
            row = MagicMock()
            row.sample_size = 5
            row.avg_roas = None
            result.fetchone = MagicMock(return_value=row)
            return result

        mock_session.execute = custom_execute
        config = PromptOptimizerConfig(session_provider=lambda: mock_session)
        result = await PromptABTest(config).get_variant_performance(
            "campaign_generation", min_samples=10
        )
        assert "variants" in result
        for variant_data in result["variants"].values():
            assert variant_data["status"] == "insufficient_data"


class TestCalculateConfidenceInterval:
    def test_confidence_interval_normal_case(self):
        result = PromptABTest()._calculate_confidence_interval(
            mean=2.5, stddev=0.5, n=100
        )
        assert isinstance(result, tuple) and len(result) == 2
        assert result[0] < result[1] and result[0] < 2.5 < result[1]

    def test_confidence_interval_low_sample_size(self):
        assert PromptABTest()._calculate_confidence_interval(
            mean=2.5, stddev=0.5, n=1
        ) == (2.5, 2.5)

    def test_confidence_interval_zero_stddev(self):
        assert PromptABTest()._calculate_confidence_interval(
            mean=2.5, stddev=0, n=100
        ) == (2.5, 2.5)


class TestIntegration:
    def test_variant_selection_and_rendering(self):
        variant = PromptABTest().get_variant_for_test("campaign_generation", "retail")
        context = {
            "city": "Mumbai",
            "festival": "Diwali",
            "business_type": "Retail",
            "budget": 50000,
            "language": "Hindi",
            "tone": "friendly",
            "festival_uplift": 25,
            "cultural_tone": "traditional",
        }
        result = variant.render(**context)
        assert "Mumbai" in result or "{city}" in result


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
