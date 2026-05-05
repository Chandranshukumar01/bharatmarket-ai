"""Tests for pricing_engine.py (backend/domain/common/optimization/pricing_engine.py).

Dynamic Pricing & A/B Testing Engine tests.
"""

from unittest.mock import AsyncMock, MagicMock, patch
from uuid import UUID

import pytest

from apps.backend.domain.common.optimization.pricing_engine import (
    PricingEngine,
    get_pricing_engine,
)


def create_null_session_mock():
    """Create a mock that acts as async context manager returning None."""
    mock = MagicMock()
    mock.__aenter__ = AsyncMock(return_value=None)
    mock.__aexit__ = AsyncMock(return_value=None)
    return mock


def create_valid_session_mock():
    """Create a mock that acts as async context manager returning a valid session."""
    mock_session = AsyncMock()
    mock_session.commit = AsyncMock()
    mock_session.rollback = AsyncMock()

    # Create mock context manager
    mock_cm = MagicMock()
    mock_cm.__aenter__ = AsyncMock(return_value=mock_session)
    mock_cm.__aexit__ = AsyncMock(return_value=None)

    return mock_cm, mock_session


@pytest.mark.unit
def test_pricing_engine_init():
    """Test PricingEngine initialization."""
    engine = PricingEngine()

    assert engine.max_discount_limit == 35.0


@pytest.mark.unit
@pytest.mark.asyncio
async def test_get_recommended_offer_champion():
    """Test offer for champion segment."""
    engine = PricingEngine()

    mock_cm, mock_session = create_valid_session_mock()
    with patch(
        "backend.domain.common.optimization.pricing_engine.get_async_session",
        return_value=mock_cm,
    ):
        result = await engine.get_recommended_offer(
            "Champions", UUID("12345678-1234-1234-1234-123456789abc")
        )

        assert result["type"] == "exclusivity"
        assert result["value"] == 0
        assert "Early Access" in result["label"]


@pytest.mark.unit
@pytest.mark.asyncio
async def test_get_recommended_offer_big_spender():
    """Test offer for big spender segment."""
    engine = PricingEngine()

    mock_cm, mock_session = create_valid_session_mock()
    with patch(
        "backend.domain.common.optimization.pricing_engine.get_async_session",
        return_value=mock_cm,
    ):
        result = await engine.get_recommended_offer(
            "Big Spenders", UUID("12345678-1234-1234-1234-123456789abc")
        )

        assert result["type"] == "shipping"
        assert result["value"] == 0
        assert "Shipping" in result["label"]


@pytest.mark.unit
@pytest.mark.asyncio
async def test_get_recommended_offer_price_sensitive():
    """Test offer for price sensitive segment."""
    engine = PricingEngine()

    mock_cm, mock_session = create_valid_session_mock()
    with patch(
        "backend.domain.common.optimization.pricing_engine.get_async_session",
        return_value=mock_cm,
    ):
        result = await engine.get_recommended_offer(
            "Price Sensitive", UUID("12345678-1234-1234-1234-123456789abc")
        )

        assert result["type"] == "discount"
        assert result["value"] == 25
        assert "25%" in result["label"]


@pytest.mark.unit
@pytest.mark.asyncio
async def test_get_recommended_offer_bargain():
    """Test offer for bargain hunter segment."""
    engine = PricingEngine()

    mock_cm, mock_session = create_valid_session_mock()
    with patch(
        "backend.domain.common.optimization.pricing_engine.get_async_session",
        return_value=mock_cm,
    ):
        result = await engine.get_recommended_offer(
            "Bargain Hunters", UUID("12345678-1234-1234-1234-123456789abc")
        )

        assert result["type"] == "discount"
        assert result["value"] == 25


@pytest.mark.unit
@pytest.mark.asyncio
async def test_get_recommended_offer_no_session():
    """Test offer when no database session."""
    engine = PricingEngine()

    with patch(
        "backend.domain.common.optimization.pricing_engine.get_async_session",
        return_value=create_null_session_mock(),
    ):
        result = await engine.get_recommended_offer(
            "Unknown", UUID("12345678-1234-1234-1234-123456789abc")
        )

        assert result["type"] == "discount"
        assert result["value"] == 15  # Fallback offer


@pytest.mark.unit
@pytest.mark.asyncio
async def test_get_recommended_offer_with_winner():
    """Test offer when A/B test has winner."""
    engine = PricingEngine()

    mock_session = AsyncMock()

    # Mock test with winner
    mock_test = MagicMock()
    mock_test.winner_variant_id = UUID("12345678-1234-1234-1234-123456789abc")
    mock_test.id = UUID("12345678-1234-1234-1234-123456789abd")
    mock_test.business_id = UUID("12345678-1234-1234-1234-123456789abc")

    # Mock execute results
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = mock_test
    mock_session.execute.return_value = mock_result

    # Mock winner variant
    mock_winner = MagicMock()
    mock_winner.offer_details = {"type": "discount", "value": 30}
    mock_session.get.return_value = mock_winner

    with patch(
        "backend.domain.common.optimization.pricing_engine.get_async_session",
        return_value=mock_session,
    ):
        with patch.object(mock_session, "__aenter__", return_value=mock_session):
            with patch.object(mock_session, "__aexit__", return_value=None):
                result = await engine.get_recommended_offer(
                    "Regular", UUID("12345678-1234-1234-1234-123456789abc")
                )

                assert result["is_optimized"] is True
                assert result["type"] == "discount"


@pytest.mark.unit
def test_get_fallback_offer():
    """Test fallback offer generation."""
    engine = PricingEngine()

    result = engine._get_fallback_offer()

    assert result["type"] == "discount"
    assert result["value"] == 15
    assert "Welcome" in result["label"]


@pytest.mark.unit
@pytest.mark.asyncio
async def test_initialize_default_test():
    """Test default A/B test initialization."""
    engine = PricingEngine()

    mock_session = AsyncMock()
    mock_session.flush = AsyncMock()

    result = await engine._initialize_default_test(
        mock_session, UUID("12345678-1234-1234-1234-123456789abc")
    )

    assert result is not None
    assert result.name == "General Pricing Experiment"
    mock_session.add.assert_called()


@pytest.mark.unit
@pytest.mark.asyncio
async def test_optimize_test():
    """Test A/B test optimization."""
    engine = PricingEngine()

    mock_session = AsyncMock()
    mock_session.commit = AsyncMock()

    mock_test = MagicMock()
    mock_test.id = UUID("12345678-1234-1234-1234-123456789abe")
    mock_test.business_id = UUID("12345678-1234-1234-1234-123456789abc")

    # Create variants with different conversion rates
    variant1 = MagicMock()
    variant1.id = UUID("12345678-1234-1234-1234-123456789abf")
    variant1.send_count = 100
    variant1.conversion_count = 20  # 20%

    variant2 = MagicMock()
    variant2.id = UUID("12345678-1234-1234-1234-123456789ac0")
    variant2.send_count = 100
    variant2.conversion_count = 35  # 35% - winner

    variants = [variant1, variant2]

    await engine._optimize_test(mock_session, mock_test, variants)

    assert mock_test.winner_variant_id == variant2.id
    mock_session.commit.assert_called_once()


@pytest.mark.unit
@pytest.mark.asyncio
async def test_get_recommended_offer_exception_handling():
    """Test exception handling in get_recommended_offer."""
    engine = PricingEngine()

    mock_session = AsyncMock()
    mock_session.execute = MagicMock(side_effect=Exception("DB Error"))
    mock_session.rollback = AsyncMock()

    with patch(
        "backend.domain.common.optimization.pricing_engine.get_async_session",
        return_value=mock_session,
    ):
        with patch.object(mock_session, "__aenter__", return_value=mock_session):
            with patch.object(mock_session, "__aexit__", return_value=None):
                result = await engine.get_recommended_offer(
                    "Test", UUID("12345678-1234-1234-1234-123456789abc")
                )

                # Should return fallback offer
                assert result["type"] == "discount"
                assert result["value"] == 15


@pytest.mark.unit
def test_get_pricing_engine_singleton():
    """Test get_pricing_engine returns singleton."""
    engine1 = get_pricing_engine()
    engine2 = get_pricing_engine()

    assert engine1 is engine2
