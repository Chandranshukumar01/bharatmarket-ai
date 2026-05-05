"""Unit tests for AI Governance."""

from datetime import datetime
import pytest
from unittest.mock import patch

from apps.backend.services.ai_governance import (
    AIGovernanceFramework,
    ModelDeployment,
    RiskLevel
)


@pytest.fixture
def framework():
    return AIGovernanceFramework()


def test_register_deployment(framework):
    """Test model deployment registration."""
    deployment = ModelDeployment(
        model_name="test-model",
        version="1.0",
        deployment_date=datetime.utcnow(),
        risk_level=RiskLevel.LOW,
        owner="test-owner",
        approved_by="test-approver",
        monitoring_enabled=True
    )
    
    framework.register_deployment(deployment)
    
    assert "test-model" in framework.deployments
    assert len(framework.audit_log) == 1
    assert framework.audit_log[0]["event"] == "model_registered"
    assert framework.audit_log[0]["model"] == "test-model"


def test_conduct_risk_assessment_low(framework):
    """Test risk assessment for low risk model."""
    # Mock all check methods to return True for low risk
    with patch.object(framework, '_check_data_quality', return_value=True), \
         patch.object(framework, '_check_robustness', return_value=True), \
         patch.object(framework, '_check_transparency', return_value=True), \
         patch.object(framework, '_check_human_oversight', return_value=True):
        
        result = framework.conduct_risk_assessment("test-model")
        assert result["risk_level"] == "low"
        assert len(result["recommendations"]) == 0


def test_generate_recommendations(framework):
    """Test recommendation generation for failed checks."""
    checks = {
        "data_quality": False,
        "robustness": False,
        "transparency": True,
        "human_oversight": True,
    }
    
    recs = framework._generate_recommendations(checks)
    assert len(recs) == 2
    assert "Improve training data quality and bias testing" in recs
    assert "Implement adversarial testing" in recs


def test_risk_levels(framework):
    """Test risk level calculation mapping based on failed checks."""
    # Mock checks to fail all
    def mock_fail(*args):
        return False
    
    framework._check_data_quality = mock_fail
    framework._check_robustness = mock_fail
    framework._check_transparency = mock_fail
    framework._check_human_oversight = mock_fail
    
    result = framework.conduct_risk_assessment("fail-model")
    assert result["risk_level"] == "critical"
    
    # Fail 2 checks
    framework._check_transparency = lambda x: True
    framework._check_human_oversight = lambda x: True
    result = framework.conduct_risk_assessment("fail-half-model")
    assert result["risk_level"] == "high"

    # Fail 1 check
    framework._check_robustness = lambda x: True
    result = framework.conduct_risk_assessment("fail-one-model")
    assert result["risk_level"] == "medium"
