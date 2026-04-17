"""Tests for governance.py (backend/domain/ai/governance.py).

AI Governance Framework for responsible AI deployment tests.
"""
import pytest
from datetime import datetime, timezone

from backend.domain.ai.governance import (
    COMPLIANCE_THRESHOLDS,
    RiskLevel,
    ModelDeployment,
    AIGovernanceFramework,
)


@pytest.mark.unit
def test_compliance_thresholds_defined():
    """Test COMPLIANCE_THRESHOLDS are defined."""
    assert "data_quality_days" in COMPLIANCE_THRESHOLDS
    assert "max_error_rate" in COMPLIANCE_THRESHOLDS
    assert "required_bias_tests" in COMPLIANCE_THRESHOLDS
    assert COMPLIANCE_THRESHOLDS["data_quality_days"] == 90
    assert COMPLIANCE_THRESHOLDS["max_error_rate"] == 0.05


@pytest.mark.unit
def test_risk_level_enum():
    """Test RiskLevel enum values."""
    assert RiskLevel.LOW.value == "low"
    assert RiskLevel.MEDIUM.value == "medium"
    assert RiskLevel.HIGH.value == "high"
    assert RiskLevel.CRITICAL.value == "critical"


@pytest.mark.unit
def test_model_deployment_creation():
    """Test ModelDeployment dataclass."""
    deployment = ModelDeployment(
        model_name="campaign_generator",
        version="1.2.0",
        deployment_date=datetime.now(timezone.utc),
        risk_level=RiskLevel.MEDIUM,
        owner="ai_team",
        approved_by="cto",
        monitoring_enabled=True
    )
    
    assert deployment.model_name == "campaign_generator"
    assert deployment.version == "1.2.0"
    assert deployment.risk_level == RiskLevel.MEDIUM
    assert deployment.monitoring_enabled is True


@pytest.mark.unit
def test_governance_framework_init():
    """Test AIGovernanceFramework initialization."""
    framework = AIGovernanceFramework()
    
    assert hasattr(framework, 'deployments')
    assert hasattr(framework, 'audit_log')
    assert isinstance(framework.deployments, dict)
    assert isinstance(framework.audit_log, list)


@pytest.mark.unit
def test_register_deployment():
    """Test registering model deployment."""
    framework = AIGovernanceFramework()
    
    deployment = ModelDeployment(
        model_name="test_model",
        version="1.0.0",
        deployment_date=datetime.now(timezone.utc),
        risk_level=RiskLevel.LOW,
        owner="team_a",
        approved_by="lead",
        monitoring_enabled=True
    )
    
    framework.register_deployment(deployment)
    
    assert "test_model" in framework.deployments
    assert len(framework.audit_log) == 1


@pytest.mark.unit
def test_get_deployment():
    """Test getting deployment info."""
    framework = AIGovernanceFramework()
    
    deployment = ModelDeployment(
        model_name="campaign_gen",
        version="2.0.0",
        deployment_date=datetime.now(timezone.utc),
        risk_level=RiskLevel.MEDIUM,
        owner="ml_team",
        approved_by="director",
        monitoring_enabled=True
    )
    
    framework.register_deployment(deployment)
    
    result = framework.get_deployment("campaign_gen")
    assert result is not None
    assert result.version == "2.0.0"


@pytest.mark.unit
def test_get_deployment_not_found():
    """Test getting non-existent deployment."""
    framework = AIGovernanceFramework()
    
    result = framework.get_deployment("nonexistent")
    assert result is None


@pytest.mark.unit
def test_validate_deployment_compliant():
    """Test validating compliant deployment."""
    framework = AIGovernanceFramework()
    
    deployment = ModelDeployment(
        model_name="compliant_model",
        version="1.0.0",
        deployment_date=datetime.now(timezone.utc),
        risk_level=RiskLevel.LOW,
        owner="team",
        approved_by="manager",
        monitoring_enabled=True
    )
    
    is_valid, issues = framework.validate_deployment(deployment)
    
    assert isinstance(is_valid, bool)
    assert isinstance(issues, list)


@pytest.mark.unit
def test_log_audit_event():
    """Test logging audit event."""
    framework = AIGovernanceFramework()
    
    framework.log_audit_event("test_event", {"detail": "test"})
    
    assert len(framework.audit_log) == 1
    assert framework.audit_log[0]["event"] == "test_event"


@pytest.mark.unit
def test_get_audit_log():
    """Test getting audit log."""
    framework = AIGovernanceFramework()
    
    framework.log_audit_event("event1", {})
    framework.log_audit_event("event2", {})
    
    log = framework.get_audit_log()
    assert len(log) == 2


@pytest.mark.unit
def test_check_compliance_status():
    """Test checking compliance status."""
    framework = AIGovernanceFramework()
    
    deployment = ModelDeployment(
        model_name="compliance_test",
        version="1.0.0",
        deployment_date=datetime.now(timezone.utc),
        risk_level=RiskLevel.LOW,
        owner="team",
        approved_by="manager",
        monitoring_enabled=True
    )
    
    framework.register_deployment(deployment)
    
    status = framework.check_compliance_status("compliance_test")
    
    assert isinstance(status, dict)
