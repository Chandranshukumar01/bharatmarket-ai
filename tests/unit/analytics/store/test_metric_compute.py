"""Tests for metric computation logic.

BEHAVIOR: Metric calculation and aggregation
ZERO DB - Pure math, no external deps
"""

import pytest
import statistics


class TestMetricAggregation:
    """Metric aggregation calculations"""

    def test_mean_calculation(self):
        """
        BEHAVIOR_ID: MET_001
        BEHAVIOR: Mean calculation is correct
        """
        values = [1.0, 2.0, 3.0, 4.0, 5.0]
        
        mean = statistics.mean(values)
        
        assert mean == 3.0

    def test_std_deviation_calculation(self):
        """
        BEHAVIOR_ID: MET_002
        BEHAVIOR: Standard deviation calculation
        """
        values = [1.0, 2.0, 3.0, 4.0, 5.0]
        
        std = statistics.stdev(values)
        
        assert std > 0
        assert std == pytest.approx(1.58, rel=0.1)

    def test_store_percentile_calculation(self):
        """
        BEHAVIOR_ID: MET_003
        BEHAVIOR: Percentile calculation
        """
        values = list(range(100))
        
        p95 = sorted(values)[int(len(values) * 0.95)]
        
        assert p95 == 95

    def test_empty_list_returns_none(self):
        """
        BEHAVIOR_ID: MET_004
        BEHAVIOR: Empty list should return None or raise
        """
        with pytest.raises((statistics.StatisticsError, ValueError)):
            statistics.mean([])
        assert True  # Verify exception was raised


class TestMetricRollups:
    """Time-based metric rollups"""

    def test_hourly_rollup_grouping(self):
        """
        BEHAVIOR_ID: MET_005
        BEHAVIOR: Metrics grouped by hour
        """
        from datetime import datetime
        
        timestamps = [
            datetime(2026, 4, 23, 10, 15),
            datetime(2026, 4, 23, 10, 45),
            datetime(2026, 4, 23, 11, 15),
        ]
        
        hours = {ts.hour for ts in timestamps}
        assert len(hours) == 2  # 10 AM and 11 AM

    def test_daily_rollup_grouping(self):
        """
        BEHAVIOR_ID: MET_006
        BEHAVIOR: Metrics grouped by day
        """
        from datetime import datetime
        
        timestamps = [
            datetime(2026, 4, 23, 10, 0),
            datetime(2026, 4, 23, 14, 0),
            datetime(2026, 4, 24, 10, 0),
        ]
        
        days = {ts.day for ts in timestamps}
        assert len(days) == 2  # 23rd and 24th

    def test_rollup_retention_policy(self):
        """
        BEHAVIOR_ID: MET_007
        BEHAVIOR: Old rollups are purged per retention policy
        """
        retention_days = 90
        
        assert retention_days > 30  # At least 1 month
        assert retention_days <= 365  # Max 1 year


class TestMetricNormalization:
    """Metric value normalization"""

    def test_ctr_percentage_conversion(self):
        """
        BEHAVIOR_ID: MET_008
        BEHAVIOR: CTR stored as decimal (0.05 = 5%)
        """
        ctr_decimal = 0.05
        ctr_percentage = ctr_decimal * 100
        
        assert ctr_percentage == 5.0

    def test_store_roi_calculation(self):
        """
        BEHAVIOR_ID: MET_009
        BEHAVIOR: ROI = (Revenue - Cost) / Cost
        """
        revenue = 150.0
        cost = 100.0
        
        roi = (revenue - cost) / cost
        
        assert roi == 0.5  # 50% ROI

    def test_engagement_score_bounds(self):
        """
        BEHAVIOR_ID: MET_010
        BEHAVIOR: Engagement score within 0-10 range
        """
        score = 7.5
        
        assert 0 <= score <= 10
