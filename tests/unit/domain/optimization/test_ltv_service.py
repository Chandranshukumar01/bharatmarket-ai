"""Unit tests for Predictive LTV Service pure logic and heuristics.

Risk Score: HIGH — Core financial prediction logic with zero prior coverage.
Focus: Fallback heuristics, RFM extraction, and model validation.
"""

import pytest
from datetime import datetime, timezone, timedelta
from uuid import uuid4
from unittest.mock import MagicMock

from apps.backend.domain.optimization.ltv_service import (
    LTVService,
    LTVResult,
)

class TestLTVModel:
    """MEDIUM: LTVResult model validation."""

    def test_ltv_result_validation(self):
        """
        BEHAVIOR_ID: LTV_001
        BEHAVIOR: Validates that LTVResult handles valid data
        """
        data = {
            "customer_id": str(uuid4()),
            "predicted_90d_spend": 1500.50,
            "confidence_score": 0.85,
            "reasoning": "Test reasoning"
        }
        result = LTVResult(**data)
        assert result.predicted_90d_spend == 1500.50
        assert result.confidence_score == 0.85

class TestLTVHeuristics:
    """CRITICAL: Heuristic fallback logic must be mathematically sound."""

    def setup_method(self):
        self.service = LTVService()

    def test_fallback_high_recency_high_frequency(self):
        """
        BEHAVIOR_ID: LTV_002
        BEHAVIOR: High recency (<30d) and high frequency (>5 orders) multiplier
        """
        rfm = {
            "id": "cust_1",
            "avg_order_value": 1000.0,
            "days_since_last_order": 10,
            "total_orders": 10
        }
        result = self.service._get_fallback_result("cust_1", rfm)
        # 1000 * 1.5 = 1500
        assert result.predicted_90d_spend == 1500.0
        assert result.confidence_score == 0.3

    def test_fallback_high_recency_low_frequency(self):
        """
        BEHAVIOR_ID: LTV_003
        BEHAVIOR: High recency (<30d) but low frequency (<=5 orders) multiplier
        """
        rfm = {
            "id": "cust_2",
            "avg_order_value": 1000.0,
            "days_since_last_order": 10,
            "total_orders": 3
        }
        result = self.service._get_fallback_result("cust_2", rfm)
        # 1000 * 1.0 = 1000
        assert result.predicted_90d_spend == 1000.0

    def test_fallback_medium_recency(self):
        """
        BEHAVIOR_ID: LTV_004
        BEHAVIOR: Medium recency (30-90d) multiplier
        """
        rfm = {
            "id": "cust_3",
            "avg_order_value": 1000.0,
            "days_since_last_order": 45,
            "total_orders": 5
        }
        result = self.service._get_fallback_result("cust_3", rfm)
        # 1000 * 0.5 = 500
        assert result.predicted_90d_spend == 500.0

    def test_fallback_low_recency(self):
        """
        BEHAVIOR_ID: LTV_005
        BEHAVIOR: Low recency (>90d) multiplier
        """
        rfm = {
            "id": "cust_4",
            "avg_order_value": 1000.0,
            "days_since_last_order": 120,
            "total_orders": 5
        }
        result = self.service._get_fallback_result("cust_4", rfm)
        # 1000 * 0.1 = 100
        assert result.predicted_90d_spend == 100.0

class TestRFMExtraction:
    """HIGH: RFM data extraction from Customer entities."""

    def setup_method(self):
        self.service = LTVService()

    def test_extract_rfm_with_timezone_aware_date(self):
        """
        BEHAVIOR_ID: LTV_006
        BEHAVIOR: Correctly calculates recency with TZ-aware dates
        """
        customer = MagicMock()
        customer.id = uuid4()
        customer.total_orders = 5
        customer.total_revenue = 5000.0
        customer.avg_order_value = 1000.0
        customer.last_order_at = datetime.now(timezone.utc) - timedelta(days=10)
        customer.city_tier = 1

        rfm = self.service._extract_rfm(customer)
        assert rfm["days_since_last_order"] == 10
        assert rfm["total_orders"] == 5

    def test_extract_rfm_with_no_orders(self):
        """
        BEHAVIOR_ID: LTV_007
        BEHAVIOR: Handles customer with no previous orders
        """
        customer = MagicMock()
        customer.id = uuid4()
        customer.total_orders = 0
        customer.total_revenue = 0.0
        customer.avg_order_value = 0.0
        customer.last_order_at = None
        customer.city_tier = 2

        rfm = self.service._extract_rfm(customer)
        assert rfm["days_since_last_order"] == 365 # Default
        assert rfm["total_orders"] == 0
