"""Unit tests for SLO Definitions."""

from backend.services.slo_definitions import (
    RiskLevel,
    SLI,
    SLO,
    CAMPAIGN_GENERATION_SLO,
    API_GATEWAY_SLO,
    LLM_SERVICE_SLO,
)


def test_risk_level_enum():
    """Verify RiskLevel enum values."""
    assert RiskLevel.LOW.value == "low"
    assert RiskLevel.CRITICAL.value == "critical"


def test_sli_slo_dataclasses():
    """Test manual instantiation of SLI and SLO."""
    sli = SLI(
        name="test_sli", description="desc", target_value=0.9, measurement_window="1d"
    )
    assert sli.name == "test_sli"

    slo = SLO(name="test_slo", slis=[sli], error_budget=0.1)
    assert slo.name == "test_slo"
    assert len(slo.slis) == 1


def test_predefined_slos():
    """Verify the predefined SLO constants."""
    # Campaign Generation
    assert CAMPAIGN_GENERATION_SLO.name == "Campaign Generation Service"
    assert len(CAMPAIGN_GENERATION_SLO.slis) == 3
    assert CAMPAIGN_GENERATION_SLO.error_budget == 0.005

    # API Gateway
    assert API_GATEWAY_SLO.name == "API Gateway"
    assert len(API_GATEWAY_SLO.slis) == 3

    # LLM Service
    assert LLM_SERVICE_SLO.name == "LLM Service (Gemini)"
    assert len(LLM_SERVICE_SLO.slis) == 2
