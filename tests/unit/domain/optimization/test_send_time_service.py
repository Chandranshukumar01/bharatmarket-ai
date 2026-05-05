"""Unit tests for Send-Time Optimization Service fallbacks.

Risk Score: LOW — Mainly database/graph interaction, testing pure logic fallbacks.
Focus: Market default time predictions.
"""

from apps.backend.domain.optimization.send_time_service import (
    SendTimeService,
)


class TestSendTimeFallbacks:
    """HIGH: Correctness of market-average peak time fallbacks."""

    def setup_method(self):
        self.service = SendTimeService()

    def test_get_fallback_time_values(self):
        """
        BEHAVIOR_ID: SEND_001
        BEHAVIOR: Fallback should predict 19:00 (7 PM) for Indian markets
        """
        result = self.service._get_fallback_time()
        assert result["optimal_hour"] == 19
        assert "19:00" in result["label"]
        assert result["confidence"] == 0.45
        assert "Market Average" in result["basis"]

    def test_fallback_structure(self):
        """
        BEHAVIOR_ID: SEND_002
        BEHAVIOR: Ensures fallback output matches expected schema
        """
        result = self.service._get_fallback_time()
        keys = ["optimal_hour", "label", "confidence", "basis"]
        for key in keys:
            assert key in result
