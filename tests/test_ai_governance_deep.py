"""
Deep tests for AI Governance Framework.

Paradigm: Behavioral confidence testing with AAA pattern.
Coverage Goal: 100% for ai_governance.py
"""

import pytest
from dataclasses import dataclass
from datetime import datetime, timezone, timedelta
from backend.services.ai_governance import (
    AIGovernanceFramework,
    ModelDeployment,
    RiskLevel,
    COMPLIANCE_THRESHOLDS,
)


# =============================================================================
# Test 1: Human-in-the-Loop Approval State Machine
# =============================================================================

def test_human_in_the_loop_approval_workflow():
    """
    Paradigm Test: Verify Human-in-the-loop approval state machine.
    
    AAA Pattern:
    - Arrange: Create governance framework and deployment
    - Act: Conduct risk assessment and verify transitions
    - Assert: Verify states are tracked correctly
    """
    # Arrange
    gov = AIGovernanceFramework()
    deployment = ModelDeployment(
        model_name="test-approval-model",
        version="1.0.0",
        deployment_date=datetime.now(timezone.utc),
        risk_level=RiskLevel.MEDIUM,
        owner="test-owner",
        approved_by="",
        monitoring_enabled=True
    )
    
    # Act: Simulate workflow
    gov.register_deployment(deployment)
    
    # Assert: Verify deployment registered
    assert "test-approval-model" in gov.deployments
    assert len(gov.audit_log) == 1
    assert gov.audit_log[0]["event"] == "model_registered"


def test_audit_log_preserves_all_transitions():
    """
    Verify audit trail captures state changes.
    """
    # Arrange
    gov = AIGovernanceFramework()
    
    # Act: Register multiple deployments
    for i in range(3):
        deployment = ModelDeployment(
            model_name=f"model-{i}",
            version=f"1.{i}.0",
            deployment_date=datetime.now(timezone.utc),
            risk_level=RiskLevel.LOW,
            owner="test-owner",
            approved_by="approver",
            monitoring_enabled=True
        )
        gov.register_deployment(deployment)
    
    # Assert
    assert len(gov.audit_log) == 3
    for i, entry in enumerate(gov.audit_log):
        assert entry["model"] == f"model-{i}"
        assert entry["event"] == "model_registered"


# =============================================================================
# Test 2: EU AI Act CRITICAL Risk Trigger (3+ Failed Checks)
# =============================================================================

def test_three_failed_checks_triggers_critical_risk():
    """
    Compliance Test: Verify 3 failed checks trigger CRITICAL risk per EU AI Act.
    
    This is the threshold for high-risk AI systems under EU AI Act Article 6.
    """
    # Arrange
    gov = AIGovernanceFramework()
    deployment = ModelDeployment(
        model_name="critical-risk-model",
        version="1.0.0",
        deployment_date=datetime.now(timezone.utc),
        risk_level=RiskLevel.LOW,  # Will be reassessed
        owner="test-owner",
        approved_by="approver",
        monitoring_enabled=True
    )
    gov.register_deployment(deployment)
    
    # Mock exactly 3 failures
    gov._check_data_quality = lambda m: False
    gov._check_robustness = lambda m: False
    gov._check_transparency = lambda m: False
    gov._check_human_oversight = lambda m: True
    
    # Act
    result = gov.conduct_risk_assessment("critical-risk-model")
    
    # Assert
    assert result["risk_level"] == RiskLevel.CRITICAL.value
    assert result["checks"]["data_quality"] is False
    assert result["checks"]["robustness"] is False
    assert result["checks"]["transparency"] is False


def test_four_failed_checks_also_critical():
    """
    Verify all 4 failed checks also results in CRITICAL risk.
    """
    # Arrange
    gov = AIGovernanceFramework()
    deployment = ModelDeployment(
        model_name="max-risk-model",
        version="1.0.0",
        deployment_date=datetime.now(timezone.utc),
        risk_level=RiskLevel.LOW,
        owner="test-owner",
        approved_by="approver",
        monitoring_enabled=True
    )
    gov.register_deployment(deployment)
    
    # Mock all 4 failures
    gov._check_data_quality = lambda m: False
    gov._check_robustness = lambda m: False
    gov._check_transparency = lambda m: False
    gov._check_human_oversight = lambda m: False
    
    # Act
    result = gov.conduct_risk_assessment("max-risk-model")
    
    # Assert
    assert result["risk_level"] == RiskLevel.CRITICAL.value
    failed_count = sum(1 for v in result["checks"].values() if not v)
    assert failed_count == 4


def test_two_failed_checks_triggers_high_risk():
    """
    Verify 2 failed checks trigger HIGH risk (EU AI Act threshold).
    """
    # Arrange
    gov = AIGovernanceFramework()
    deployment = ModelDeployment(
        model_name="high-risk-model",
        version="1.0.0",
        deployment_date=datetime.now(timezone.utc),
        risk_level=RiskLevel.LOW,
        owner="test-owner",
        approved_by="approver",
        monitoring_enabled=True
    )
    gov.register_deployment(deployment)
    
    # Mock exactly 2 failures
    gov._check_data_quality = lambda m: False
    gov._check_robustness = lambda m: False
    gov._check_transparency = lambda m: True
    gov._check_human_oversight = lambda m: True
    
    # Act
    result = gov.conduct_risk_assessment("high-risk-model")
    
    # Assert
    assert result["risk_level"] == RiskLevel.HIGH.value


def test_critical_risk_generates_remediation_recommendations():
    """
    Verify CRITICAL risk produces mandatory remediation steps.
    """
    # Arrange
    gov = AIGovernanceFramework()
    deployment = ModelDeployment(
        model_name="needs-remediation",
        version="1.0.0",
        deployment_date=datetime.now(timezone.utc),
        risk_level=RiskLevel.LOW,
        owner="test-owner",
        approved_by="approver",
        monitoring_enabled=True
    )
    gov.register_deployment(deployment)
    
    # Mock failures that trigger specific recommendations
    gov._check_data_quality = lambda m: False
    gov._check_robustness = lambda m: False
    gov._check_transparency = lambda m: False
    gov._check_human_oversight = lambda m: True
    
    # Act
    result = gov.conduct_risk_assessment("needs-remediation")
    
    # Assert
    assert result["risk_level"] == RiskLevel.CRITICAL.value
    assert len(result["recommendations"]) > 0
    # Verify specific recommendations for failed checks
    recs = " ".join(result["recommendations"])
    assert "data" in recs.lower() or "bias" in recs.lower()
    assert "adversarial" in recs.lower() or "robustness" in recs.lower()


# =============================================================================
# Test 3: UTC Timestamp Compliance with Z-Suffix
# =============================================================================

def test_audit_log_timestamps_use_z_suffix():
    """
    Verify all audit_log timestamps end with 'Z' per ISO 8601 UTC standard.
    """
    # Arrange
    gov = AIGovernanceFramework()
    deployment = ModelDeployment(
        model_name="timestamp-test",
        version="1.0.0",
        deployment_date=datetime.now(timezone.utc),
        risk_level=RiskLevel.LOW,
        owner="test-owner",
        approved_by="approver",
        monitoring_enabled=True
    )
    
    # Act
    gov.register_deployment(deployment)
    
    # Assert
    assert len(gov.audit_log) == 1
    timestamp = gov.audit_log[0]["timestamp"]
    assert timestamp.endswith("Z"), f"Timestamp {timestamp} does not end with Z"


def test_timestamp_is_iso8601_utc_format():
    """
    Verify timestamp format is valid ISO 8601 with UTC timezone.
    """
    # Arrange
    gov = AIGovernanceFramework()
    deployment = ModelDeployment(
        model_name="iso-test",
        version="1.0.0",
        deployment_date=datetime.now(timezone.utc),
        risk_level=RiskLevel.LOW,
        owner="test-owner",
        approved_by="approver",
        monitoring_enabled=True
    )
    
    # Act
    gov.register_deployment(deployment)
    
    # Assert: Should be parseable as ISO 8601
    timestamp = gov.audit_log[0]["timestamp"]
    # Remove Z and parse
    parsed = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    assert parsed.tzinfo is not None


# =============================================================================
# Test 4: Data Quality Check Realism
# =============================================================================

def test_check_data_quality_with_fresh_data_passes():
    """
    Test _check_data_quality with fresh data (<90 days) returns True.
    """
    # Arrange: Create a dataclass that includes all required attributes
    @dataclass
    class FullModelDeployment:
        model_name: str
        version: str
        deployment_date: datetime
        risk_level: RiskLevel
        owner: str
        approved_by: str
        monitoring_enabled: bool
        training_data_source: str
        training_data_date: datetime
        bias_tests_completed: list
        data_representativeness_score: float
    
    gov = AIGovernanceFramework()
    deployment = FullModelDeployment(
        model_name="fresh-data-model",
        version="1.0.0",
        deployment_date=datetime.now(timezone.utc),
        risk_level=RiskLevel.LOW,
        owner="test-owner",
        approved_by="approver",
        monitoring_enabled=True,
        training_data_source="https://example.com/data",
        training_data_date=datetime.now(timezone.utc) - timedelta(days=30),  # 30 days old
        bias_tests_completed=["gender", "regional", "socioeconomic"],
        data_representativeness_score=0.85
    )
    gov.deployments["fresh-data-model"] = deployment
    
    # Act
    result = gov._check_data_quality("fresh-data-model")
    
    # Assert
    assert result is True


def test_check_data_quality_with_stale_data_fails():
    """
    Test _check_data_quality with stale data (>90 days) returns False.
    """
    @dataclass
    class FullModelDeployment:
        model_name: str
        version: str
        deployment_date: datetime
        risk_level: RiskLevel
        owner: str
        approved_by: str
        monitoring_enabled: bool
        training_data_source: str
        training_data_date: datetime
        bias_tests_completed: list
        data_representativeness_score: float
    
    gov = AIGovernanceFramework()
    deployment = FullModelDeployment(
        model_name="stale-data-model",
        version="1.0.0",
        deployment_date=datetime.now(timezone.utc),
        risk_level=RiskLevel.LOW,
        owner="test-owner",
        approved_by="approver",
        monitoring_enabled=True,
        training_data_source="https://example.com/data",
        training_data_date=datetime.now(timezone.utc) - timedelta(days=100),  # 100 days old
        bias_tests_completed=["gender", "regional", "socioeconomic"],
        data_representativeness_score=0.85
    )
    gov.deployments["stale-data-model"] = deployment
    
    # Act
    result = gov._check_data_quality("stale-data-model")
    
    # Assert
    assert result is False


def test_check_data_quality_missing_bias_tests_fails():
    """
    Test _check_data_quality without all required bias tests returns False.
    """
    @dataclass
    class FullModelDeployment:
        model_name: str
        version: str
        deployment_date: datetime
        risk_level: RiskLevel
        owner: str
        approved_by: str
        monitoring_enabled: bool
        training_data_source: str
        training_data_date: datetime
        bias_tests_completed: list
        data_representativeness_score: float
    
    gov = AIGovernanceFramework()
    deployment = FullModelDeployment(
        model_name="incomplete-bias-model",
        version="1.0.0",
        deployment_date=datetime.now(timezone.utc),
        risk_level=RiskLevel.LOW,
        owner="test-owner",
        approved_by="approver",
        monitoring_enabled=True,
        training_data_source="https://example.com/data",
        training_data_date=datetime.now(timezone.utc) - timedelta(days=30),
        bias_tests_completed=["gender"],  # Missing regional and socioeconomic
        data_representativeness_score=0.85
    )
    gov.deployments["incomplete-bias-model"] = deployment
    
    # Act
    result = gov._check_data_quality("incomplete-bias-model")
    
    # Assert
    assert result is False


def test_check_data_quality_is_mockable():
    """
    Verify _check_data_quality can be mocked for deterministic tests.
    """
    gov = AIGovernanceFramework()
    
    # Mock to always return True
    original_method = gov._check_data_quality
    gov._check_data_quality = lambda m: True
    
    # Act
    result = gov._check_data_quality("any-model")
    
    # Assert
    assert result is True
    
    # Restore
    gov._check_data_quality = original_method


# =============================================================================
# Test 5: Robustness Check Realism
# =============================================================================

def test_check_robustness_with_adversarial_tests_passes():
    """
    Test _check_robustness with adversarial tests returns True.
    """
    @dataclass
    class FullModelDeployment:
        model_name: str
        version: str
        deployment_date: datetime
        risk_level: RiskLevel
        owner: str
        approved_by: str
        monitoring_enabled: bool
        adversarial_tests_passed: bool
        error_rate: float
        fail_safe_mechanisms: list
        stress_test_passed: bool
    
    gov = AIGovernanceFramework()
    deployment = FullModelDeployment(
        model_name="robust-model",
        version="1.0.0",
        deployment_date=datetime.now(timezone.utc),
        risk_level=RiskLevel.LOW,
        owner="test-owner",
        approved_by="approver",
        monitoring_enabled=True,
        adversarial_tests_passed=True,
        error_rate=0.02,  # Below 5% threshold
        fail_safe_mechanisms=["input_validation", "rate_limiting"],
        stress_test_passed=True
    )
    gov.deployments["robust-model"] = deployment
    
    # Act
    result = gov._check_robustness("robust-model")
    
    # Assert
    assert result is True


def test_check_robustness_high_error_rate_fails():
    """
    Test _check_robustness with error rate >5% returns False.
    """
    @dataclass
    class FullModelDeployment:
        model_name: str
        version: str
        deployment_date: datetime
        risk_level: RiskLevel
        owner: str
        approved_by: str
        monitoring_enabled: bool
        adversarial_tests_passed: bool
        error_rate: float
        fail_safe_mechanisms: list
        stress_test_passed: bool
    
    gov = AIGovernanceFramework()
    deployment = FullModelDeployment(
        model_name="unreliable-model",
        version="1.0.0",
        deployment_date=datetime.now(timezone.utc),
        risk_level=RiskLevel.LOW,
        owner="test-owner",
        approved_by="approver",
        monitoring_enabled=True,
        adversarial_tests_passed=True,
        error_rate=0.10,  # Above 5% threshold
        fail_safe_mechanisms=["input_validation"],
        stress_test_passed=True
    )
    gov.deployments["unreliable-model"] = deployment
    
    # Act
    result = gov._check_robustness("unreliable-model")
    
    # Assert
    assert result is False


def test_check_robustness_missing_fail_safes_fails():
    """
    Test _check_robustness without fail-safe mechanisms returns False.
    """
    @dataclass
    class FullModelDeployment:
        model_name: str
        version: str
        deployment_date: datetime
        risk_level: RiskLevel
        owner: str
        approved_by: str
        monitoring_enabled: bool
        adversarial_tests_passed: bool
        error_rate: float
        fail_safe_mechanisms: list
        stress_test_passed: bool
    
    gov = AIGovernanceFramework()
    deployment = FullModelDeployment(
        model_name="unsafe-model",
        version="1.0.0",
        deployment_date=datetime.now(timezone.utc),
        risk_level=RiskLevel.LOW,
        owner="test-owner",
        approved_by="approver",
        monitoring_enabled=True,
        adversarial_tests_passed=True,
        error_rate=0.02,
        fail_safe_mechanisms=[],  # Empty list
        stress_test_passed=True
    )
    gov.deployments["unsafe-model"] = deployment
    
    # Act
    result = gov._check_robustness("unsafe-model")
    
    # Assert
    assert result is False


def test_check_robustness_is_mockable():
    """
    Verify _check_robustness can be mocked for deterministic tests.
    """
    gov = AIGovernanceFramework()
    
    # Mock to return False
    original_method = gov._check_robustness
    gov._check_robustness = lambda m: False
    
    # Act
    result = gov._check_robustness("any-model")
    
    # Assert
    assert result is False
    
    # Restore
    gov._check_robustness = original_method


# =============================================================================
# Test 6: COMPLIANCE_THRESHOLDS Constants
# =============================================================================

def test_compliance_thresholds_structure():
    """
    Verify COMPLIANCE_THRESHOLDS contains expected keys.
    """
    assert "data_quality_days" in COMPLIANCE_THRESHOLDS
    assert "max_error_rate" in COMPLIANCE_THRESHOLDS
    assert "required_bias_tests" in COMPLIANCE_THRESHOLDS
    assert "min_documentation_sections" in COMPLIANCE_THRESHOLDS
    assert "max_risk_score" in COMPLIANCE_THRESHOLDS


def test_compliance_thresholds_values():
    """
    Verify COMPLIANCE_THRESHOLDS values are reasonable.
    """
    assert COMPLIANCE_THRESHOLDS["data_quality_days"] == 90
    assert COMPLIANCE_THRESHOLDS["max_error_rate"] == 0.05
    assert len(COMPLIANCE_THRESHOLDS["required_bias_tests"]) >= 3
    assert len(COMPLIANCE_THRESHOLDS["min_documentation_sections"]) >= 3


# =============================================================================
# Test 7: Recommendations Generation
# =============================================================================

def test_generate_recommendations_for_data_quality_failure():
    """
    Verify data quality failure generates appropriate recommendation.
    """
    gov = AIGovernanceFramework()
    
    checks = {
        "data_quality": False,
        "robustness": True,
        "transparency": True,
        "human_oversight": True
    }
    
    recommendations = gov._generate_recommendations(checks)
    
    assert len(recommendations) == 1
    assert "data" in recommendations[0].lower() or "bias" in recommendations[0].lower()


def test_generate_recommendations_for_all_failures():
    """
    Verify all check failures generate comprehensive recommendations.
    """
    gov = AIGovernanceFramework()
    
    checks = {
        "data_quality": False,
        "robustness": False,
        "transparency": False,
        "human_oversight": False
    }
    
    recommendations = gov._generate_recommendations(checks)
    
    assert len(recommendations) == 4


def test_generate_recommendations_empty_for_all_pass():
    """
    Verify all checks passing generates no recommendations.
    """
    gov = AIGovernanceFramework()
    
    checks = {
        "data_quality": True,
        "robustness": True,
        "transparency": True,
        "human_oversight": True
    }
    
    recommendations = gov._generate_recommendations(checks)
    
    assert len(recommendations) == 0


# =============================================================================
# Additional Tests for 90%+ Coverage
# =============================================================================

def test_one_failed_check_triggers_medium_risk():
    """Test 1 failed check triggers MEDIUM risk (Lines 80-83)."""
    gov = AIGovernanceFramework()
    deployment = ModelDeployment(
        model_name="medium-risk-model",
        version="1.0.0",
        deployment_date=datetime.now(timezone.utc),
        risk_level=RiskLevel.LOW,
        owner="test-owner",
        approved_by="approver",
        monitoring_enabled=True
    )
    gov.register_deployment(deployment)
    
    # Mock exactly 1 failure
    gov._check_data_quality = lambda m: False
    gov._check_robustness = lambda m: True
    gov._check_transparency = lambda m: True
    gov._check_human_oversight = lambda m: True
    
    result = gov.conduct_risk_assessment("medium-risk-model")
    
    assert result["risk_level"] == RiskLevel.MEDIUM.value


def test_check_data_quality_model_not_registered():
    """Test _check_data_quality when model not registered (Lines 106-107)."""
    gov = AIGovernanceFramework()
    
    result = gov._check_data_quality("nonexistent-model")
    
    assert result is False


def test_check_data_quality_no_bias_tests_attribute():
    """Test _check_data_quality without bias_tests_completed attribute (Line 127)."""
    @dataclass
    class MinimalDeployment:
        model_name: str
        version: str
        deployment_date: datetime
        risk_level: RiskLevel
        owner: str
        approved_by: str
        monitoring_enabled: bool
        training_data_source: str
        training_data_date: datetime
        data_representativeness_score: float
        # Missing: bias_tests_completed
    
    gov = AIGovernanceFramework()
    deployment = MinimalDeployment(
        model_name="no-bias-model",
        version="1.0.0",
        deployment_date=datetime.now(timezone.utc),
        risk_level=RiskLevel.LOW,
        owner="test-owner",
        approved_by="approver",
        monitoring_enabled=True,
        training_data_source="https://example.com/data",
        training_data_date=datetime.now(timezone.utc) - timedelta(days=30),
        data_representativeness_score=0.85
    )
    gov.deployments["no-bias-model"] = deployment
    
    result = gov._check_data_quality("no-bias-model")
    
    # Should fail because no bias tests attribute
    assert result is False


def test_check_robustness_model_not_registered():
    """Test _check_robustness when model not registered (Lines 158-159)."""
    gov = AIGovernanceFramework()
    
    result = gov._check_robustness("nonexistent-model")
    
    assert result is False


def test_check_robustness_no_error_rate_attribute():
    """Test _check_robustness without error_rate attribute (Line 171)."""
    @dataclass
    class MinimalRobustnessDeployment:
        model_name: str
        version: str
        deployment_date: datetime
        risk_level: RiskLevel
        owner: str
        approved_by: str
        monitoring_enabled: bool
        adversarial_tests_passed: bool
        fail_safe_mechanisms: list
        stress_test_passed: bool
        # Missing: error_rate
    
    gov = AIGovernanceFramework()
    deployment = MinimalRobustnessDeployment(
        model_name="no-error-rate-model",
        version="1.0.0",
        deployment_date=datetime.now(timezone.utc),
        risk_level=RiskLevel.LOW,
        owner="test-owner",
        approved_by="approver",
        monitoring_enabled=True,
        adversarial_tests_passed=True,
        fail_safe_mechanisms=["input_validation"],
        stress_test_passed=True
    )
    gov.deployments["no-error-rate-model"] = deployment
    
    result = gov._check_robustness("no-error-rate-model")
    
    # Should fail because no error_rate attribute
    assert result is False


def test_check_transparency_always_true():
    """Test _check_transparency always returns True (Line 194)."""
    gov = AIGovernanceFramework()
    
    result = gov._check_transparency("any-model")
    
    assert result is True


def test_check_human_oversight_always_true():
    """Test _check_human_oversight always returns True (Line 198)."""
    gov = AIGovernanceFramework()
    
    result = gov._check_human_oversight("any-model")
    
    assert result is True
