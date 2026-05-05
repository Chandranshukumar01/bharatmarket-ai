"""
Phase 5: quality_control/override_system.py - HUMAN OVERRIDE Tests

Critical: Safety valve for automated decisions. Must work correctly.
Tests: Permission enforcement, expiration, audit integrity, emergency flow.
"""

from datetime import datetime, timedelta

import pytest

pytestmark = pytest.mark.unit


# =============================================================================
# FAILURE MODE 1: Permission Enforcement
# =============================================================================


class TestPermissionEnforcement:
    """Role-based permissions must be strictly enforced."""

    def test_request_override__unauthorized_role__raises_permission_error(self):
        """
        BEHAVIOR_ID: QC_106
        BEHAVIOR: BEHAVIOR_ID: QC_066
        """
        from apps.backend.quality_control.human_in_loop.override_system import OverrideSystem

        system = OverrideSystem()

        with pytest.raises(PermissionError, match="cannot request overrides"):
            system.request_override(
                decision_id="D1",
                original_decision="block",
                original_action="block_release",
                override_decision="allow",
                override_action="approve",
                reason="Test",
                business_justification="Test",
                requested_by="junior_dev",
                requester_role="intern",  # Not in CAN_REQUEST
            )
        assert True  # Verify exception was raised

    def test_approve_override__unauthorized_role__raises_permission_error(self):
        """
        BEHAVIOR_ID: QC_107
        BEHAVIOR: BEHAVIOR_ID: QC_067
        """
        from apps.backend.quality_control.human_in_loop.override_system import (
            OverrideSystem,
        )

        system = OverrideSystem()

        # First create an override as authorized requester
        override_id = system.request_override(
            decision_id="D1",
            original_decision="block",
            original_action="block_release",
            override_decision="allow",
            override_action="approve",
            reason="Test",
            business_justification="Test",
            requested_by="engineer1",
            requester_role="engineer",
        )

        with pytest.raises(PermissionError, match="cannot approve overrides"):
            system.approve_override(
                override_id=override_id,
                approved_by="junior_dev",
                approver_role="engineer",  # Not in CAN_APPROVE
                risk_assessment="Low risk",
            )
        assert True  # Verify exception was raised

    def test_emergency_override__unauthorized_role__raises_permission_error(self):
        """
        BEHAVIOR_ID: QC_108
        BEHAVIOR: BEHAVIOR_ID: QC_068
        """
        from apps.backend.quality_control.human_in_loop.override_system import OverrideSystem

        system = OverrideSystem()

        with pytest.raises(PermissionError, match="cannot use emergency override"):
            system.emergency_override(
                decision_id="D1",
                original_decision="block",
                override_decision="allow",
                reason="Emergency",
                requested_by="engineer",
                requester_role="engineer",  # Not in CAN_EMERGENCY
            )
        assert True  # Verify exception was raised


# =============================================================================
# FAILURE MODE 2: Expiration Handling
# =============================================================================


class TestExpirationHandling:
    """Overrides must expire correctly."""

    def test_check_override__expired__returns_none_and_expires(self):
        """
        BEHAVIOR_ID: QC_109
        BEHAVIOR: BEHAVIOR_ID: QC_069
        """
        from apps.backend.quality_control.human_in_loop.override_system import (
            OverrideStatus,
            OverrideSystem,
        )

        system = OverrideSystem()

        # Create override that expires immediately
        override_id = system.request_override(
            decision_id="D1",
            original_decision="block",
            original_action="block_release",
            override_decision="allow",
            override_action="approve",
            reason="Test",
            business_justification="Test",
            requested_by="engineer1",
            requester_role="engineer",
            scope="temporary",
            duration_hours=0,  # Expired immediately
        )

        # Approve it
        system.approve_override(override_id, "manager", "engineering_manager", "Low risk")

        # Manually set expiration to past
        system.overrides[override_id].expires_at = datetime.now() - timedelta(minutes=1)

        result = system.check_override("D1")

        assert result is None
        assert system.overrides[override_id].status == OverrideStatus.EXPIRED

    def test_cleanup_expired__removes_expired_overrides(self):
        """
        BEHAVIOR_ID: QC_110
        BEHAVIOR: BEHAVIOR_ID: QC_070
        """
        from apps.backend.quality_control.human_in_loop.override_system import (
            OverrideSystem,
        )

        system = OverrideSystem()

        # Create and approve override
        override_id = system.request_override(
            decision_id="D1",
            original_decision="block",
            original_action="block_release",
            override_decision="allow",
            override_action="approve",
            reason="Test",
            business_justification="Test",
            requested_by="engineer1",
            requester_role="engineer",
            scope="temporary",
            duration_hours=0,
        )
        system.approve_override(override_id, "manager", "engineering_manager", "Low risk")

        # Set expiration to past
        system.overrides[override_id].expires_at = datetime.now() - timedelta(minutes=1)

        count = system.cleanup_expired()

        assert count == 1
        assert "D1" not in system.active_overrides


# =============================================================================
# FAILURE MODE 3: Audit Integrity
# =============================================================================


class TestAuditIntegrity:
    """Audit trail must be tamper-evident."""

    def test_generate_audit_hash__consistent_for_same_data(self):
        """
        BEHAVIOR_ID: QC_111
        BEHAVIOR: BEHAVIOR_ID: QC_071
        """
        from apps.backend.quality_control.human_in_loop.override_system import OverrideRecord

        record = OverrideRecord(
            override_id="OVR-1",
            decision_id="D1",
            created_at=datetime(2024, 1, 1, 12, 0, 0),
            original_decision="block",
            original_action="block",
            override_decision="allow",
            override_action="allow",
            reason="Test",
            business_justification="Test",
            requested_by="user1",
        )

        hash1 = record.generate_audit_hash()
        hash2 = record.generate_audit_hash()

        assert hash1 == hash2
        assert len(hash1) == 64  # SHA-256 hex length

    def test_generate_audit_hash__different_for_different_data(self):
        """
        BEHAVIOR_ID: QC_112
        BEHAVIOR: BEHAVIOR_ID: QC_072
        """
        from apps.backend.quality_control.human_in_loop.override_system import OverrideRecord

        record1 = OverrideRecord(
            override_id="OVR-1",
            decision_id="D1",
            created_at=datetime(2024, 1, 1, 12, 0, 0),
            original_decision="block",
            original_action="block",
            override_decision="allow",
            override_action="allow",
            reason="Test",
            business_justification="Test",
            requested_by="user1",
        )

        record2 = OverrideRecord(
            override_id="OVR-2",  # Different ID
            decision_id="D1",
            created_at=datetime(2024, 1, 1, 12, 0, 0),
            original_decision="block",
            original_action="block",
            override_decision="allow",
            override_action="allow",
            reason="Test",
            business_justification="Test",
            requested_by="user1",
        )

        hash1 = record1.generate_audit_hash()
        hash2 = record2.generate_audit_hash()

        assert hash1 != hash2

    def test_verify_audit_integrity__tampered_hash__returns_false(self):
        """
        BEHAVIOR_ID: QC_113
        BEHAVIOR: BEHAVIOR_ID: QC_073
        """
        from apps.backend.quality_control.human_in_loop.override_system import (
            OverrideSystem,
        )

        system = OverrideSystem()

        override_id = system.request_override(
            decision_id="D1",
            original_decision="block",
            original_action="block_release",
            override_decision="allow",
            override_action="approve",
            reason="Test",
            business_justification="Test",
            requested_by="engineer1",
            requester_role="engineer",
        )

        # Tamper with the hash
        system.overrides[override_id].audit_hash = "tampered_hash"

        result = system.verify_audit_integrity()

        assert result is False


# =============================================================================
# FAILURE MODE 4: State Transitions
# =============================================================================


class TestStateTransitions:
    """Override state transitions must be valid."""

    def test_approve_override__already_approved__fails(self):
        """
        BEHAVIOR_ID: QC_114
        BEHAVIOR: BEHAVIOR_ID: QC_074
        """
        from apps.backend.quality_control.human_in_loop.override_system import (
            OverrideSystem,
        )

        system = OverrideSystem()

        override_id = system.request_override(
            decision_id="D1",
            original_decision="block",
            original_action="block_release",
            override_decision="allow",
            override_action="approve",
            reason="Test",
            business_justification="Test",
            requested_by="engineer1",
            requester_role="engineer",
        )

        # First approval succeeds
        result1 = system.approve_override(override_id, "manager1", "tech_lead", "Low")
        assert result1 is True

        # Second approval fails
        result2 = system.approve_override(override_id, "manager2", "engineering_manager", "Low")
        assert result2 is False

    def test_use_override__not_approved__fails(self):
        """
        BEHAVIOR_ID: QC_115
        BEHAVIOR: BEHAVIOR_ID: QC_075
        """
        from apps.backend.quality_control.human_in_loop.override_system import OverrideSystem

        system = OverrideSystem()

        override_id = system.request_override(
            decision_id="D1",
            original_decision="block",
            original_action="block_release",
            override_decision="allow",
            override_action="approve",
            reason="Test",
            business_justification="Test",
            requested_by="engineer1",
            requester_role="engineer",
        )

        # Don't approve - try to use directly
        result = system.use_override(override_id)

        assert result is False

    def test_revoke_override__removes_from_active(self):
        """
        BEHAVIOR_ID: QC_116
        BEHAVIOR: BEHAVIOR_ID: QC_076
        """
        from apps.backend.quality_control.human_in_loop.override_system import (
            OverrideStatus,
            OverrideSystem,
        )

        system = OverrideSystem()

        override_id = system.request_override(
            decision_id="D1",
            original_decision="block",
            original_action="block_release",
            override_decision="allow",
            override_action="approve",
            reason="Test",
            business_justification="Test",
            requested_by="engineer1",
            requester_role="engineer",
        )

        system.approve_override(override_id, "manager", "tech_lead", "Low")
        assert "D1" in system.active_overrides

        system.revoke_override(override_id, "manager", "No longer needed")

        assert "D1" not in system.active_overrides
        assert system.overrides[override_id].status == OverrideStatus.REVOKED


# =============================================================================
# FAILURE MODE 5: Single-Use Overrides
# =============================================================================


class TestSingleUseOverrides:
    """Single-use overrides must deactivate after use."""

    def test_use_override__single_scope__deactivates_immediately(self):
        """
        BEHAVIOR_ID: QC_117
        BEHAVIOR: BEHAVIOR_ID: QC_077
        """
        from apps.backend.quality_control.human_in_loop.override_system import (
            OverrideScope,
            OverrideStatus,
            OverrideSystem,
        )

        system = OverrideSystem()

        override_id = system.request_override(
            decision_id="D1",
            original_decision="block",
            original_action="block_release",
            override_decision="allow",
            override_action="approve",
            reason="Test",
            business_justification="Test",
            requested_by="engineer1",
            requester_role="engineer",
            scope=OverrideScope.SINGLE,
        )

        system.approve_override(override_id, "manager", "tech_lead", "Low")

        # Use the override
        result = system.use_override(override_id)

        assert result is True
        assert "D1" not in system.active_overrides  # Deactivated
        assert system.overrides[override_id].status == OverrideStatus.USED


# =============================================================================
# HAPPY PATHS (Tested last)
# =============================================================================


class TestHappyPaths:
    """Correct behavior - tested after failure modes."""

    def test_request_override__authorized__creates_pending(self):
        """
        BEHAVIOR_ID: QC_118
        BEHAVIOR: BEHAVIOR_ID: QC_078
        """
        from apps.backend.quality_control.human_in_loop.override_system import (
            OverrideStatus,
            OverrideSystem,
        )

        system = OverrideSystem()

        override_id = system.request_override(
            decision_id="D1",
            original_decision="block",
            original_action="block_release",
            override_decision="allow",
            override_action="approve",
            reason="Customer emergency",
            business_justification="Revenue protection",
            requested_by="engineer1",
            requester_role="engineer",
        )

        assert override_id.startswith("OVR-")
        assert system.overrides[override_id].status == OverrideStatus.PENDING

    def test_emergency_override__authorized__auto_approved(self):
        """
        BEHAVIOR_ID: QC_119
        BEHAVIOR: BEHAVIOR_ID: QC_079
        """
        from apps.backend.quality_control.human_in_loop.override_system import (
            OverrideStatus,
            OverrideSystem,
        )

        system = OverrideSystem()

        override_id = system.emergency_override(
            decision_id="D1",
            original_decision="block",
            override_decision="allow",
            reason="System down",
            requested_by="sre1",
            requester_role="sre",
        )

        assert system.overrides[override_id].status == OverrideStatus.APPROVED
        assert "D1" in system.active_overrides

    def test_get_audit_report__returns_summary(self):
        """
        BEHAVIOR_ID: QC_120
        BEHAVIOR: BEHAVIOR_ID: QC_080
        """
        from apps.backend.quality_control.human_in_loop.override_system import OverrideSystem

        system = OverrideSystem()

        # Create some overrides
        for i in range(3):
            oid = system.request_override(
                decision_id=f"D{i}",
                original_decision="block",
                original_action="block",
                override_decision="allow",
                override_action="allow",
                reason=f"Test {i}",
                business_justification="Test",
                requested_by="engineer1",
                requester_role="engineer",
            )
            system.approve_override(oid, "manager", "tech_lead", "Low")

        report = system.get_audit_report()

        assert report["summary"]["total_overrides"] == 3
        assert "by_status" in report["summary"]
        assert "by_scope" in report["summary"]
