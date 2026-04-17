import pytest
from unittest.mock import MagicMock, AsyncMock, patch
from backend.services.prompt_optimizer import (
    PromptVariant,
    PromptABTest,
    get_prompt_optimizer,
)


@pytest.fixture
def prompt_ab_test():
    return PromptABTest()


@pytest.fixture
def mock_db_session():
    mock_session = AsyncMock()
    mock_cm = MagicMock()
    mock_cm.__aenter__.return_value = mock_session
    mock_cm.__aexit__.return_value = None

    with patch(
        "backend.services.prompt_optimizer.get_async_session", return_value=mock_cm
    ):
        yield mock_session


def test_prompt_variant_render():
    variant = PromptVariant(name="test", version=1, template="Hello {name}")
    assert variant.render(name="World") == "Hello World"

    # Missing key handling
    assert variant.render() == "Hello {name}"


def test_get_variant_for_test_basic(prompt_ab_test):
    v = prompt_ab_test.get_variant_for_test("campaign_generation", "Retail")
    assert isinstance(v, PromptVariant)
    assert v.name in ["basic", "cultural_deep", "competitive_urgency"]


def test_get_variant_for_test_consistency(prompt_ab_test):
    v1 = prompt_ab_test.get_variant_for_test("campaign_generation", "Retail")
    v2 = prompt_ab_test.get_variant_for_test("campaign_generation", "Retail")
    assert v1.name == v2.name


def test_get_variant_for_test_distribution(prompt_ab_test):
    variants = set()
    for i in range(20):
        v = prompt_ab_test.get_variant_for_test("campaign_generation", f"Type_{i}")
        variants.add(v.name)
    assert len(variants) > 1


def test_get_variant_for_test_forced(prompt_ab_test):
    v = prompt_ab_test.get_variant_for_test(
        "campaign_generation", "Retail", force_variant="cultural_deep"
    )
    assert v.name == "cultural_deep"

    # Non-existent forced variant
    v2 = prompt_ab_test.get_variant_for_test(
        "campaign_generation", "Retail", force_variant="invalid"
    )
    assert v2.name in ["basic", "cultural_deep", "competitive_urgency"]


def test_get_all_variants(prompt_ab_test):
    variants = prompt_ab_test.get_all_variants("campaign_generation")
    assert len(variants) == 3
    assert prompt_ab_test.get_all_variants("invalid") == []


@pytest.mark.asyncio
async def test_record_prompt_result_success(prompt_ab_test, mock_db_session):
    mock_campaign = MagicMock()
    mock_campaign.business_type = "Retail"
    mock_campaign.city = "Jaipur"
    mock_db_session.get.return_value = mock_campaign

    outcome = {
        "revenue": 1000,
        "spend": 200,
        "clicks": 100,
        "conversions": 10,
        "impressions": 1000,
    }

    with patch(
        "backend.services.prompt_optimizer.PromptTestResult"
    ) as MockResult, patch(
        "backend.services.prompt_optimizer.CampaignRun"
    ) as MockCampaignRun:
        MockResult.__name__ = "PromptTestResult"
        MockResult.return_value.id = 1
        MockCampaignRun.__name__ = "CampaignRun"

        result_id = await prompt_ab_test.record_prompt_result(123, "basic", outcome)

    assert result_id == 1
    mock_db_session.add.assert_called_once()
    mock_db_session.commit.assert_called_once()

    _, kwargs = MockResult.call_args
    assert kwargs["roas"] == 5.0
    assert kwargs["conversion_rate"] == 0.1
    assert kwargs["ctr"] == 0.1


@pytest.mark.asyncio
async def test_record_prompt_result_campaign_not_found(prompt_ab_test, mock_db_session):
    mock_db_session.get.return_value = None
    with patch("backend.services.prompt_optimizer.CampaignRun") as MockCampaignRun:
        MockCampaignRun.__name__ = "CampaignRun"
        result_id = await prompt_ab_test.record_prompt_result(123, "basic", {})
    assert result_id is None


@pytest.mark.asyncio
async def test_record_prompt_result_error(prompt_ab_test, mock_db_session):
    mock_db_session.get.side_effect = Exception("DB Error")
    result_id = await prompt_ab_test.record_prompt_result(123, "basic", {})
    assert result_id is None


@pytest.mark.asyncio
async def test_get_variant_performance_success(prompt_ab_test, mock_db_session):
    mock_row = MagicMock()
    mock_row.avg_roas = 2.5
    mock_row.avg_conv_rate = 0.05
    mock_row.avg_ctr = 0.02
    mock_row.sample_size = 15
    mock_row.roas_stddev = 0.5

    mock_execute_result = MagicMock()
    mock_execute_result.fetchone.return_value = mock_row
    mock_db_session.execute.return_value = mock_execute_result

    with patch("backend.services.db_models.PromptTestResult") as MockResult:
        MockResult.__name__ = "PromptTestResult"
        perf = await prompt_ab_test.get_variant_performance(
            "campaign_generation", min_samples=10
        )

    assert perf["test_id"] == "campaign_generation"
    assert "basic" in perf["variants"]
    assert perf["variants"]["basic"]["avg_roas"] == 2.5
    assert perf["winner"]["name"] == "basic"


@pytest.mark.asyncio
async def test_get_variant_performance_insufficient(prompt_ab_test, mock_db_session):
    mock_row = MagicMock()
    mock_row.sample_size = 5
    mock_execute_result = MagicMock()
    mock_execute_result.fetchone.return_value = mock_row
    mock_db_session.execute.return_value = mock_execute_result

    with patch("backend.services.db_models.PromptTestResult") as MockResult:
        MockResult.__name__ = "PromptTestResult"
        perf = await prompt_ab_test.get_variant_performance(
            "campaign_generation", min_samples=10
        )

    assert perf["variants"]["basic"]["status"] == "insufficient_data"
    assert perf["winner"] is None


@pytest.mark.asyncio
async def test_get_variant_performance_error(prompt_ab_test, mock_db_session):
    mock_db_session.execute.side_effect = Exception("DB Error")
    with patch("backend.services.db_models.PromptTestResult") as MockResult:
        MockResult.__name__ = "PromptTestResult"
        res = await prompt_ab_test.get_variant_performance("campaign_generation")
    assert "error" in res


def test_confidence_interval(prompt_ab_test):
    low, high = prompt_ab_test._calculate_confidence_interval(2.0, 0.5, 100)
    assert low == 1.9
    assert high == 2.1
    assert prompt_ab_test._calculate_confidence_interval(2.0, 0.5, 1) == (2.0, 2.0)


def test_get_winning_variant(prompt_ab_test):
    prompt_ab_test.active_tests["test1"] = "variantA"
    assert prompt_ab_test.get_winning_variant("test1") == "variantA"
    assert prompt_ab_test.get_winning_variant("invalid") is None


def test_get_prompt_optimizer():
    import backend.services.prompt_optimizer

    backend.services.prompt_optimizer._prompt_optimizer = None
    o1 = get_prompt_optimizer()
    o2 = get_prompt_optimizer()
    assert o1 is o2
