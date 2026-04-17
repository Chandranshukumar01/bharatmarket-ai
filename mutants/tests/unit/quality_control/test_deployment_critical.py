"""P0 Critical: Deployment safety for quality control system.

Failure modes:
- Wrong phase deployed → false blocks or missed violations
- Premature promotion → production issues
- Metrics not checked → promotion on bad data
"""


class TestDeploymentCriticalPaths:
    """Test deployment phase management."""

    def test_deploy_shadow_phase(self):
        from backend.quality_control.deployment import (
            QualitySystemDeployer,
            DeploymentPhase,
        )

        """P0: Shadow phase should observe but not block."""
        deployer = QualitySystemDeployer()

        result = deployer.deploy_phase(DeploymentPhase.SHADOW)

        assert result is True
        assert deployer.current_phase == DeploymentPhase.SHADOW
        assert deployer.config.block_critical is False
        assert deployer.config.block_high is False
        assert deployer.config.traffic_percentage == 100

    def test_deploy_canary_phase(self):
        """P0: Canary phase should block critical on 10% traffic."""
        from backend.quality_control.deployment import (
            QualitySystemDeployer,
            DeploymentPhase,
        )

        deployer = QualitySystemDeployer()

        deployer.deploy_phase(DeploymentPhase.CANARY)

        assert deployer.config.block_critical is True
        assert deployer.config.block_high is False
        assert deployer.config.traffic_percentage == 10
        assert deployer.config.human_review_required is True

    def test_deploy_full_phase(self):
        """P0: Full phase should block everything."""
        from backend.quality_control.deployment import (
            QualitySystemDeployer,
            DeploymentPhase,
        )

        deployer = QualitySystemDeployer()

        deployer.deploy_phase(DeploymentPhase.FULL)

        assert deployer.config.block_critical is True
        assert deployer.config.block_high is True
        assert deployer.config.block_medium is True
        assert deployer.config.traffic_percentage == 100
        assert deployer.config.human_review_required is False

    def test_readiness_checks_low_false_positives(self):
        """P0: Should not promote if false positives too high.

        Tests line 113 - prevents bad model from going live.
        """
        from backend.quality_control.deployment import (
            QualitySystemDeployer,
            DeploymentPhase,
        )

        deployer = QualitySystemDeployer()
        deployer.deploy_phase(DeploymentPhase.CANARY)

        # Simulate high false positives
        deployer.metrics["false_positives"] = 10

        readiness = deployer.check_readiness()

        assert readiness["ready"] is False
        assert readiness["checks"]["low_false_positives"] is False

    def test_readiness_checks_pending_reviews(self):
        """P0: Should not promote if review queue backed up.

        Tests line 114 - prevents human bottleneck.
        """
        from backend.quality_control.deployment import (
            QualitySystemDeployer,
            DeploymentPhase,
        )

        deployer = QualitySystemDeployer()
        deployer.deploy_phase(DeploymentPhase.CANARY)

        deployer.metrics["pending_reviews"] = 15

        readiness = deployer.check_readiness()

        assert readiness["ready"] is False
        assert readiness["checks"]["human_review_catching_up"] is False

    def test_readiness_checks_system_errors(self):
        """P0: Should not promote if system has errors.

        Tests line 115 - stability check.
        """
        from backend.quality_control.deployment import (
            QualitySystemDeployer,
            DeploymentPhase,
        )

        deployer = QualitySystemDeployer()
        deployer.deploy_phase(DeploymentPhase.CANARY)

        deployer.metrics["system_errors"] = 1

        readiness = deployer.check_readiness()

        assert readiness["ready"] is False
        assert readiness["checks"]["system_stable"] is False

    def test_promote_shadow_to_canary_when_ready(self):
        """P0: Should promote when all readiness checks pass."""
        from backend.quality_control.deployment import (
            QualitySystemDeployer,
            DeploymentPhase,
        )

        deployer = QualitySystemDeployer()
        deployer.deploy_phase(DeploymentPhase.SHADOW)

        # Set good metrics
        deployer.metrics = {
            "false_positives": 2,
            "pending_reviews": 5,
            "system_errors": 0,
            "alerts_sent": 1,
        }

        next_phase = deployer.promote_to_next_phase()

        assert next_phase == DeploymentPhase.CANARY
        assert deployer.current_phase == DeploymentPhase.CANARY

    def test_promote_blocked_when_not_ready(self):
        """P0: Should block promotion when metrics bad."""
        from backend.quality_control.deployment import (
            QualitySystemDeployer,
            DeploymentPhase,
        )

        deployer = QualitySystemDeployer()
        deployer.deploy_phase(DeploymentPhase.SHADOW)

        # Leave metrics at defaults (not ready)
        deployer.metrics = {
            "false_positives": 0,
            "pending_reviews": 0,
            "system_errors": 0,
            # Missing "alerts_sent" - means no alerts sent yet
        }

        next_phase = deployer.promote_to_next_phase()

        assert next_phase is None
        assert deployer.current_phase == DeploymentPhase.SHADOW

    def test_promote_full_is_terminal(self):
        """P1: Cannot promote past FULL."""
        from backend.quality_control.deployment import (
            QualitySystemDeployer,
            DeploymentPhase,
        )

        deployer = QualitySystemDeployer()
        deployer.deploy_phase(DeploymentPhase.FULL)

        next_phase = deployer.promote_to_next_phase()

        assert next_phase is None

    def test_get_deployment_status_structure(self):
        """P1: Status should include all required fields for monitoring."""
        from backend.quality_control.deployment import (
            QualitySystemDeployer,
            DeploymentPhase,
        )

        deployer = QualitySystemDeployer()
        deployer.deploy_phase(DeploymentPhase.CANARY)
        deployer.metrics["violations_detected"] = 42

        status = deployer.get_deployment_status()

        assert "phase" in status
        assert "config" in status
        assert "metrics" in status
        assert "readiness" in status
        assert status["config"]["traffic_percentage"] == 10


class TestDeploymentSafety:
    """Test deployment safety guards."""

    def test_no_phase_deployed_readiness_fails(self):
        """P0: Should fail readiness check if no phase deployed."""
        from backend.quality_control.deployment import QualitySystemDeployer

        deployer = QualitySystemDeployer()

        readiness = deployer.check_readiness()

        assert readiness["ready"] is False
        assert readiness["reason"] == "No phase deployed"
