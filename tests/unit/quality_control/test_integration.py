"""Quality Control Integration Tests

End-to-end tests for the complete quality control system.
Validates all components work together correctly.
"""

import pytest
from unittest.mock import AsyncMock
import asyncio
from datetime import datetime, timedelta
from typing import Dict, Any, List

# Import quality control components
from backend.quality_control.control_plane import (
    QualityControlPlane, QualityViolation, ActionType, SystemMode
)
from backend.quality_control.validation.drift_detector import DriftDetector
from backend.quality_control.validation.slo_tracker import SLOTracker
from backend.quality_control.validation.anomaly_detector import AnomalyDetector
from backend.quality_control.policies import (
    DriftPolicy, SLOPolicy, AnomalyPolicy, PredictionQualityPolicy
)
from backend.quality_control.feedback.incident_capture import IncidentCapture, ProductionIncident
from backend.quality_control.feedback.test_generator import TestGenerator
from backend.quality_control.human_in_loop.review_queue import ReviewQueue, ReviewPriority
from backend.quality_control.human_in_loop.override_system import OverrideSystem, OverrideScope


@pytest.fixture
async def control_plane():
    """Fixture for control plane."""
    # Reset singleton before test to prevent cross-test state interference
    QualityControlPlane.reset_singleton()
    plane = QualityControlPlane(check_interval_seconds=1)
    yield plane
    await plane.stop()
    # Reset singleton after test to clean up
    QualityControlPlane.reset_singleton()


@pytest.fixture
def drift_detector():
    """Fixture for drift detector."""
    return DriftDetector(
        component="predictions",
        window_size=100,
        min_samples=10
    )


@pytest.fixture
def slo_tracker():
    """Fixture for SLO tracker."""
    return SLOTracker()


@pytest.fixture
def anomaly_detector():
    """Fixture for anomaly detector."""
    return AnomalyDetector(
        metric_name="latency",
        window_size=100,
        min_samples=10
    )


class TestControlPlaneIntegration:
    """Test control plane integration with all components."""
    
    @pytest.mark.asyncio
    async def test_full_quality_flow(self, control_plane, drift_detector, slo_tracker):
        """Test complete quality control flow."""
        
        # 1. Set up policies
        drift_policy = DriftPolicy(drift_detector)
        slo_policy = SLOPolicy(slo_tracker)
        
        control_plane.register_policy("drift", drift_policy)
        control_plane.register_policy("slo", slo_policy)
        
        # 2. Inject drift
        drift_detector.update_baseline([50.0] * 50)
        for _ in range(20):
            drift_detector.add_observation(30.0)  # Different distribution
        
        # 3. Evaluate quality
        violations = await control_plane.evaluate_quality()
        
        # 4. Verify violation detected
        assert len(violations) > 0
        assert any(v.violation_type == "drift_prediction" for v in violations)
    
    @pytest.mark.asyncio
    async def test_action_execution(self, control_plane):
        """Test that actions are executed on violations."""
        
        # Create a simple policy that always returns a violation
        def always_violate():
            return QualityViolation(
                component="test",
                violation_type="test_violation",
                severity="high",
                description="Test violation",
                timestamp=datetime.now(),
                suggested_action=ActionType.ALERT
            )
        
        control_plane.register_policy("test", always_violate)
        
        # Track if alert was sent
        alerts_sent = []
        def capture_alert(message, severity):
            alerts_sent.append((message, severity))
        
        control_plane.alert_router.register_channel(capture_alert)
        
        # Start and let it run
        await control_plane.start()
        await asyncio.sleep(2)
        await control_plane.stop()
        
        # Verify action was taken
        assert len(alerts_sent) > 0
    
    @pytest.mark.asyncio
    async def test_system_mode_transitions(self, control_plane):
        """Test system mode changes based on violations."""
        
        # Initially NORMAL
        assert control_plane.current_mode == SystemMode.NORMAL
        
        # Add critical violations
        for i in range(5):
            violation = QualityViolation(
                component="test",
                violation_type="critical_failure",
                severity="critical",
                description=f"Critical {i}",
                timestamp=datetime.now()
            )
            decision = await control_plane.make_decision(violation)
            control_plane.decisions.append(decision)
        
        # Update mode
        await control_plane._update_system_mode()
        
        # Should be EMERGENCY or DEGRADED
        assert control_plane.current_mode in [SystemMode.EMERGENCY, SystemMode.DEGRADED]


class TestPolicyIntegration:
    """Test policy integration with validators."""
    
    def test_drift_policy_detects_drift(self, drift_detector):
        """Test drift policy correctly detects drift."""
        
        policy = DriftPolicy(drift_detector)
        
        # Set baseline
        drift_detector.update_baseline([100.0] * 50)
        
        # Add drifted data
        for _ in range(20):
            drift_detector.add_observation(50.0)
        
        # Check
        violation = policy()
        
        assert violation is not None
        assert violation.component == "predictions"
    
    def test_slo_policy_detects_violation(self, slo_tracker):
        """Test SLO policy detects SLO violations."""
        
        policy = SLOPolicy(slo_tracker)
        
        # Record high latency
        for _ in range(200):
            slo_tracker.record_latency(1000.0)  # Way above 500ms limit
        
        # Check
        violation = policy()
        
        assert violation is not None
        assert "latency" in violation.component
    
    def test_anomaly_policy_detects_anomaly(self, anomaly_detector):
        """Test anomaly policy detects anomalies."""
        
        # Set up detectors
        detectors = {"latency": anomaly_detector}
        policy = AnomalyPolicy(detectors)
        
        # Add baseline
        for _ in range(50):
            anomaly_detector.add_observation(100.0)
        
        anomaly_detector._update_baseline()
        
        # Add anomaly
        anomaly_detector.add_observation(1000.0)
        
        # Check
        violation = policy()
        
        # Should detect spike - anomaly should trigger a violation
        assert violation is not None, "Anomaly detector should flag 10x spike as violation"


class TestFeedbackLoopIntegration:
    """Test feedback loop integration."""
    
    def test_incident_capture_creates_record(self):
        """Test incident capture creates proper record."""
        
        capture = IncidentCapture()
        
        incident = capture.capture_incident(
            title="Prediction failure",
            description="Model returned invalid output",
            component="prediction",
            severity="high",
            root_cause="data format mismatch",
            test_gap="missing_test",
            detection_method="monitoring"
        )
        
        assert incident.incident_id is not None
        assert incident.component == "prediction"
    
    def test_test_generator_creates_test(self):
        """Test test generator creates test from incident."""
        
        incident = ProductionIncident(
            incident_id="TEST-001",
            timestamp=datetime.now(),
            title="Test Incident",
            description="Something failed",
            component="prediction",
            severity="high",
            root_cause="bug",
            test_gap="missing_test",
            detection_method="monitoring"
        )
        
        generator = TestGenerator()
        test_data = generator.generate_test(incident)
        
        assert test_data["test_code"] is not None
        assert "import pytest" in test_data["test_code"]
        assert test_data["incident_id"] == incident.incident_id


class TestHumanInLoopIntegration:
    """Test human-in-the-loop integration."""
    
    def test_review_queue_prioritization(self):
        """Test review queue correctly prioritizes items."""
        
        queue = ReviewQueue()
        
        # Add items with different priorities
        id1 = queue.submit_for_review("comp1", "Critical", ReviewPriority.CRITICAL)
        id2 = queue.submit_for_review("comp2", "Medium", ReviewPriority.MEDIUM)
        id3 = queue.submit_for_review("comp3", "High", ReviewPriority.HIGH)
        
        # Get pending - should be sorted by priority
        pending = queue.get_pending_items()
        
        # Critical should be first
        assert pending[0].item_id == id1
        assert pending[1].item_id == id3
        assert pending[2].item_id == id2
    
    def test_override_system_workflow(self):
        """Test override system request/approve/use flow."""
        
        system = OverrideSystem()
        
        # Request override
        override_id = system.request_override(
            decision_id="DEC-001",
            original_decision="block_release",
            original_action="BLOCK_RELEASE",
            override_decision="allow_release",
            override_action="ALLOW",
            reason="Hotfix needed",
            business_justification="Revenue impact",
            requested_by="engineer",
            requester_role="senior_engineer",
            scope=OverrideScope.SINGLE
        )
        
        # Approve
        result = system.approve_override(
            override_id=override_id,
            approved_by="manager",
            approver_role="tech_lead",
            risk_assessment="Low risk"
        )
        
        assert result is True
        
        # Check active
        record = system.check_override("DEC-001")
        assert record is not None
        assert record.override_id == override_id


class TestEndToEndScenarios:
    """End-to-end integration scenarios."""
    
    @pytest.mark.asyncio
    async def test_drift_detection_to_test_generation(self):
        """Full flow: drift detected → incident captured → test generated."""
        
        # Setup components
        drift_detector = DriftDetector("predictions", window_size=50, min_samples=10)
        capture = IncidentCapture()
        generator = TestGenerator()
        control_plane = QualityControlPlane()
        
        # Register policy
        policy = DriftPolicy(drift_detector)
        control_plane.register_policy("drift", policy)
        
        # Inject drift
        drift_detector.update_baseline([100.0] * 20)
        for _ in range(15):
            drift_detector.add_observation(50.0)
        
        # Detect drift
        violation = await control_plane.evaluate_quality()
        
        if violation:
            # Capture incident
            incident = capture.capture_incident(
                title="Drift detected in predictions",
                description=f"Drift score: {violation[0].metrics.get('drift_score', 0)}",
                component="prediction",
                severity=violation[0].severity,
                root_cause="distribution_shift",
                test_gap="missing_test",
                detection_method="monitoring"
            )
            
            # Generate test
            test_data = generator.generate_test(incident)
            
            assert test_data is not None
            assert incident.test_generated == False  # Marked when actually written
    
    @pytest.mark.asyncio
    async def test_slo_violation_to_human_review(self):
        """Full flow: SLO violation → human review requested."""
        
        slo_tracker = SLOTracker()
        control_plane = QualityControlPlane()
        review_queue = ReviewQueue()
        
        # Register policy
        policy = SLOPolicy(slo_tracker)
        control_plane.register_policy("slo", policy)
        
        # Violate SLO
        for _ in range(200):
            slo_tracker.record_latency(1000.0)
        
        # Register notification handler
        review_items = []
        def capture_review(item):
            review_items.append(item)
        
        review_queue.register_notification_handler(capture_review)
        
        # Check violation
        violation = await control_plane.evaluate_quality()
        
        # If SLO violated, should create review item
        if any("slo" in v.violation_type for v in violation):
            # Submit for review
            for v in violation:
                if "slo" in v.violation_type:
                    review_queue.submit_for_review(
                        component=v.component,
                        description=v.description,
                        priority=ReviewPriority.HIGH if v.severity == "high" else ReviewPriority.MEDIUM
                    )
            
            assert len(review_items) > 0


class TestPerformanceAndLoad:
    """Performance and load testing for quality control."""
    
    @pytest.mark.asyncio
    async def test_control_plane_performance(self):
        """Test control plane evaluation performance."""
        
        control_plane = QualityControlPlane(check_interval_seconds=1)
        
        # Add many policies
        for i in range(10):
            def make_policy(idx):
                return lambda: None  # No-op policies
            
            control_plane.register_policy(f"policy_{i}", make_policy(i))
        
        # Measure evaluation time
        start = datetime.now()
        await control_plane.evaluate_quality()
        elapsed = (datetime.now() - start).total_seconds()
        
        # Should be fast
        assert elapsed < 1.0, f"Evaluation took {elapsed}s, expected < 1s"
        
        await control_plane.stop()
    
    @pytest.mark.asyncio
    async def test_drift_detector_performance(self):
        """Test drift detection performance with large windows."""
        
        detector = DriftDetector("test", window_size=10000, min_samples=100)
        
        # Fill with data
        import random
        for _ in range(10000):
            detector.add_observation(random.gauss(100, 10))
        
        # Measure detection time
        start = datetime.now()
        report = detector.detect_drift()
        elapsed = (datetime.now() - start).total_seconds()
        
        # Should be fast even with large windows
        assert elapsed < 0.5, f"Drift detection took {elapsed}s"


class TestErrorHandling:
    """Test error handling and resilience."""
    
    @pytest.mark.asyncio
    async def test_policy_failure_handling(self, control_plane):
        """Test control plane handles policy failures gracefully."""
        
        def failing_policy():
            raise Exception("Policy failure")
        
        control_plane.register_policy("failing", failing_policy)
        
        # Should not crash
        violations = await control_plane.evaluate_quality()
        
        # Should capture policy failure as violation
        assert len(violations) > 0
        assert any(v.violation_type == "policy_failure" for v in violations)
    
    def test_corrupted_audit_hash_detection(self):
        """Test that tampered audit hashes are detected."""
        
        system = OverrideSystem()
        
        # Create override
        override_id = system.request_override(
            decision_id="DEC-001",
            original_decision="block",
            original_action="BLOCK",
            override_decision="allow",
            override_action="ALLOW",
            reason="Test",
            business_justification="Test",
            requested_by="user",
            requester_role="senior_engineer",
            scope=OverrideScope.SINGLE
        )
        
        # Tamper with hash
        record = system.overrides[override_id]
        original_hash = record.audit_hash
        record.audit_hash = "tampered"
        
        # Verify should fail
        result = system.verify_audit_integrity()
        assert result is False
        
        # Restore
        record.audit_hash = original_hash
        result = system.verify_audit_integrity()
        assert result is True
