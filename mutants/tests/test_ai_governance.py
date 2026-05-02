from datetime import datetime
from backend.services.ai_governance import (
    AIGovernanceFramework,
    ModelDeployment,
    RiskLevel,
)


def test_register_deployment_success():
    """Verify that a model can be registered and appears in audit logs."""
    gov = AIGovernanceFramework()
    deployment = ModelDeployment(
        model_name="test-model",
        version="1.0",
        deployment_date=datetime.utcnow(),
        risk_level=RiskLevel.LOW,
        owner="test-owner",
        approved_by="test-approver",
        monitoring_enabled=True,
    )

    gov.register_deployment(deployment)

    assert "test-model" in gov.deployments
    assert gov.deployments["test-model"].version == "1.0"
    assert len(gov.audit_log) == 1
    assert gov.audit_log[0]["event"] == "model_registered"
    assert gov.audit_log[0]["model"] == "test-model"


def test_risk_assessment_mapping():
    """Verify risk levels are correctly assigned based on failed checks."""
    gov = AIGovernanceFramework()

    # Mock checks to simulate different failure counts
    def mock_check_fail(model_name):
        return False

    def mock_check_pass(model_name):
        return True

    # 0 fails -> LOW
    gov._check_data_quality = mock_check_pass
    gov._check_robustness = mock_check_pass
    gov._check_transparency = mock_check_pass
    gov._check_human_oversight = mock_check_pass
    assert gov.conduct_risk_assessment("m1")["risk_level"] == RiskLevel.LOW.value

    # 1 fail -> MEDIUM
    gov._check_data_quality = mock_check_fail
    assert gov.conduct_risk_assessment("m2")["risk_level"] == RiskLevel.MEDIUM.value

    # 2 fails -> HIGH
    gov._check_robustness = mock_check_fail
    assert gov.conduct_risk_assessment("m3")["risk_level"] == RiskLevel.HIGH.value

    # 3+ fails -> CRITICAL
    gov._check_transparency = mock_check_fail
    assert gov.conduct_risk_assessment("m4")["risk_level"] == RiskLevel.CRITICAL.value


def test_generate_recommendations():
    """Verify specific recommendations are triggered by check failures."""
    gov = AIGovernanceFramework()

    checks = {
        "data_quality": False,
        "robustness": True,
        "transparency": False,
        "human_oversight": True,
    }

    recommendations = gov._generate_recommendations(checks)

    assert len(recommendations) == 2
    assert "Improve training data quality" in recommendations[0]
    assert "Create model documentation" in recommendations[1]
