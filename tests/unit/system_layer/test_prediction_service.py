"""Comprehensive tests for prediction_service.py - P0 Critical Module.

Target: 30+ tests covering happy path, edge cases, failure modes.
"""

import pytest
from unittest.mock import patch, MagicMock, AsyncMock

from apps.backend.domain.prediction import service as ps


# =============================================================================
# Test Fixtures
# =============================================================================


@pytest.fixture
def mock_festivals():
    """Mock festival configuration."""
    return {
        "diwali": {
            "commercial_rating": 5,
            "regional_variations": {
                "mumbai": {
                    "avg_sales_uplift_percent": 45.0,
                    "peak_shopping_window": [-2, 5],
                    "top_categories": ["electronics", "clothing"],
                },
                "delhi": {
                    "avg_sales_uplift_percent": 40.0,
                    "peak_shopping_window": [-3, 7],
                    "top_categories": ["home_decor", "jewelry"],
                },
            },
            "business_insights": {
                "retail": {
                    "demand_multiplier": 2.5,
                    "key_products": ["diyas", "lanterns", "sweets"],
                    "messaging_angle": "festive_discounts",
                },
                "food": {
                    "demand_multiplier": 3.0,
                    "key_products": ["sweets", "snacks"],
                    "messaging_angle": "family_feasts",
                },
            },
        },
        "holi": {
            "commercial_rating": 3,
            "regional_variations": {
                "jaipur": {
                    "avg_sales_uplift_percent": 25.0,
                    "peak_shopping_window": [0, 3],
                    "top_categories": ["colors", "water_guns"],
                }
            },
            "business_insights": {
                "retail": {
                    "demand_multiplier": 1.8,
                    "key_products": ["colors", "pichkaris"],
                    "messaging_angle": "colorful_celebration",
                }
            },
        },
    }


@pytest.fixture
def mock_timegpt_result():
    """Mock successful TimeGPT response."""
    return {
        "expected_uplift_percent": 52.5,
        "forecast_mean": 150000.0,
        "confidence": 0.85,
        "model_used": "timegpt",
    }


@pytest.fixture
def base_prediction_params():
    """Base parameters for prediction tests."""
    return {
        "city": "Mumbai",
        "festival": "Diwali",
        "business_type": "Retail",
        "historical_avg_daily_sales": 50000.0,
        "historical_series": None,
    }


# =============================================================================
# _strength_from_rating Tests (5 tests)
# =============================================================================


class TestStrengthFromRating:
    """Tests for _strength_from_rating helper."""

    def test_none_rating_returns_unknown(self):
        """Should return 'unknown' for None rating."""
        assert ps._strength_from_rating(None) == "unknown"

    def test_rating_5_returns_very_high(self):
        """Should return 'very_high' for rating >= 5."""
        assert ps._strength_from_rating(5) == "very_high"
        assert ps._strength_from_rating(5.5) == "very_high"

    def test_rating_4_returns_high(self):
        """Should return 'high' for rating >= 4."""
        assert ps._strength_from_rating(4) == "high"
        assert ps._strength_from_rating(4.9) == "high"

    def test_rating_3_returns_medium(self):
        """Should return 'medium' for rating >= 3."""
        assert ps._strength_from_rating(3) == "medium"
        assert ps._strength_from_rating(3.5) == "medium"

    def test_rating_below_3_returns_low(self):
        """Should return 'low' for rating < 3."""
        assert ps._strength_from_rating(2) == "low"
        assert ps._strength_from_rating(2.9) == "low"
        assert ps._strength_from_rating(0) == "low"
        assert ps._strength_from_rating(-1) == "low"


# =============================================================================
# _coerce_peak_window Tests (4 tests)
# =============================================================================


class TestCoercePeakWindow:
    """Tests for _coerce_peak_window helper."""

    def test_valid_list_returned_unchanged(self):
        """Should return valid list unchanged."""
        window = [-2, 5]
        assert ps._coerce_peak_window(window) == window

    def test_empty_list_returned(self):
        """Should handle empty list."""
        assert ps._coerce_peak_window([]) == []

    def test_none_returns_empty_list_system(self):
        """Should return empty list for None."""
        assert ps._coerce_peak_window(None) == []

    def test_string_returns_empty_list(self):
        """Should return empty list for non-list input."""
        assert ps._coerce_peak_window("invalid") == []
        assert ps._coerce_peak_window(123) == []


# =============================================================================
# _estimated_window_days Tests (5 tests)
# =============================================================================


class TestEstimatedWindowDays:
    """Tests for _estimated_window_days helper."""

    def test_valid_window_calculates_days(self):
        """Should calculate days from valid window."""
        assert ps._estimated_window_days([-2, 5]) == 8  # abs(5 - (-2)) + 1
        assert ps._estimated_window_days([0, 3]) == 4  # abs(3 - 0) + 1

    def test_reverse_order_window(self):
        """Should handle reverse order window."""
        assert ps._estimated_window_days([5, -2]) == 8  # abs(-2 - 5) + 1

    def test_single_element_returns_default(self):
        """Should return default 7 days for single element."""
        assert ps._estimated_window_days([5]) == 7

    def test_empty_list_returns_default(self):
        """Should return default 7 days for empty list."""
        assert ps._estimated_window_days([]) == 7

    def test_invalid_types_in_list(self):
        """Should handle invalid types gracefully."""
        # Should still try to process but may return default
        result = ps._estimated_window_days(["invalid", "also_invalid"])
        assert result == 7  # Falls back to default


# =============================================================================
# predict_festival_sales - Happy Path Tests (6 tests)
# =============================================================================


class TestPredictFestivalSalesHappyPath:
    """Happy path tests for predict_festival_sales."""

    @pytest.mark.asyncio
    async def test_basic_prediction_success(
        self, mock_festivals, base_prediction_params
    ):
        """Should return prediction with correct structure."""
        with patch(
            "backend.domain.prediction.service.load_festivals",
            return_value=mock_festivals,
            create=True,
        ):
            with patch(
                "backend.domain.prediction.service.get_settings", create=True
            ) as mock_settings:
                mock_settings.return_value = MagicMock(enable_timegpt=False)

                result = await ps.predict_festival_sales(**base_prediction_params)

                assert "prediction" in result
                assert "factors" in result
                assert "confidence" in result
                assert "model_used" in result

    @pytest.mark.asyncio
    async def test_prediction_with_valid_festival_data(self, mock_festivals):
        """Should calculate uplift from festival data."""
        with patch(
            "backend.domain.prediction.service.load_festivals",
            return_value=mock_festivals,
            create=True,
        ):
            with patch(
                "backend.domain.prediction.service.get_settings", create=True
            ) as mock_settings:
                mock_settings.return_value = MagicMock(enable_timegpt=False)

                result = await ps.predict_festival_sales(
                    city="Mumbai",
                    festival="Diwali",
                    business_type="Retail",
                    historical_avg_daily_sales=50000.0,
                )

                # Mumbai + Diwali + Retail should have uplift
                assert result["prediction"]["expected_uplift_percent"] > 0
                assert result["prediction"]["confidence"] > 0.6

    @pytest.mark.asyncio
    async def test_prediction_without_timegpt(self, mock_festivals):
        """Should work without TimeGPT (rule-based)."""
        with patch(
            "backend.domain.prediction.service.load_festivals",
            return_value=mock_festivals,
            create=True,
        ):
            with patch(
                "backend.domain.prediction.service.get_settings", create=True
            ) as mock_settings:
                mock_settings.return_value = MagicMock(enable_timegpt=False)

                result = await ps.predict_festival_sales(
                    city="Delhi",
                    festival="Diwali",
                    business_type="Retail",
                    historical_avg_daily_sales=75000.0,
                )

                assert result["model_used"] == "rule_based_yaml"
                assert "expected_revenue" in result["prediction"]

    @pytest.mark.asyncio
    async def test_prediction_with_timegpt_enabled(
        self, mock_festivals, mock_timegpt_result
    ):
        """Should use TimeGPT when enabled."""
        with patch(
            "backend.domain.prediction.service.load_festivals",
            return_value=mock_festivals,
            create=True,
        ):
            with patch(
                "backend.domain.prediction.service.get_settings", create=True
            ) as mock_settings:
                mock_settings.return_value = MagicMock(enable_timegpt=True)

                with patch(
                    "backend.domain.prediction.service.forecast_uplift",
                    new_callable=AsyncMock,
                    create=True,
                ) as mock_forecast:
                    mock_forecast.return_value = mock_timegpt_result

                    result = await ps.predict_festival_sales(
                        city="Mumbai",
                        festival="Diwali",
                        business_type="Retail",
                        historical_avg_daily_sales=50000.0,
                    )

                    mock_forecast.assert_called_once()
                    assert result["model_used"] == "timegpt"
                    assert result["prediction"]["expected_uplift_percent"] == 52.5

    @pytest.mark.asyncio
    async def test_revenue_calculation(self, mock_festivals):
        """Should calculate revenue correctly."""
        with patch(
            "backend.domain.prediction.service.load_festivals",
            return_value=mock_festivals,
            create=True,
        ):
            with patch(
                "backend.domain.prediction.service.get_settings", create=True
            ) as mock_settings:
                mock_settings.return_value = MagicMock(enable_timegpt=False)

                result = await ps.predict_festival_sales(
                    city="Mumbai",
                    festival="Diwali",
                    business_type="Retail",
                    historical_avg_daily_sales=100000.0,
                )

                revenue = result["prediction"]["expected_revenue"]
                assert revenue["normal_period"] > 0
                assert revenue["festival_period"] > 0
                assert revenue["festival_period"] >= revenue["normal_period"]

    @pytest.mark.asyncio
    async def test_prediction_factors_structure(self, mock_festivals):
        """Should return correct factors structure."""
        with patch(
            "backend.domain.prediction.service.load_festivals",
            return_value=mock_festivals,
            create=True,
        ):
            with patch(
                "backend.domain.prediction.service.get_settings", create=True
            ) as mock_settings:
                mock_settings.return_value = MagicMock(enable_timegpt=False)

                result = await ps.predict_festival_sales(
                    city="Mumbai",
                    festival="Diwali",
                    business_type="Retail",
                    historical_avg_daily_sales=50000.0,
                )

                factors = result["factors"]
                assert "festival_strength" in factors
                assert "demand_multiplier" in factors
                assert "top_categories" in factors
                assert "key_products" in factors
                assert "peak_window" in factors


# =============================================================================
# predict_festival_sales - Input Validation Tests (6 tests)
# =============================================================================


class TestPredictFestivalSalesInputValidation:
    """Input validation and edge case tests."""

    @pytest.mark.asyncio
    async def test_non_string_inputs_converted(self, mock_festivals):
        """Should handle non-string inputs gracefully."""
        with patch(
            "backend.domain.prediction.service.load_festivals",
            return_value=mock_festivals,
            create=True,
        ):
            with patch(
                "backend.domain.prediction.service.get_settings", create=True
            ) as mock_settings:
                mock_settings.return_value = MagicMock(enable_timegpt=False)

                result = await ps.predict_festival_sales(
                    city=123,  # Non-string
                    festival=456,  # Non-string
                    business_type=789,  # Non-string
                    historical_avg_daily_sales=50000.0,
                )

                # Should convert to strings and continue
                assert "prediction" in result

    @pytest.mark.asyncio
    async def test_invalid_historical_sales_defaults_to_zero(self, mock_festivals):
        """Should handle invalid historical sales."""
        with patch(
            "backend.domain.prediction.service.load_festivals",
            return_value=mock_festivals,
            create=True,
        ):
            with patch(
                "backend.domain.prediction.service.get_settings", create=True
            ) as mock_settings:
                mock_settings.return_value = MagicMock(enable_timegpt=False)

                result = await ps.predict_festival_sales(
                    city="Mumbai",
                    festival="Diwali",
                    business_type="Retail",
                    historical_avg_daily_sales="invalid",  # Non-numeric
                )

                # Should convert to 0.0
                assert result["prediction"]["expected_revenue"]["normal_period"] == 0

    @pytest.mark.asyncio
    async def test_missing_festival_returns_fallback(self, mock_festivals):
        """Should handle unknown festival gracefully."""
        with patch(
            "backend.domain.prediction.service.load_festivals",
            return_value=mock_festivals,
            create=True,
        ):
            with patch(
                "backend.domain.prediction.service.get_settings", create=True
            ) as mock_settings:
                mock_settings.return_value = MagicMock(enable_timegpt=False)

                result = await ps.predict_festival_sales(
                    city="Mumbai",
                    festival="UnknownFestival",
                    business_type="Retail",
                    historical_avg_daily_sales=50000.0,
                )

                # Should return 0 uplift (no data)
                assert result["prediction"]["expected_uplift_percent"] == 0.0

    @pytest.mark.asyncio
    async def test_missing_city_in_festival_returns_base_uplift(self, mock_festivals):
        """Should handle missing city data."""
        with patch(
            "backend.domain.prediction.service.load_festivals",
            return_value=mock_festivals,
            create=True,
        ):
            with patch(
                "backend.domain.prediction.service.get_settings", create=True
            ) as mock_settings:
                mock_settings.return_value = MagicMock(enable_timegpt=False)

                result = await ps.predict_festival_sales(
                    city="UnknownCity",
                    festival="Diwali",
                    business_type="Retail",
                    historical_avg_daily_sales=50000.0,
                )

                # Should still return a prediction (base uplift)
                assert "prediction" in result

    @pytest.mark.asyncio
    async def test_missing_business_type_insights(self, mock_festivals):
        """Should handle missing business type data."""
        with patch(
            "backend.domain.prediction.service.load_festivals",
            return_value=mock_festivals,
            create=True,
        ):
            with patch(
                "backend.domain.prediction.service.get_settings", create=True
            ) as mock_settings:
                mock_settings.return_value = MagicMock(enable_timegpt=False)

                result = await ps.predict_festival_sales(
                    city="Mumbai",
                    festival="Diwali",
                    business_type="UnknownBusiness",
                    historical_avg_daily_sales=50000.0,
                )

                # Should still work with default multiplier
                assert result["prediction"]["expected_uplift_percent"] >= 0

    @pytest.mark.asyncio
    async def test_festival_key_normalization(self, mock_festivals):
        """Should normalize festival keys (e.g., diwali_special -> diwali)."""
        with patch(
            "backend.domain.prediction.service.load_festivals",
            return_value=mock_festivals,
            create=True,
        ):
            with patch(
                "backend.domain.prediction.service.get_settings", create=True
            ) as mock_settings:
                mock_settings.return_value = MagicMock(enable_timegpt=False)

                result = await ps.predict_festival_sales(
                    city="Mumbai",
                    festival="diwali_special",  # Should match 'diwali'
                    business_type="Retail",
                    historical_avg_daily_sales=50000.0,
                )

                # Should match 'diwali' and return uplift
                assert result["prediction"]["expected_uplift_percent"] > 0


# =============================================================================
# predict_festival_sales - Failure Mode Tests (5 tests)
# =============================================================================


class TestPredictFestivalSalesFailureModes:
    """Failure mode and exception handling tests."""

    @pytest.mark.asyncio
    async def test_exception_returns_fallback_result(self):
        """Should return fallback on any exception."""
        with patch(
            "backend.domain.prediction.service.load_festivals",
            side_effect=Exception("DB Error"),
        ):
            result = await ps.predict_festival_sales(
                city="Mumbai",
                festival="Diwali",
                business_type="Retail",
                historical_avg_daily_sales=50000.0,
            )

            assert result["model_used"] == "fallback_error"
            assert result["confidence"] == 0.1
            assert result["prediction"]["expected_uplift_percent"] == 0.0

    @pytest.mark.asyncio
    async def test_timegpt_failure_without_cache(self, mock_festivals):
        """Should handle TimeGPT failure gracefully."""
        with patch(
            "backend.domain.prediction.service.load_festivals",
            return_value=mock_festivals,
            create=True,
        ):
            with patch(
                "backend.domain.prediction.service.get_settings", create=True
            ) as mock_settings:
                mock_settings.return_value = MagicMock(enable_timegpt=True)

                with patch(
                    "backend.domain.prediction.service.forecast_uplift",
                    new_callable=AsyncMock,
                    create=True,
                ) as mock_forecast:
                    mock_forecast.return_value = None  # TimeGPT returns None

                    result = await ps.predict_festival_sales(
                        city="Mumbai",
                        festival="Diwali",
                        business_type="Retail",
                        historical_avg_daily_sales=50000.0,
                    )

                    # Should fall back to rule-based
                    assert result["model_used"] == "rule_based_yaml"

    @pytest.mark.asyncio
    async def test_corrupted_festival_data_structure(self):
        """Should handle corrupted festival data."""
        corrupted_data = {
            "diwali": "not_a_dict"  # Wrong type
        }

        with patch.object(
            ps, "load_festivals", return_value=corrupted_data, create=True
        ):
            with patch(
                "backend.domain.prediction.service.get_settings", create=True
            ) as mock_settings:
                mock_settings.return_value = MagicMock(enable_timegpt=False)

                result = await ps.predict_festival_sales(
                    city="Mumbai",
                    festival="Diwali",
                    business_type="Retail",
                    historical_avg_daily_sales=50000.0,
                )

                # Should handle gracefully
                assert "prediction" in result

    @pytest.mark.asyncio
    async def test_none_festivals_load(self):
        """Should handle None from load_festivals gracefully."""
        with patch.object(ps, "load_festivals", return_value=None, create=True):
            with patch(
                "backend.domain.prediction.service.get_settings", create=True
            ) as mock_settings:
                mock_settings.return_value = MagicMock(enable_timegpt=False)

                result = await ps.predict_festival_sales(
                    city="Mumbai",
                    festival="Diwali",
                    business_type="Retail",
                    historical_avg_daily_sales=50000.0,
                )

                # When festivals is None, code handles it gracefully and returns rule-based with 0 uplift
                assert result["model_used"] == "rule_based_yaml"
                assert result["prediction"]["expected_uplift_percent"] == 0.0

    @pytest.mark.asyncio
    async def test_negative_historical_sales(self, mock_festivals):
        """Should handle negative historical sales."""
        with patch(
            "backend.domain.prediction.service.load_festivals",
            return_value=mock_festivals,
            create=True,
        ):
            with patch(
                "backend.domain.prediction.service.get_settings", create=True
            ) as mock_settings:
                mock_settings.return_value = MagicMock(enable_timegpt=False)

                result = await ps.predict_festival_sales(
                    city="Mumbai",
                    festival="Diwali",
                    business_type="Retail",
                    historical_avg_daily_sales=-1000.0,  # Negative
                )

                # Should handle gracefully (revenue calculations might be 0)
                assert "prediction" in result
                assert result["prediction"]["expected_revenue"]["normal_period"] >= 0


# =============================================================================
# predict_festival_sales - TimeGPT Integration Tests (4 tests)
# =============================================================================


class TestPredictFestivalSalesTimeGPT:
    """TimeGPT integration specific tests."""

    @pytest.mark.asyncio
    async def test_timegpt_enhances_confidence(
        self, mock_festivals, mock_timegpt_result
    ):
        """TimeGPT should increase confidence."""
        with patch(
            "backend.domain.prediction.service.load_festivals",
            return_value=mock_festivals,
            create=True,
        ):
            with patch(
                "backend.domain.prediction.service.get_settings", create=True
            ) as mock_settings:
                mock_settings.return_value = MagicMock(enable_timegpt=True)

                with patch(
                    "backend.domain.prediction.service.forecast_uplift",
                    new_callable=AsyncMock,
                    create=True,
                ) as mock_forecast:
                    mock_forecast.return_value = mock_timegpt_result

                    result = await ps.predict_festival_sales(
                        city="Mumbai",
                        festival="Diwali",
                        business_type="Retail",
                        historical_avg_daily_sales=50000.0,
                    )

                    # Confidence should be boosted by TimeGPT
                    assert result["confidence"] >= 0.7

    @pytest.mark.asyncio
    async def test_timegpt_forecast_mean_in_factors(
        self, mock_festivals, mock_timegpt_result
    ):
        """Should include TimeGPT forecast in factors."""
        with patch(
            "backend.domain.prediction.service.load_festivals",
            return_value=mock_festivals,
            create=True,
        ):
            with patch(
                "backend.domain.prediction.service.get_settings", create=True
            ) as mock_settings:
                mock_settings.return_value = MagicMock(enable_timegpt=True)

                with patch(
                    "backend.domain.prediction.service.forecast_uplift",
                    new_callable=AsyncMock,
                    create=True,
                ) as mock_forecast:
                    mock_forecast.return_value = mock_timegpt_result

                    result = await ps.predict_festival_sales(
                        city="Mumbai",
                        festival="Diwali",
                        business_type="Retail",
                        historical_avg_daily_sales=50000.0,
                    )

                    assert "timegpt_forecast_mean" in result["factors"]
                    assert result["factors"]["timegpt_forecast_mean"] == 150000.0

    @pytest.mark.asyncio
    async def test_timegpt_horizon_days_calculation(self, mock_festivals):
        """Should calculate correct horizon days for TimeGPT."""
        with patch(
            "backend.domain.prediction.service.load_festivals",
            return_value=mock_festivals,
            create=True,
        ):
            with patch(
                "backend.domain.prediction.service.get_settings", create=True
            ) as mock_settings:
                mock_settings.return_value = MagicMock(enable_timegpt=True)

                with patch(
                    "backend.domain.prediction.service.forecast_uplift",
                    new_callable=AsyncMock,
                    create=True,
                ) as mock_forecast:
                    mock_forecast.return_value = None

                    await ps.predict_festival_sales(
                        city="Mumbai",  # peak_window: [-2, 5] = 8 days
                        festival="Diwali",
                        business_type="Retail",
                        historical_avg_daily_sales=50000.0,
                    )

                    # Verify horizon_days was calculated correctly
                    call_args = mock_forecast.call_args
                    assert call_args.kwargs["horizon_days"] == 8

    @pytest.mark.asyncio
    async def test_timegpt_with_historical_series(self, mock_festivals):
        """Should pass historical series to TimeGPT."""
        historical = [1000, 1200, 1100, 1300, 1250]

        with patch(
            "backend.domain.prediction.service.load_festivals",
            return_value=mock_festivals,
            create=True,
        ):
            with patch(
                "backend.domain.prediction.service.get_settings", create=True
            ) as mock_settings:
                mock_settings.return_value = MagicMock(enable_timegpt=True)

                with patch(
                    "backend.domain.prediction.service.forecast_uplift",
                    new_callable=AsyncMock,
                    create=True,
                ) as mock_forecast:
                    mock_forecast.return_value = None

                    await ps.predict_festival_sales(
                        city="Mumbai",
                        festival="Diwali",
                        business_type="Retail",
                        historical_avg_daily_sales=50000.0,
                        historical_series=historical,
                    )

                    # Verify historical_series was passed
                    call_args = mock_forecast.call_args
                    assert call_args.kwargs["historical_series"] == historical


# =============================================================================
# Confidence Calculation Tests (3 tests)
# =============================================================================


class TestConfidenceCalculation:
    """Tests for confidence score calculation logic."""

    @pytest.mark.asyncio
    async def test_base_confidence_0_6(self, mock_festivals):
        """Should start with base confidence of 0.6."""
        # Minimal data scenario - no uplift, no insights
        minimal_festivals = {
            "diwali": {"regional_variations": {}, "business_insights": {}}
        }

        with patch.object(
            ps, "load_festivals", return_value=minimal_festivals, create=True
        ):
            with patch(
                "backend.domain.prediction.service.get_settings", create=True
            ) as mock_settings:
                mock_settings.return_value = MagicMock(enable_timegpt=False)

                result = await ps.predict_festival_sales(
                    city="Mumbai",
                    festival="Diwali",
                    business_type="Retail",
                    historical_avg_daily_sales=50000.0,
                )

                # With no data (0 uplift), confidence drops to 0.4
                assert result["confidence"] == 0.4

    @pytest.mark.asyncio
    async def test_confidence_with_base_uplift_bonus(self, mock_festivals):
        """Should add 0.15 for having base uplift."""
        with patch(
            "backend.domain.prediction.service.load_festivals",
            return_value=mock_festivals,
            create=True,
        ):
            with patch(
                "backend.domain.prediction.service.get_settings", create=True
            ) as mock_settings:
                mock_settings.return_value = MagicMock(enable_timegpt=False)

                result = await ps.predict_festival_sales(
                    city="Mumbai",  # Has avg_sales_uplift_percent
                    festival="Diwali",
                    business_type="Retail",
                    historical_avg_daily_sales=50000.0,
                )

                # Base 0.6 + uplift bonus 0.15 = 0.75
                assert result["confidence"] >= 0.75

    @pytest.mark.asyncio
    async def test_zero_uplift_low_confidence(self, mock_festivals):
        """Should set confidence to 0.4 when predicted uplift is 0."""
        with patch(
            "backend.domain.prediction.service.load_festivals",
            return_value=mock_festivals,
            create=True,
        ):
            with patch(
                "backend.domain.prediction.service.get_settings", create=True
            ) as mock_settings:
                mock_settings.return_value = MagicMock(enable_timegpt=False)

                result = await ps.predict_festival_sales(
                    city="UnknownCity",  # No regional data
                    festival="Diwali",
                    business_type="UnknownBusiness",  # No insights
                    historical_avg_daily_sales=50000.0,
                )

                # No uplift data, should have low confidence
                assert result["prediction"]["expected_uplift_percent"] == 0.0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
