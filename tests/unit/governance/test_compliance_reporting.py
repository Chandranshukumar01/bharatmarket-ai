"""Tests for compliance reporting.

BEHAVIOR: Report generation, check aggregation, recommendations
LINE BUDGET: ≤150 lines | TEST BUDGET: ≤10 tests
"""

from datetime import datetime, timedelta


class TestComplianceCheckRecording:
    """Compliance checks are recorded and aggregated."""

    def test_add_passed_compliance_check(self):
        """
        BEHAVIOR_ID: GOV_097
        BEHAVIOR: BEHAVIOR_ID: GOV_053
        """
        from apps.backend.utils.governance import ComplianceReporter

        reporter = ComplianceReporter()
        reporter.add_compliance_check(
            policy="gdpr",
            check="encryption",
            status="pass",
            timestamp=datetime.now(),
            details="All data encrypted",
        )

        assert len(reporter.checks) == 1
        assert reporter.checks[0]["status"] == "pass"

    def test_add_failed_compliance_check(self):
        """
        BEHAVIOR_ID: GOV_098
        BEHAVIOR: BEHAVIOR_ID: GOV_054
        """
        from apps.backend.utils.governance import ComplianceReporter

        reporter = ComplianceReporter()
        reporter.add_compliance_check(
            policy="gdpr",
            check="retention",
            status="fail",
            timestamp=datetime.now(),
            details="Some data exceeds retention period",
        )

        assert reporter.checks[0]["status"] == "fail"


class TestComplianceReportGeneration:
    """Reports aggregate checks into summary and recommendations."""

    def test_report_includes_summary_counts(self):
        """
        BEHAVIOR_ID: GOV_099
        BEHAVIOR: BEHAVIOR_ID: GOV_055
        """
        from apps.backend.utils.governance import ComplianceReporter

        reporter = ComplianceReporter()
        reporter.add_compliance_check(
            policy="p1", check="c1", status="pass", timestamp=datetime.now()
        )
        reporter.add_compliance_check(
            policy="p1", check="c2", status="fail", timestamp=datetime.now()
        )

        report = reporter.generate_report(
            start_date=datetime.now() - timedelta(days=30),
            end_date=datetime.now(),
        )

        assert report["summary"]["total_checks"] == 2
        assert report["summary"]["passed_checks"] == 1
        assert report["summary"]["failed_checks"] == 1

    def test_report_structure_is_complete(self):
        """
        BEHAVIOR_ID: GOV_100
        BEHAVIOR: BEHAVIOR_ID: GOV_056
        """
        from apps.backend.utils.governance import ComplianceReporter

        reporter = ComplianceReporter()
        reporter.add_compliance_check(
            policy="security",
            check="mfa",
            status="fail",
            timestamp=datetime.now(),
            details="MFA not enforced",
        )

        report = reporter.generate_report(
            start_date=datetime.now() - timedelta(days=30),
            end_date=datetime.now(),
        )

        assert "summary" in report
        assert "details" in report
        assert "recommendations" in report
        assert report["summary"]["failed_checks"] == 1
