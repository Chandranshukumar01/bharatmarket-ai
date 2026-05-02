"""Data quality validation for ETL pipelines."""

from typing import Dict, Any, List, Callable
from dataclasses import dataclass
from enum import Enum
import logging

try:
    import pandas as pd
except Exception:  # pragma: no cover - optional dependency guard
    pd = None  # type: ignore[assignment]

logger = logging.getLogger(__name__)


class QualityCheckLevel(Enum):
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


@dataclass
class QualityIssue:
    check_name: str
    level: QualityCheckLevel
    message: str
    details: Dict[str, Any]


class DataQualityChecker:
    """Run data quality checks on datasets."""

    def __init__(self):
        self.checks: List[Callable] = []
        self.issues: List[QualityIssue] = []

    def add_check(self, check_fn: Callable):
        """Add a custom quality check."""
        self.checks.append(check_fn)

    def run_checks(self, data: pd.DataFrame) -> Dict[str, Any]:
        """Run all registered checks on data."""
        if pd is None:
            raise RuntimeError("pandas is required for data quality checks")
        self.issues = []

        for check in self.checks:
            try:
                check(data, self.issues)
            except Exception as e:
                self.issues.append(
                    QualityIssue(
                        check_name=check.__name__,
                        level=QualityCheckLevel.ERROR,
                        message=f"Check failed: {e}",
                        details={},
                    )
                )

        error_count = len(
            [i for i in self.issues if i.level == QualityCheckLevel.ERROR]
        )
        critical_count = len(
            [i for i in self.issues if i.level == QualityCheckLevel.CRITICAL]
        )

        return {
            "passed": error_count == 0 and critical_count == 0,
            "total_checks": len(self.checks),
            "issues": [
                {
                    "check": i.check_name,
                    "level": i.level.value,
                    "message": i.message,
                    "details": i.details,
                }
                for i in self.issues
            ],
        }


def check_completeness(df: pd.DataFrame, issues: List[QualityIssue]):
    """Check for missing values."""
    null_counts = df.isnull().sum()
    for col, count in null_counts.items():
        if count > 0:
            pct = (count / len(df)) * 100
            level = QualityCheckLevel.ERROR if pct > 10 else QualityCheckLevel.WARNING
            issues.append(
                QualityIssue(
                    check_name="completeness",
                    level=level,
                    message=f"Column '{col}' has {count} null values ({pct:.1f}%)",
                    details={"column": col, "null_count": count, "null_percent": pct},
                )
            )


def check_uniqueness(df: pd.DataFrame, issues: List[QualityIssue], column: str):
    """Check for duplicate values."""
    duplicates = df[column].duplicated().sum()
    if duplicates > 0:
        issues.append(
            QualityIssue(
                check_name="uniqueness",
                level=QualityCheckLevel.ERROR,
                message=f"Column '{column}' has {duplicates} duplicate values",
                details={"column": column, "duplicate_count": duplicates},
            )
        )


def check_range(
    df: pd.DataFrame,
    issues: List[QualityIssue],
    column: str,
    min_val: float,
    max_val: float,
):
    """Check if values are within expected range."""
    if column not in df.columns:
        return

    out_of_range = df[(df[column] < min_val) | (df[column] > max_val)]
    if len(out_of_range) > 0:
        issues.append(
            QualityIssue(
                check_name="range_check",
                level=QualityCheckLevel.ERROR,
                message=f"Column '{column}' has {len(out_of_range)} values out of range [{min_val}, {max_val}]",
                details={"column": column, "out_of_range_count": len(out_of_range)},
            )
        )
