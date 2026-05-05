"""Tests for audit trail integrity.

BEHAVIOR: Entry recording, integrity verification, tamper detection
LINE BUDGET: ≤150 lines | TEST BUDGET: ≤10 tests
"""

import pytest
from datetime import datetime


class TestAuditEntryRecording:
    """Audit entries are recorded with required fields."""

    def test_add_audit_entry_stores_fields(self, audit_entry):
        """
        BEHAVIOR_ID: GOV_093
        BEHAVIOR: BEHAVIOR_ID: GOV_049
        """
        from apps.backend.utils.governance import AuditTrail

        audit = AuditTrail()
        audit.add_entry(audit_entry)

        assert len(audit.entries) == 1
        assert audit.entries[0]["user"] == "user1"
        assert audit.entries[0]["action"] == "data_access"

    def test_multiple_entries_stored_in_order(self):
        """
        BEHAVIOR_ID: GOV_094
        BEHAVIOR: BEHAVIOR_ID: GOV_050
        """
        from apps.backend.utils.governance import AuditTrail

        audit = AuditTrail()
        audit.add_entry({"timestamp": datetime.now(), "user": "user1", "action": "read"})
        audit.add_entry({"timestamp": datetime.now(), "user": "user2", "action": "write"})

        assert len(audit.entries) == 2
        assert audit.entries[0]["user"] == "user1"
        assert audit.entries[1]["user"] == "user2"


class TestAuditIntegrityVerification:
    """Audit trail integrity can be verified."""

    def test_integrity_check_validates_all_entries(self, audit_entry):
        """
        BEHAVIOR_ID: GOV_095
        BEHAVIOR: BEHAVIOR_ID: GOV_051
        """
        from apps.backend.utils.governance import AuditTrail

        audit = AuditTrail()
        audit.add_entry(audit_entry)

        integrity_check = audit.verify_integrity()

        assert integrity_check["valid"] is True
        assert integrity_check["total_entries"] == 1
        assert integrity_check["tampered_entries"] == 0

    def test_integrity_check_returns_entry_count(self):
        """
        BEHAVIOR_ID: GOV_096
        BEHAVIOR: BEHAVIOR_ID: GOV_052
        """
        from apps.backend.utils.governance import AuditTrail

        audit = AuditTrail()
        audit.add_entry({"user": "user1"})

        integrity_check = audit.verify_integrity()

        assert integrity_check["valid"] is True
        assert integrity_check["total_entries"] == 1
