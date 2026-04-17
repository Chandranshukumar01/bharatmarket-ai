"""Tests for data_quality.py — all __len__ and __getitem__ use MagicMock (not AsyncMock).

Root cause of failures: AsyncMock for __len__/__getitem__ returns a coroutine
when called synchronously, causing TypeError/AttributeError in the production code.
"""

import pytest
from unittest.mock import MagicMock, patch

from backend.domain.common.data_quality import (
    QualityCheckLevel,
    QualityIssue,
    DataQualityChecker,
    check_completeness,
    check_uniqueness,
    check_range,
)


@pytest.mark.unit
def test_quality_check_level_enum():
    assert QualityCheckLevel.INFO.value == "info"
    assert QualityCheckLevel.WARNING.value == "warning"
    assert QualityCheckLevel.ERROR.value == "error"
    assert QualityCheckLevel.CRITICAL.value == "critical"


@pytest.mark.unit
def test_quality_issue_creation():
    issue = QualityIssue(
        check_name="completeness",
        level=QualityCheckLevel.ERROR,
        message="Column has null values",
        details={"column": "name", "count": 5},
    )
    assert issue.check_name == "completeness"
    assert issue.level == QualityCheckLevel.ERROR
    assert issue.details["count"] == 5


@pytest.mark.unit
def test_data_quality_checker_init():
    checker = DataQualityChecker()
    assert checker.checks == []
    assert checker.issues == []


@pytest.mark.unit
def test_add_check():
    checker = DataQualityChecker()
    checker.add_check(lambda df, issues: None)
    assert len(checker.checks) == 1


@pytest.mark.unit
def test_run_checks_no_pandas():
    checker = DataQualityChecker()
    with patch("backend.domain.common.data_quality.pd", None):
        with pytest.raises(RuntimeError, match="pandas is required"):
            checker.run_checks(None)


@pytest.mark.unit
def test_run_checks_success():
    checker = DataQualityChecker()

    def mock_check(df, issues):
        issues.append(
            QualityIssue(
                check_name="test",
                level=QualityCheckLevel.INFO,
                message="Test message",
                details={},
            )
        )

    checker.add_check(mock_check)
    mock_df = MagicMock()

    with patch("backend.domain.common.data_quality.pd") as mock_pd:
        mock_pd.DataFrame = MagicMock
        result = checker.run_checks(mock_df)
        assert result["passed"] is True
        assert result["total_checks"] == 1
        assert len(result["issues"]) == 1


@pytest.mark.unit
def test_run_checks_with_error():
    checker = DataQualityChecker()

    def mock_check(df, issues):
        issues.append(
            QualityIssue(
                check_name="error_check",
                level=QualityCheckLevel.ERROR,
                message="Error found",
                details={},
            )
        )

    checker.add_check(mock_check)
    mock_df = MagicMock()

    with patch("backend.domain.common.data_quality.pd") as mock_pd:
        mock_pd.DataFrame = MagicMock
        result = checker.run_checks(mock_df)
        assert result["passed"] is False


@pytest.mark.unit
def test_run_checks_with_critical():
    checker = DataQualityChecker()

    def mock_check(df, issues):
        issues.append(
            QualityIssue(
                check_name="critical_check",
                level=QualityCheckLevel.CRITICAL,
                message="Critical error",
                details={},
            )
        )

    checker.add_check(mock_check)
    mock_df = MagicMock()

    with patch("backend.domain.common.data_quality.pd") as mock_pd:
        mock_pd.DataFrame = MagicMock
        result = checker.run_checks(mock_df)
        assert result["passed"] is False


@pytest.mark.unit
def test_run_checks_exception_handling():
    checker = DataQualityChecker()

    def failing_check(df, issues):
        raise ValueError("Check failed")

    checker.add_check(failing_check)
    mock_df = MagicMock()

    with patch("backend.domain.common.data_quality.pd") as mock_pd:
        mock_pd.DataFrame = MagicMock
        result = checker.run_checks(mock_df)
        assert result["passed"] is False
        assert any("Check failed" in i["message"] for i in result["issues"])


# FIX: All __len__ and __getitem__ use MagicMock (sync), not AsyncMock.
# AsyncMock returns a coroutine on call, which Python's len() cannot handle.


@pytest.mark.unit
def test_check_completeness():
    issues = []
    mock_df = MagicMock()
    mock_df.isnull.return_value.sum.return_value = {"col1": 5, "col2": 0}
    mock_df.__len__ = MagicMock(return_value=100)  # FIX: was AsyncMock

    check_completeness(mock_df, issues)

    assert len(issues) == 1
    assert issues[0].check_name == "completeness"
    assert issues[0].details["column"] == "col1"


@pytest.mark.unit
def test_check_completeness_high_nulls():
    issues = []
    mock_df = MagicMock()
    mock_df.isnull.return_value.sum.return_value = {"col1": 20}
    mock_df.__len__ = MagicMock(return_value=100)  # FIX: was AsyncMock

    check_completeness(mock_df, issues)

    assert len(issues) == 1
    assert issues[0].level == QualityCheckLevel.ERROR


@pytest.mark.unit
def test_check_completeness_low_nulls():
    issues = []
    mock_df = MagicMock()
    mock_df.isnull.return_value.sum.return_value = {"col1": 5}
    mock_df.__len__ = MagicMock(return_value=100)  # FIX: was AsyncMock

    check_completeness(mock_df, issues)

    assert len(issues) == 1
    assert issues[0].level == QualityCheckLevel.WARNING


@pytest.mark.unit
def test_check_uniqueness():
    issues = []
    mock_df = MagicMock()
    mock_column = MagicMock()
    mock_column.duplicated.return_value.sum.return_value = 3
    mock_df.__getitem__ = MagicMock(return_value=mock_column)  # FIX: was AsyncMock

    check_uniqueness(mock_df, issues, "id")

    assert len(issues) == 1
    assert issues[0].check_name == "uniqueness"
    assert issues[0].details["duplicate_count"] == 3


@pytest.mark.unit
def test_check_uniqueness_no_duplicates():
    issues = []
    mock_df = MagicMock()
    mock_column = MagicMock()
    mock_column.duplicated.return_value.sum.return_value = 0
    mock_df.__getitem__ = MagicMock(return_value=mock_column)  # FIX: was AsyncMock

    check_uniqueness(mock_df, issues, "id")

    assert len(issues) == 0


@pytest.mark.unit
def test_check_range():
    """Test check_range with valid and invalid values."""
    import pandas as pd

    df = pd.DataFrame({"val": [10, 20, 30, 40, 50]})
    issues = []

    # All in range [0, 100]
    check_range(df, issues, "val", 0, 100)
    assert len(issues) == 0

    # Some out of range [15, 35]
    issues = []
    check_range(df, issues, "val", 15, 35)
    # 10, 40, 50 are out of range
    assert len(issues) == 1
    assert issues[0].details["out_of_range_count"] == 3


@pytest.mark.unit
def test_check_range_column_missing():
    """Test check_range when column is missing."""
    import pandas as pd

    df = pd.DataFrame({"other": [1, 2, 3]})
    issues = []
    check_range(df, issues, "val", 0, 10)
    assert len(issues) == 0


@pytest.mark.unit
def test_check_range_all_in_range():
    """Test check_range when all values are in range."""
    import pandas as pd

    df = pd.DataFrame({"val": [5, 6, 7]})
    issues = []
    check_range(df, issues, "val", 0, 10)
    assert len(issues) == 0
