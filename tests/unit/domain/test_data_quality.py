"""
Unit Tests: Data Quality Checker - ETL Pipeline Validation

Pure business logic with pandas dependency injection.
Expected coverage: 90-100%

BEHAVIORS COVERED:
- data_quality/add_custom_check
- data_quality/run_checks_returns_summary
- data_quality/check_completeness_finds_nulls
- data_quality/check_uniqueness_finds_duplicates
- data_quality/check_range_validates_bounds
- data_quality/check_failure_handled_gracefully
- data_quality/passed_flag_with_errors
- data_quality/passed_flag_all_clear

STATUS: Active source of truth for data quality testing
"""

from unittest.mock import patch

import pandas as pd
import pytest

from apps.backend.domain.common.data_quality import (
    DataQualityChecker,
    QualityCheckLevel,
    QualityIssue,
    check_completeness,
    check_range,
    check_uniqueness,
)


class TestQualityCheckLevel:
    """
    TEST ID: DQ_001
    BEHAVIOR: Quality check level enum values
    """

    def test_level_values(self):
        """
        BEHAVIOR_ID: DATA_QUAL_061
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_001
        """
        assert QualityCheckLevel.INFO.value == "info"
        assert QualityCheckLevel.WARNING.value == "warning"
        assert QualityCheckLevel.ERROR.value == "error"
        assert QualityCheckLevel.CRITICAL.value == "critical"


class TestQualityIssue:
    """
    TEST ID: DQ_002-003
    BEHAVIOR: Quality issue dataclass
    """

    def test_issue_creation(self):
        """
        BEHAVIOR_ID: DATA_QUAL_062
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_002
        """
        issue = QualityIssue(
            check_name="test_check",
            level=QualityCheckLevel.ERROR,
            message="Test message",
            details={"key": "value"},
        )

        assert issue.check_name == "test_check"
        assert issue.level == QualityCheckLevel.ERROR
        assert issue.message == "Test message"
        assert issue.details == {"key": "value"}

    def test_issue_with_different_levels(self):
        """
        BEHAVIOR_ID: DATA_QUAL_063
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_003
        """
        for level in QualityCheckLevel:
            issue = QualityIssue(
                check_name="check",
                level=level,
                message=f"{level.value} message",
                details={},
            )
            assert issue.level == level


class TestDataQualityCheckerInit:
    """
    TEST ID: DQ_004-005
    BEHAVIOR: Checker initialization
    """

    def test_init_creates_empty_lists(self):
        """
        BEHAVIOR_ID: DATA_QUAL_064
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_004
        """
        checker = DataQualityChecker()

        assert checker.checks == []
        assert checker.issues == []

    def test_init_is_independent(self):
        """
        BEHAVIOR_ID: DATA_QUAL_065
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_005
        """
        checker1 = DataQualityChecker()
        checker2 = DataQualityChecker()

        checker1.checks.append(lambda x, y: None)

        assert len(checker1.checks) == 1
        assert len(checker2.checks) == 0


class TestAddCheck:
    """
    TEST ID: DQ_006-008
    BEHAVIOR: Adding custom quality checks
    """

    def test_add_single_check(self):
        """
        BEHAVIOR_ID: DATA_QUAL_066
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_006
        """
        checker = DataQualityChecker()

        def my_check(df, issues):
            pass

        checker.add_check(my_check)

        assert len(checker.checks) == 1
        assert checker.checks[0] is my_check

    def test_add_multiple_checks(self):
        """
        BEHAVIOR_ID: DATA_QUAL_067
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_007
        """
        checker = DataQualityChecker()

        def check1(df, issues):
            pass

        def check2(df, issues):
            pass

        checker.add_check(check1)
        checker.add_check(check2)

        assert len(checker.checks) == 2
        assert checker.checks[0] is check1
        assert checker.checks[1] is check2

    def test_add_builtin_checks(self):
        """
        BEHAVIOR_ID: DATA_QUAL_068
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_008
        """
        checker = DataQualityChecker()

        checker.add_check(check_completeness)
        checker.add_check(lambda df, issues: check_uniqueness(df, issues, "id"))

        assert len(checker.checks) == 2


class TestRunChecks:
    """
    TEST ID: DQ_009-014
    BEHAVIOR: Running quality checks
    """

    def test_run_checks_empty_dataframe(self):
        """
        BEHAVIOR_ID: DATA_QUAL_069
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_009
        """
        checker = DataQualityChecker()
        checker.add_check(check_completeness)

        df = pd.DataFrame()
        result = checker.run_checks(df)

        assert result["passed"] is True
        assert result["total_checks"] == 1
        assert result["issues"] == []

    def test_run_checks_no_nulls(self):
        """
        BEHAVIOR_ID: DATA_QUAL_070
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_010
        """
        checker = DataQualityChecker()
        checker.add_check(check_completeness)

        df = pd.DataFrame(
            {
                "name": ["Alice", "Bob", "Charlie"],
                "age": [25, 30, 35],
            }
        )

        result = checker.run_checks(df)

        assert result["passed"] is True
        assert result["total_checks"] == 1
        assert len(result["issues"]) == 0

    def test_run_checks_finds_nulls(self):
        """
        BEHAVIOR_ID: DATA_QUAL_071
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_011
        """
        checker = DataQualityChecker()
        checker.add_check(check_completeness)

        df = pd.DataFrame(
            {
                "name": ["Alice", None, "Charlie"],
                "age": [25, 30, None],
            }
        )

        result = checker.run_checks(df)

        assert result["passed"] is False
        assert result["total_checks"] == 1
        assert len(result["issues"]) == 2

        # Check issue structure
        issue = result["issues"][0]
        assert "check" in issue
        assert "level" in issue
        assert "message" in issue
        assert "details" in issue

    def test_run_checks_multiple_check_types(self):
        """
        BEHAVIOR_ID: DATA_QUAL_072
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_012
        """
        checker = DataQualityChecker()
        checker.add_check(check_completeness)
        checker.add_check(lambda df, issues: check_uniqueness(df, issues, "id"))

        df = pd.DataFrame(
            {
                "id": [1, 2, 2, 4],  # Duplicate 2
                "name": ["A", "B", "C", None],  # Null
            }
        )

        result = checker.run_checks(df)

        assert result["total_checks"] == 2
        assert len(result["issues"]) == 2  # 1 null + 1 duplicate

    def test_run_checks_custom_check(self):
        """
        BEHAVIOR_ID: DATA_QUAL_073
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_013
        """
        checker = DataQualityChecker()

        def custom_check(df, issues: list[QualityIssue]):
            if "special" in df.columns:
                issues.append(
                    QualityIssue(
                        check_name="custom",
                        level=QualityCheckLevel.INFO,
                        message="Found special column",
                        details={},
                    )
                )

        checker.add_check(custom_check)

        df = pd.DataFrame({"special": [1, 2, 3]})
        result = checker.run_checks(df)

        assert len(result["issues"]) == 1
        assert result["issues"][0]["check"] == "custom"

    def test_run_checks_resets_issues(self):
        """
        BEHAVIOR_ID: DATA_QUAL_074
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_014
        """
        checker = DataQualityChecker()

        def adding_check(df, issues):
            issues.append(
                QualityIssue(
                    check_name="test",
                    level=QualityCheckLevel.ERROR,
                    message="test",
                    details={},
                )
            )

        checker.add_check(adding_check)

        df = pd.DataFrame({"col": [1]})

        result1 = checker.run_checks(df)
        assert len(result1["issues"]) == 1

        result2 = checker.run_checks(df)
        assert len(result2["issues"]) == 1  # Not 2


class TestCheckCompleteness:
    """
    TEST ID: DQ_015-018
    BEHAVIOR: Completeness check for null values
    """

    def test_completeness_no_nulls(self):
        """
        BEHAVIOR_ID: DATA_QUAL_075
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_015
        """
        df = pd.DataFrame(
            {
                "a": [1, 2, 3],
                "b": ["x", "y", "z"],
            }
        )
        issues = []

        check_completeness(df, issues)

        assert len(issues) == 0

    def test_completeness_finds_nulls(self):
        """
        BEHAVIOR_ID: DATA_QUAL_076
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_016
        """
        df = pd.DataFrame(
            {
                "a": [1, None, 3, None],
                "b": ["x", "y", None, None],
            }
        )
        issues = []

        check_completeness(df, issues)

        assert len(issues) == 2

        # Column 'a' has 2 nulls (50%)
        a_issue = [i for i in issues if i.details["column"] == "a"][0]
        assert a_issue.details["null_count"] == 2
        assert a_issue.details["null_percent"] == 50.0

    def test_completeness_null_percent_levels(self):
        """
        BEHAVIOR_ID: DATA_QUAL_077
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_017
        """
        # 5% nulls (1 of 20) - should be WARNING
        df_low = pd.DataFrame({"col": [None] + [1] * 19})
        issues_low = []
        check_completeness(df_low, issues_low)
        assert issues_low[0].level == QualityCheckLevel.WARNING

        # 20% nulls (2 of 10) - should be ERROR
        df_high = pd.DataFrame({"col": [None, None] + [1] * 8})
        issues_high = []
        check_completeness(df_high, issues_high)
        assert issues_high[0].level == QualityCheckLevel.ERROR

    def test_completeness_all_nulls(self):
        """
        BEHAVIOR_ID: DATA_QUAL_078
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_018
        """
        df = pd.DataFrame({"col": [None, None, None]})
        issues = []

        check_completeness(df, issues)

        assert issues[0].level == QualityCheckLevel.ERROR
        assert issues[0].details["null_percent"] == 100.0


class TestCheckUniqueness:
    """
    TEST ID: DQ_019-022
    BEHAVIOR: Uniqueness check for duplicates
    """

    def test_uniqueness_all_unique(self):
        """
        BEHAVIOR_ID: DATA_QUAL_079
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_019
        """
        df = pd.DataFrame({"id": [1, 2, 3, 4, 5]})
        issues = []

        check_uniqueness(df, issues, "id")

        assert len(issues) == 0

    def test_uniqueness_finds_duplicates(self):
        """
        BEHAVIOR_ID: DATA_QUAL_080
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_020
        """
        df = pd.DataFrame({"id": [1, 2, 2, 3, 3, 3]})
        issues = []

        check_uniqueness(df, issues, "id")

        assert len(issues) == 1
        assert issues[0].check_name == "uniqueness"
        assert issues[0].level == QualityCheckLevel.ERROR
        assert issues[0].details["duplicate_count"] == 3  # 1 duplicate 2 + 2 duplicates 3

    def test_uniqueness_no_column(self):
        """
        BEHAVIOR_ID: DATA_QUAL_081
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_021
        """
        df = pd.DataFrame({"other": [1, 2, 3]})
        issues = []

        # Should not raise
        check_uniqueness(df, issues, "id")

        # No issues since column doesn't exist
        assert len(issues) == 0

    def test_uniqueness_empty_dataframe(self):
        """
        BEHAVIOR_ID: DATA_QUAL_082
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_022
        """
        df = pd.DataFrame({"id": []})
        issues = []

        check_uniqueness(df, issues, "id")

        assert len(issues) == 0


class TestCheckRange:
    """
    TEST ID: DQ_023-026
    BEHAVIOR: Range check for value bounds
    """

    def test_range_all_in_range(self):
        """
        BEHAVIOR_ID: DATA_QUAL_083
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_023
        """
        df = pd.DataFrame({"age": [18, 25, 65]})
        issues = []

        check_range(df, issues, "age", 18, 65)

        assert len(issues) == 0

    def test_range_finds_out_of_range(self):
        """
        BEHAVIOR_ID: DATA_QUAL_084
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_024
        """
        df = pd.DataFrame({"age": [15, 25, 70, 100]})
        issues = []

        check_range(df, issues, "age", 18, 65)

        assert len(issues) == 1
        assert issues[0].check_name == "range_check"
        assert issues[0].level == QualityCheckLevel.ERROR
        assert (
            issues[0].details["out_of_range_count"] == 3
        )  # 15, 70, and 100 are out of range [18, 65]

    def test_range_no_column(self):
        """
        BEHAVIOR_ID: DATA_QUAL_085
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_025
        """
        df = pd.DataFrame({"other": [1, 2, 3]})
        issues = []

        check_range(df, issues, "age", 0, 100)

        assert len(issues) == 0

    def test_range_boundary_values(self):
        """
        BEHAVIOR_ID: DATA_QUAL_086
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_026
        """
        df = pd.DataFrame({"score": [0, 50, 100]})
        issues = []

        check_range(df, issues, "score", 0, 100)

        assert len(issues) == 0  # All in range (inclusive)


class TestCheckFailureHandling:
    """
    TEST ID: DQ_027-028
    BEHAVIOR: Check exceptions handled gracefully
    """

    def test_check_exception_captured(self):
        """
        BEHAVIOR_ID: DATA_QUAL_087
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_027
        """
        checker = DataQualityChecker()

        def failing_check(df, issues):
            raise ValueError("Check failed!")

        checker.add_check(failing_check)

        df = pd.DataFrame({"col": [1, 2, 3]})
        result = checker.run_checks(df)

        assert result["passed"] is False
        assert len(result["issues"]) == 1
        assert result["issues"][0]["check"] == "failing_check"
        assert result["issues"][0]["level"] == "error"
        assert "Check failed" in result["issues"][0]["message"]

    def test_one_failure_others_continue(self):
        """
        BEHAVIOR_ID: DATA_QUAL_088
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_028
        """
        checker = DataQualityChecker()

        def good_check(df, issues):
            issues.append(
                QualityIssue(
                    check_name="good",
                    level=QualityCheckLevel.INFO,
                    message="Good",
                    details={},
                )
            )

        def bad_check(df, issues):
            raise RuntimeError("Bad!")

        checker.add_check(good_check)
        checker.add_check(bad_check)

        df = pd.DataFrame({"col": [1]})
        result = checker.run_checks(df)

        assert len(result["issues"]) == 2
        assert any(i["check"] == "good" for i in result["issues"])
        assert any(i["check"] == "bad_check" for i in result["issues"])


class TestPassedFlag:
    """
    TEST ID: DQ_029-031
    BEHAVIOR: passed flag logic
    """

    def test_passed_true_no_issues(self):
        """
        BEHAVIOR_ID: DATA_QUAL_089
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_029
        """
        checker = DataQualityChecker()
        checker.add_check(check_completeness)

        df = pd.DataFrame({"col": [1, 2, 3]})
        result = checker.run_checks(df)

        assert result["passed"] is True

    def test_passed_false_with_error(self):
        """
        BEHAVIOR_ID: DATA_QUAL_090
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_030
        """
        checker = DataQualityChecker()

        def error_check(df, issues):
            issues.append(
                QualityIssue(
                    check_name="error",
                    level=QualityCheckLevel.ERROR,
                    message="Error",
                    details={},
                )
            )

        checker.add_check(error_check)

        df = pd.DataFrame({"col": [1]})
        result = checker.run_checks(df)

        assert result["passed"] is False

    def test_passed_false_with_critical(self):
        """
        BEHAVIOR_ID: DATA_QUAL_091
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_031
        """
        checker = DataQualityChecker()

        def critical_check(df, issues):
            issues.append(
                QualityIssue(
                    check_name="critical",
                    level=QualityCheckLevel.CRITICAL,
                    message="Critical",
                    details={},
                )
            )

        checker.add_check(critical_check)

        df = pd.DataFrame({"col": [1]})
        result = checker.run_checks(df)

        assert result["passed"] is False

    def test_passed_true_with_warning(self):
        """
        BEHAVIOR_ID: DATA_QUAL_092
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_032
        """
        checker = DataQualityChecker()

        def warning_check(df, issues):
            issues.append(
                QualityIssue(
                    check_name="warning",
                    level=QualityCheckLevel.WARNING,
                    message="Warning",
                    details={},
                )
            )

        checker.add_check(warning_check)

        df = pd.DataFrame({"col": [1]})
        result = checker.run_checks(df)

        assert result["passed"] is True


class TestEdgeCases:
    """
    TEST ID: DQ_032-034
    BEHAVIOR: Edge cases and boundary conditions
    """

    def test_single_row_dataframe(self):
        """
        BEHAVIOR_ID: DATA_QUAL_093
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_033
        """
        checker = DataQualityChecker()
        checker.add_check(check_completeness)

        df = pd.DataFrame({"col": [None]})
        result = checker.run_checks(df)

        assert result["passed"] is False
        assert result["issues"][0]["details"]["null_percent"] == 100.0

    def test_large_dataframe(self):
        """
        BEHAVIOR_ID: DATA_QUAL_094
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_034
        """
        checker = DataQualityChecker()
        checker.add_check(check_completeness)

        df = pd.DataFrame(
            {
                "col": [1] * 10000 + [None] * 100  # 1% nulls
            }
        )
        result = checker.run_checks(df)

        assert result["total_checks"] == 1
        # 1% nulls should be WARNING
        assert result["issues"][0]["level"] == "warning"

    def test_multiple_columns_with_issues(self):
        """
        BEHAVIOR_ID: DATA_QUAL_095
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_035
        """
        checker = DataQualityChecker()
        checker.add_check(check_completeness)
        checker.add_check(lambda df, issues: check_uniqueness(df, issues, "id"))

        df = pd.DataFrame(
            {
                "id": [1, 1, 2],  # Duplicate
                "name": ["A", "B", None],  # Null
                "age": [25, 30, 35],  # Clean
            }
        )

        result = checker.run_checks(df)

        assert result["total_checks"] == 2
        # Should have issues for both nulls and duplicates
        assert len(result["issues"]) >= 2


# --- MERGED FROM test_data_quality_comprehensive.py ---

"""Risk-based comprehensive tests for Data Quality Checker.

Risk Score: 0.80 (ETL data quality - silent corruption risk)
Focus: Quality checks, completeness, uniqueness, range validation
"""


# ============================================================================
# B. QUALITY ISSUE
# ============================================================================


class TestQualityIssue:
    """HIGH: Quality issue must capture all details."""

    def test_creates_issue(self):
        """
        BEHAVIOR_ID: DATA_QUAL_096
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_036
        """
        issue = QualityIssue(
            check_name="completeness",
            level=QualityCheckLevel.ERROR,
            message="Column 'id' has 5 null values",
            details={"column": "id", "null_count": 5},
        )

        assert issue.check_name == "completeness"
        assert issue.level == QualityCheckLevel.ERROR
        assert issue.message == "Column 'id' has 5 null values"
        assert issue.details == {"column": "id", "null_count": 5}


# ============================================================================
# C. DATA QUALITY CHECKER
# ============================================================================


class TestDataQualityChecker:
    """CRITICAL: Checker must run all registered checks."""

    def test_adds_check(self):
        """
        BEHAVIOR_ID: DATA_QUAL_097
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_037
        """
        checker = DataQualityChecker()

        def custom_check(df, issues):
            pass

        checker.add_check(custom_check)

        assert len(checker.checks) == 1
        assert checker.checks[0] is custom_check

    def test_runs_all_checks(self):
        """
        BEHAVIOR_ID: DATA_QUAL_098
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_038
        """
        checker = DataQualityChecker()

        check1_called = False
        check2_called = False

        def check1(df, issues):
            nonlocal check1_called
            check1_called = True

        def check2(df, issues):
            nonlocal check2_called
            check2_called = True

        checker.add_check(check1)
        checker.add_check(check2)

        df = pd.DataFrame({"a": [1, 2, 3]})
        result = checker.run_checks(df)

        assert check1_called is True
        assert check2_called is True
        assert result["total_checks"] == 2

    def test_catches_check_exception(self):
        """
        BEHAVIOR_ID: DATA_QUAL_099
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_039
        """
        checker = DataQualityChecker()

        def failing_check(df, issues):
            raise ValueError("Check failed")

        checker.add_check(failing_check)

        df = pd.DataFrame({"a": [1, 2, 3]})
        result = checker.run_checks(df)

        assert result["passed"] is False
        assert len(result["issues"]) == 1
        assert result["issues"][0]["check"] == "failing_check"

    def test_passes_when_no_issues(self):
        """
        BEHAVIOR_ID: DATA_QUAL_100
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_040
        """
        checker = DataQualityChecker()

        def passing_check(df, issues):
            pass

        checker.add_check(passing_check)

        df = pd.DataFrame({"a": [1, 2, 3]})
        result = checker.run_checks(df)

        assert result["passed"] is True
        assert len(result["issues"]) == 0

    def test_fails_on_error_level(self):
        """
        BEHAVIOR_ID: DATA_QUAL_101
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_041
        """
        checker = DataQualityChecker()

        def error_check(df, issues):
            issues.append(
                QualityIssue(
                    check_name="test",
                    level=QualityCheckLevel.ERROR,
                    message="Error found",
                    details={},
                )
            )

        checker.add_check(error_check)

        df = pd.DataFrame({"a": [1, 2, 3]})
        result = checker.run_checks(df)

        assert result["passed"] is False

    def test_fails_on_critical_level(self):
        """
        BEHAVIOR_ID: DATA_QUAL_102
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_042
        """
        checker = DataQualityChecker()

        def critical_check(df, issues):
            issues.append(
                QualityIssue(
                    check_name="test",
                    level=QualityCheckLevel.CRITICAL,
                    message="Critical error",
                    details={},
                )
            )

        checker.add_check(critical_check)

        df = pd.DataFrame({"a": [1, 2, 3]})
        result = checker.run_checks(df)

        assert result["passed"] is False

    def test_passes_with_only_warnings(self):
        """
        BEHAVIOR_ID: DATA_QUAL_103
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_043
        """
        checker = DataQualityChecker()

        def warning_check(df, issues):
            issues.append(
                QualityIssue(
                    check_name="test",
                    level=QualityCheckLevel.WARNING,
                    message="Warning",
                    details={},
                )
            )

        checker.add_check(warning_check)

        df = pd.DataFrame({"a": [1, 2, 3]})
        result = checker.run_checks(df)

        assert result["passed"] is True

    def test_requires_pandas(self):
        """
        BEHAVIOR_ID: DATA_QUAL_104
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_044
        """
        checker = DataQualityChecker()

        with patch("apps.backend.domain.common.data_quality.pd", None):
            df = pd.DataFrame({"a": [1]})

            with pytest.raises(RuntimeError):
                checker.run_checks(df)
        assert True  # Verify exception was raised


# ============================================================================
# D. COMPLETENESS CHECK
# ============================================================================


class TestCompletenessCheck:
    """CRITICAL: Must detect missing values."""

    def test_detects_null_values(self):
        """
        BEHAVIOR_ID: DATA_QUAL_105
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_045
        """
        df = pd.DataFrame(
            {
                "a": [1, 2, None],
                "b": ["x", None, "z"],
            }
        )

        issues = []
        check_completeness(df, issues)

        assert len(issues) == 2

    def test_calculates_null_percentage(self):
        """
        BEHAVIOR_ID: DATA_QUAL_106
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_046
        """
        df = pd.DataFrame(
            {
                "a": [1, 2, 3, 4, None],  # 20% null
            }
        )

        issues = []
        check_completeness(df, issues)

        assert len(issues) == 1
        assert issues[0].details["null_percent"] == 20.0

    def test_warning_for_low_null_percentage(self):
        """
        BEHAVIOR_ID: DATA_QUAL_107
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_047
        """
        df = pd.DataFrame(
            {
                "a": [
                    1,
                    2,
                    3,
                    4,
                    5,
                    6,
                    7,
                    8,
                    9,
                    10,
                    11,
                    12,
                    13,
                    14,
                    15,
                    16,
                    17,
                    18,
                    19,
                    None,
                ],  # 5% null (below 10% threshold for ERROR)
            }
        )

        issues = []
        check_completeness(df, issues)

        assert issues[0].level == QualityCheckLevel.WARNING

    def test_error_for_high_null_percentage(self):
        """
        BEHAVIOR_ID: DATA_QUAL_108
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_048
        """
        df = pd.DataFrame(
            {
                "a": [None, None, None, 4, 5],  # 60% null
            }
        )

        issues = []
        check_completeness(df, issues)

        assert issues[0].level == QualityCheckLevel.ERROR


# ============================================================================
# E. UNIQUENESS CHECK
# ============================================================================


class TestUniquenessCheck:
    """CRITICAL: Must detect duplicate values."""

    def test_detects_duplicates(self):
        """
        BEHAVIOR_ID: DATA_QUAL_109
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_049
        """
        df = pd.DataFrame(
            {
                "id": [1, 2, 2, 3],  # Duplicate 2
            }
        )

        issues = []
        check_uniqueness(df, issues, "id")

        assert len(issues) == 1
        assert issues[0].details["duplicate_count"] == 1

    def test_no_issues_for_unique_column(self):
        """
        BEHAVIOR_ID: DATA_QUAL_110
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_050
        """
        df = pd.DataFrame(
            {
                "id": [1, 2, 3, 4],
            }
        )

        issues = []
        check_uniqueness(df, issues, "id")

        assert len(issues) == 0

    def test_handles_missing_column(self):
        """
        BEHAVIOR_ID: DATA_QUAL_111
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_051
        """
        df = pd.DataFrame(
            {
                "id": [1, 2, 3],
            }
        )

        issues = []
        check_uniqueness(df, issues, "nonexistent")

        assert len(issues) == 0


# ============================================================================
# F. RANGE CHECK
# ============================================================================


class TestRangeCheck:
    """CRITICAL: Must detect out-of-range values."""

    def test_detects_values_below_min(self):
        """
        BEHAVIOR_ID: DATA_QUAL_112
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_052
        """
        df = pd.DataFrame(
            {
                "value": [5, 10, 0, -5],  # 0 and -5 are below min of 1
            }
        )

        issues = []
        check_range(df, issues, "value", min_val=1, max_val=100)

        assert len(issues) == 1
        assert issues[0].details["out_of_range_count"] == 2

    def test_detects_values_above_max(self):
        """
        BEHAVIOR_ID: DATA_QUAL_113
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_053
        """
        df = pd.DataFrame(
            {
                "value": [50, 100, 150, 200],  # 150 and 200 are above max of 100
            }
        )

        issues = []
        check_range(df, issues, "value", min_val=0, max_val=100)

        assert len(issues) == 1
        assert issues[0].details["out_of_range_count"] == 2

    def test_no_issues_for_in_range_values(self):
        """
        BEHAVIOR_ID: DATA_QUAL_114
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_054
        """
        df = pd.DataFrame(
            {
                "value": [10, 20, 30, 40, 50],
            }
        )

        issues = []
        check_range(df, issues, "value", min_val=0, max_val=100)

        assert len(issues) == 0

    def test_range_handles_missing_column(self):
        """
        BEHAVIOR_ID: DATA_QUAL_115
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_055
        """
        df = pd.DataFrame(
            {
                "value": [1, 2, 3],
            }
        )

        issues = []
        check_range(df, issues, "nonexistent", min_val=0, max_val=100)

        assert len(issues) == 0


# ============================================================================
# G. EDGE CASES
# ============================================================================


class TestEdgeCases:
    """HIGH: Must handle edge cases."""

    def test_empty_dataframe(self):
        """
        BEHAVIOR_ID: DATA_QUAL_116
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_056
        """
        df = pd.DataFrame({"a": []})

        checker = DataQualityChecker()
        checker.add_check(check_completeness)

        result = checker.run_checks(df)

        assert result["total_checks"] == 1

    def test_single_row_dataframe_extended(self):
        """
        BEHAVIOR_ID: DATA_QUAL_117
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_057
        """
        df = pd.DataFrame({"a": [1]})

        checker = DataQualityChecker()
        checker.add_check(check_completeness)

        result = checker.run_checks(df)

        assert result["total_checks"] == 1
        assert result["passed"] is True

    def test_large_dataframe_extended(self):
        """
        BEHAVIOR_ID: DATA_QUAL_118
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_058
        """
        df = pd.DataFrame({"a": range(10000)})

        checker = DataQualityChecker()
        checker.add_check(check_completeness)

        result = checker.run_checks(df)

        assert result["total_checks"] == 1
        assert result["passed"] is True


# ============================================================================
# H. CONTRACT TESTS
# ============================================================================


class TestContractCompliance:
    """API contract stability."""

    def test_run_checks_returns_dict(self):
        """
        BEHAVIOR_ID: DATA_QUAL_119
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_059
        """
        checker = DataQualityChecker()

        df = pd.DataFrame({"a": [1, 2, 3]})
        result = checker.run_checks(df)

        assert isinstance(result, dict)
        assert "passed" in result
        assert "total_checks" in result
        assert "issues" in result

    def test_quality_issue_has_required_fields(self):
        """
        BEHAVIOR_ID: DATA_QUAL_120
        BEHAVIOR: BEHAVIOR_ID: DATA_QUAL_060
        """
        issue = QualityIssue(
            check_name="test",
            level=QualityCheckLevel.INFO,
            message="Test message",
            details={},
        )

        assert hasattr(issue, "check_name")
        assert hasattr(issue, "level")
        assert hasattr(issue, "message")
        assert hasattr(issue, "details")
