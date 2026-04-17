"""Tests for ETL - Data Quality.

Uses: @deep-thinker, @hallucination-validator, @deep-researcher, @data-engineer, @test-runner-validator
"""

import pytest

# Mark all tests in this file as unit tests
pytestmark = pytest.mark.unit

import pandas as pd

from backend.services.data_quality import (
    DataQualityChecker,
    QualityIssue,
    QualityCheckLevel,
    check_completeness,
    check_uniqueness,
    check_range,
)


class TestDataQualityChecker:
    """Test suite for DataQualityChecker."""

    @pytest.fixture
    def checker(self):
        """Create fresh checker for each test."""
        return DataQualityChecker()

    @pytest.fixture
    def sample_df(self):
        """Create sample DataFrame."""
        return pd.DataFrame(
            {
                "id": [1, 2, 3, 4, 5],
                "name": ["Alice", "Bob", "Charlie", "Diana", "Eve"],
                "age": [25, 30, 35, 40, 45],
                "city": ["Mumbai", "Delhi", "Mumbai", "Chennai", "Delhi"],
            }
        )

    # ============================================================================
    # 1. Initialization Tests
    # ============================================================================

    def test_checker_initialization(self, checker):
        """Test checker initialization."""
        # Assert
        assert checker.checks == []
        assert checker.issues == []

    # ============================================================================
    # 2. Adding Custom Checks Tests
    # ============================================================================

    def test_add_check(self, checker):
        """Test adding custom check."""

        # Arrange
        def custom_check(df, issues):
            pass

        # Act
        checker.add_check(custom_check)

        # Assert
        assert len(checker.checks) == 1
        assert checker.checks[0] == custom_check

    def test_add_multiple_checks(self, checker):
        """Test adding multiple checks."""

        # Arrange
        def check1(df, issues):
            pass

        def check2(df, issues):
            pass

        # Act
        checker.add_check(check1)
        checker.add_check(check2)

        # Assert
        assert len(checker.checks) == 2

    # ============================================================================
    # 3. Running Checks Tests
    # ============================================================================

    def test_run_checks_no_issues(self, checker, sample_df):
        """Test running checks with no issues."""

        # Arrange
        def no_issue_check(df, issues):
            pass

        checker.add_check(no_issue_check)

        # Act
        result = checker.run_checks(sample_df)

        # Assert
        assert result["passed"] is True
        assert result["total_checks"] == 1
        assert len(result["issues"]) == 0

    def test_run_checks_with_issues(self, checker):
        """Test running checks that find issues."""

        # Arrange - Add a check that always adds an ERROR issue
        def error_check(df, issues):
            issues.append(
                QualityIssue(
                    check_name="error_check",
                    level=QualityCheckLevel.ERROR,
                    message="Error found",
                    details={},
                )
            )

        checker.add_check(error_check)
        df = pd.DataFrame({"col": [1, 2, 3]})

        # Act
        result = checker.run_checks(df)

        # Assert - With ERROR issue, should fail
        assert result["passed"] is False
        assert len(result["issues"]) > 0

    def test_run_checks_multiple_checks(self, checker, sample_df):
        """Test running multiple checks."""

        # Arrange
        def check1(df, issues):
            issues.append(
                QualityIssue("check1", QualityCheckLevel.INFO, "Info message", {})
            )

        def check2(df, issues):
            issues.append(
                QualityIssue("check2", QualityCheckLevel.WARNING, "Warning message", {})
            )

        checker.add_check(check1)
        checker.add_check(check2)

        # Act
        result = checker.run_checks(sample_df)

        # Assert
        assert result["total_checks"] == 2
        assert len(result["issues"]) == 2

    # ============================================================================
    # 4. Check Result Format Tests
    # ============================================================================

    def test_check_result_format(self, checker, sample_df):
        """Test check result format."""

        # Arrange
        def sample_check(df, issues):
            issues.append(
                QualityIssue(
                    check_name="test_check",
                    level=QualityCheckLevel.ERROR,
                    message="Test error",
                    details={"key": "value"},
                )
            )

        checker.add_check(sample_check)

        # Act
        result = checker.run_checks(sample_df)

        # Assert
        assert "passed" in result
        assert "total_checks" in result
        assert "issues" in result

        if result["issues"]:
            issue = result["issues"][0]
            assert "check" in issue
            assert "level" in issue
            assert "message" in issue
            assert "details" in issue

    # ============================================================================
    # 5. Issue Severity Tests
    # ============================================================================

    def test_passed_with_only_info_warnings(self, checker, sample_df):
        """Test passed=True with only INFO and WARNING issues."""

        # Arrange
        def info_check(df, issues):
            issues.append(QualityIssue("info", QualityCheckLevel.INFO, "Info", {}))

        def warning_check(df, issues):
            issues.append(
                QualityIssue("warn", QualityCheckLevel.WARNING, "Warning", {})
            )

        checker.add_check(info_check)
        checker.add_check(warning_check)

        # Act
        result = checker.run_checks(sample_df)

        # Assert - Should pass (only INFO/WARNING, no ERROR/CRITICAL)
        assert result["passed"] is True

    def test_failed_with_errors(self, checker, sample_df):
        """Test passed=False with ERROR issues."""

        # Arrange
        def error_check(df, issues):
            issues.append(QualityIssue("error", QualityCheckLevel.ERROR, "Error", {}))

        checker.add_check(error_check)

        # Act
        result = checker.run_checks(sample_df)

        # Assert
        assert result["passed"] is False

    def test_failed_with_critical(self, checker, sample_df):
        """Test passed=False with CRITICAL issues."""

        # Arrange
        def critical_check(df, issues):
            issues.append(
                QualityIssue("critical", QualityCheckLevel.CRITICAL, "Critical", {})
            )

        checker.add_check(critical_check)

        # Act
        result = checker.run_checks(sample_df)

        # Assert
        assert result["passed"] is False

    # ============================================================================
    # 6. Error Handling in Checks
    # ============================================================================

    def test_check_exception_handling(self, checker, sample_df):
        """Test handling exceptions in checks."""

        # Arrange
        def failing_check(df, issues):
            raise Exception("Check failed")

        checker.add_check(failing_check)

        # Act
        result = checker.run_checks(sample_df)

        # Assert
        assert result["passed"] is False
        assert len(result["issues"]) == 1
        assert result["issues"][0]["level"] == "error"
        assert "Check failed" in result["issues"][0]["message"]


class TestCheckCompleteness:
    """Test suite for check_completeness function."""

    def test_completeness_no_nulls(self):
        """Test completeness with no null values."""
        # Arrange
        df = pd.DataFrame({"col1": [1, 2, 3, 4, 5], "col2": ["a", "b", "c", "d", "e"]})
        issues = []

        # Act
        check_completeness(df, issues)

        # Assert
        assert len(issues) == 0

    def test_completeness_with_nulls_low_percentage(self):
        """Test completeness with low percentage of nulls (WARNING)."""
        # Arrange - 1 null out of 20 = 5% (should be WARNING, under 10% threshold)
        df = pd.DataFrame(
            {
                "col": [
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
                ]
            }
        )
        issues = []

        # Act
        check_completeness(df, issues)

        # Assert - 5% < 10% threshold, so should be WARNING
        assert len(issues) == 1
        assert issues[0].level == QualityCheckLevel.WARNING
        assert "5.0%" in issues[0].message

    def test_completeness_with_nulls_high_percentage(self):
        """Test completeness with high percentage of nulls (ERROR)."""
        # Arrange
        df = pd.DataFrame(
            {
                "col": [1, None, None, None, None]  # 4 nulls (80%)
            }
        )
        issues = []

        # Act
        check_completeness(df, issues)

        # Assert
        assert len(issues) == 1
        assert issues[0].level == QualityCheckLevel.ERROR
        assert "80.0%" in issues[0].message

    def test_completeness_multiple_columns(self):
        """Test completeness with multiple columns."""
        # Arrange
        df = pd.DataFrame(
            {
                "col1": [1, 2, None, 4, 5],  # 1 null
                "col2": [None, None, 3, 4, 5],  # 2 nulls (40%)
            }
        )
        issues = []

        # Act
        check_completeness(df, issues)

        # Assert
        assert len(issues) == 2

    def test_completeness_details(self):
        """Test completeness issue details."""
        # Arrange
        df = pd.DataFrame(
            {
                "test_col": [1, None, 3]  # 1 null
            }
        )
        issues = []

        # Act
        check_completeness(df, issues)

        # Assert
        assert issues[0].details["column"] == "test_col"
        assert issues[0].details["null_count"] == 1
        assert issues[0].details["null_percent"] == pytest.approx(33.33, 0.1)


class TestCheckUniqueness:
    """Test suite for check_uniqueness function."""

    def test_uniqueness_all_unique(self):
        """Test uniqueness with all unique values."""
        # Arrange
        df = pd.DataFrame({"id": [1, 2, 3, 4, 5]})
        issues = []

        # Act
        check_uniqueness(df, issues, "id")

        # Assert
        assert len(issues) == 0

    def test_uniqueness_with_duplicates(self):
        """Test uniqueness with duplicate values."""
        # Arrange
        df = pd.DataFrame(
            {
                "id": [1, 2, 2, 3, 3]  # 2 and 3 are duplicated
            }
        )
        issues = []

        # Act
        check_uniqueness(df, issues, "id")

        # Assert
        assert len(issues) == 1
        assert issues[0].level == QualityCheckLevel.ERROR
        assert "2 duplicate values" in issues[0].message

    def test_uniqueness_details(self):
        """Test uniqueness issue details."""
        # Arrange
        df = pd.DataFrame(
            {
                "email": ["a@test.com", "b@test.com", "a@test.com"]  # 1 duplicate
            }
        )
        issues = []

        # Act
        check_uniqueness(df, issues, "email")

        # Assert
        assert issues[0].details["column"] == "email"
        assert issues[0].details["duplicate_count"] == 1


class TestCheckRange:
    """Test suite for check_range function."""

    def test_range_all_within(self):
        """Test range check with all values within range."""
        # Arrange
        df = pd.DataFrame({"age": [20, 30, 40, 50, 60]})
        issues = []

        # Act
        check_range(df, issues, "age", 18, 65)

        # Assert
        assert len(issues) == 0

    def test_range_with_outliers(self):
        """Test range check with out of range values."""
        # Arrange
        df = pd.DataFrame(
            {
                "age": [15, 30, 40, 70]  # 15 and 70 out of range
            }
        )
        issues = []

        # Act
        check_range(df, issues, "age", 18, 65)

        # Assert
        assert len(issues) == 1
        assert issues[0].level == QualityCheckLevel.ERROR
        assert "2 values out of range" in issues[0].message

    def test_range_column_not_exists(self):
        """Test range check with non-existent column."""
        # Arrange
        df = pd.DataFrame({"age": [20, 30, 40]})
        issues = []

        # Act
        check_range(df, issues, "non_existent", 0, 100)

        # Assert - Should not raise, just return
        assert len(issues) == 0

    def test_range_details(self):
        """Test range issue details."""
        # Arrange
        df = pd.DataFrame(
            {
                "score": [-5, 50, 105]  # -5 and 105 out of range
            }
        )
        issues = []

        # Act
        check_range(df, issues, "score", 0, 100)

        # Assert
        assert issues[0].details["column"] == "score"
        assert issues[0].details["out_of_range_count"] == 2


class TestQualityIssue:
    """Test suite for QualityIssue dataclass."""

    def test_issue_creation(self):
        """Test creating quality issue."""
        # Act
        issue = QualityIssue(
            check_name="test_check",
            level=QualityCheckLevel.ERROR,
            message="Test message",
            details={"key": "value"},
        )

        # Assert
        assert issue.check_name == "test_check"
        assert issue.level == QualityCheckLevel.ERROR
        assert issue.message == "Test message"
        assert issue.details == {"key": "value"}

    def test_issue_levels(self):
        """Test all quality check levels."""
        # Arrange
        levels = [
            QualityCheckLevel.INFO,
            QualityCheckLevel.WARNING,
            QualityCheckLevel.ERROR,
            QualityCheckLevel.CRITICAL,
        ]

        # Act & Assert
        for level in levels:
            issue = QualityIssue("check", level, "msg", {})
            assert issue.level == level
            assert isinstance(level.value, str)


class TestIntegration:
    """Integration tests for data quality checks."""

    def test_full_quality_check_workflow(self):
        """Test complete quality check workflow."""
        # Arrange
        df = pd.DataFrame(
            {
                "id": [1, 2, 2, 4, 5],  # Duplicate in id
                "age": [25, 30, None, 150, 45],  # Null and outlier
                "score": [80, 90, 85, 95, 88],  # All good
            }
        )

        checker = DataQualityChecker()

        # Add various checks
        checker.add_check(lambda df, issues: check_completeness(df, issues))
        checker.add_check(lambda df, issues: check_uniqueness(df, issues, "id"))
        checker.add_check(lambda df, issues: check_range(df, issues, "age", 18, 100))

        # Act
        result = checker.run_checks(df)

        # Assert
        assert result["total_checks"] == 3
        assert result["passed"] is False  # Has ERROR level issues
        assert len(result["issues"]) >= 2  # At least duplicates and nulls

    def test_quality_check_with_real_data(self):
        """Test with realistic campaign data."""
        # Arrange
        campaign_data = pd.DataFrame(
            {
                "campaign_id": range(100),
                "user_id": [f"user_{i % 50}" for i in range(100)],  # Some duplicates
                "budget": [5000 + i * 100 for i in range(100)],
                "city": ["Mumbai", "Delhi", "Chennai"] * 33 + ["Mumbai"],
                "festival": ["Diwali", "Holi", "Eid", "Christmas"] * 25,
            }
        )

        # Introduce some data quality issues
        campaign_data.loc[10, "budget"] = None  # Null budget
        campaign_data.loc[20, "budget"] = -100  # Negative budget
        campaign_data.loc[30, "city"] = None  # Null city

        checker = DataQualityChecker()
        checker.add_check(check_completeness)
        checker.add_check(
            lambda df, issues: check_range(df, issues, "budget", 0, 1000000)
        )

        # Act
        result = checker.run_checks(campaign_data)

        # Assert
        assert result["total_checks"] == 2
        assert len(result["issues"]) > 0  # Should find the nulls
