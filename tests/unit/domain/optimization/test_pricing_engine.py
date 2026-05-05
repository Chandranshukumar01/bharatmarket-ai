"""Unit tests for Pricing Engine segment rules and fallbacks.

Risk Score: HIGH — Margin-critical pricing logic with zero prior coverage.
Focus: Segment-based routing, offer types, and fallback behavior.
"""

import pytest
from unittest.mock import MagicMock, AsyncMock
from uuid import uuid4

from apps.backend.infrastructure.optimization.pricing_engine import (
    PricingEngine,
)

class TestPricingRules:
    """CRITICAL: Segment-based offer determination rules."""

    def setup_method(self):
        self.engine = PricingEngine()
        self.mock_session = MagicMock()
        self.business_id = uuid4()

    @pytest.mark.asyncio
    async def test_champion_segment_offer(self):
        """
        BEHAVIOR_ID: PRICE_001
        BEHAVIOR: Champions must receive exclusivity offers (0% discount).
        """
        offer = await self.engine._determine_offer(
            self.mock_session, "Champions", self.business_id
        )
        assert offer["type"] == "exclusivity"
        assert offer["value"] == 0
        assert "VIP" in offer["label"]

    @pytest.mark.asyncio
    async def test_big_spender_segment_offer(self):
        """
        BEHAVIOR_ID: PRICE_002
        BEHAVIOR: Big Spenders must receive value-add offers like shipping.
        """
        offer = await self.engine._determine_offer(
            self.mock_session, "Big Spenders", self.business_id
        )
        assert offer["type"] == "shipping"
        assert offer["value"] == 0
        assert "Shipping" in offer["label"]

    @pytest.mark.asyncio
    async def test_price_sensitive_segment_offer(self):
        """
        BEHAVIOR_ID: PRICE_003
        BEHAVIOR: Price sensitive customers must receive high discounts (25%).
        """
        offer = await self.engine._determine_offer(
            self.mock_session, "Price Sensitive", self.business_id
        )
        assert offer["type"] == "discount"
        assert offer["value"] == 25

    @pytest.mark.asyncio
    async def test_segment_routing_case_insensitivity(self):
        """
        BEHAVIOR_ID: PRICE_004
        BEHAVIOR: Segment name matching must be case-insensitive.
        """
        offer = await self.engine._determine_offer(
            self.mock_session, "cHampIoN", self.business_id
        )
        assert offer["type"] == "exclusivity"

    @pytest.mark.asyncio
    async def test_unknown_segment_defaults_to_fallback_if_no_test(self):
        """
        BEHAVIOR_ID: PRICE_005
        BEHAVIOR: Unknown segments without active A/B tests should return fallback or rotate.
        """
        # Mocking session.execute to return no test
        self.mock_session.execute = AsyncMock(return_value=MagicMock(scalar_one_or_none=lambda: None))
        
        # We also need to mock _initialize_default_test to return a test with no variants to hit the fallback
        self.engine._initialize_default_test = AsyncMock(return_value=MagicMock(id=uuid4(), winner_variant_id=None))
        self.mock_session.execute.side_effect = [
            MagicMock(scalar_one_or_none=lambda: None), # For ABTest query
            MagicMock(scalars=lambda: MagicMock(all=lambda: [])) # For variants query
        ]

        offer = await self.engine._determine_offer(
            self.mock_session, "Regular Joe", self.business_id
        )
        # Should hit self._get_fallback_offer() in variants check
        assert offer["type"] == "discount"
        assert offer["value"] == 15

class TestFallbackMechanisms:
    """HIGH: Graceful degradation when logic fails."""

    def setup_method(self):
        self.engine = PricingEngine()

    def test_get_fallback_offer(self):
        """
        BEHAVIOR_ID: PRICE_006
        BEHAVIOR: Fallback offer should be 15% discount.
        """
        offer = self.engine._get_fallback_offer()
        assert offer["type"] == "discount"
        assert offer["value"] == 15
        assert "15%" in offer["label"]

    def test_max_discount_limit_constant(self):
        """
        BEHAVIOR_ID: PRICE_007
        BEHAVIOR: Margin floor limit should be exactly 35.0.
        """
        assert self.engine.max_discount_limit == 35.0
