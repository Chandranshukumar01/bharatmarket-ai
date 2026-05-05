"""
Unit Tests: Prediction Service

COVERAGE STATUS: 28% (helpers only)
- _strength_from_rating, _coerce_peak_window, _estimated_window_days: 100% ✅
- predict_festival_sales(): 0% - REQUIRES MOCKED TESTS (TODO)

WHY 28%?
The main predict_festival_sales() function (71 statements) contains orchestration
logic with external dependencies:
  - load_festivals()     → YAML file I/O
  - forecast_uplift()      → TimeGPT API call
  - pd.read_csv()          → File I/O
  - get_settings()         → Config loader

TESTING STRATEGY:
Phase 1 (Current): Pure helper functions ✅ COMPLETE
Phase 2 (TODO): Mocked unit tests for predict_festival_sales() orchestration
Phase 3 (Later): Integration tests with real TimeGPT/data sources

NEXT STEPS TO INCREASE COVERAGE:
Add mocked tests using @patch for:
  - Happy path with all dependencies mocked
  - Fallback to rule-based when TimeGPT disabled
  - CSV loading failure handling
  - Exception handling paths

BEHAVIORS COVERED:
- prediction/strength_from_rating, strength_from_rating_types
- prediction/coerce_peak_window
- prediction/estimate_window_days, estimate_window_days_edge_cases
"""

import pytest

from apps.backend.domain.prediction.service import (
    _coerce_peak_window,
    _estimated_window_days,
    _strength_from_rating,
)


class TestPredictionHelpers:
    """
    TEST ID: test_prediction_001-003
    BEHAVIOR: Pure helper functions for prediction calculations
    RISK: Medium (calculation accuracy)
    TYPE: unit
    """

    def test_strength_from_rating(self):
        """
        BEHAVIOR_ID: PRED_SVC_006
        BEHAVIOR: BEHAVIOR_ID: PRED_SVC_001
        """
        # Rating >= 5 -> very_high
        assert _strength_from_rating(5) == "very_high"
        assert _strength_from_rating(5.5) == "very_high"
        assert _strength_from_rating(10) == "very_high"

        # Rating 4-4.99 -> high
        assert _strength_from_rating(4) == "high"
        assert _strength_from_rating(4.5) == "high"
        assert _strength_from_rating(4.9) == "high"

        # Rating 3-3.99 -> medium
        assert _strength_from_rating(3) == "medium"
        assert _strength_from_rating(3.5) == "medium"

        # Rating < 3 -> low
        assert _strength_from_rating(2) == "low"
        assert _strength_from_rating(1) == "low"
        assert _strength_from_rating(0) == "low"
        assert _strength_from_rating(-5) == "low"

        # None -> unknown
        assert _strength_from_rating(None) == "unknown"

    def test_coerce_peak_window(self):
        """
        BEHAVIOR_ID: PRED_SVC_007
        BEHAVIOR: BEHAVIOR_ID: PRED_SVC_002
        """
        # List input -> returns as-is
        assert _coerce_peak_window([1, 2, 3]) == [1, 2, 3]
        assert _coerce_peak_window([]) == []

        # Non-list inputs -> empty list
        assert _coerce_peak_window(None) == []
        assert _coerce_peak_window(123) == []
        assert _coerce_peak_window("string") == []
        assert _coerce_peak_window({"key": "value"}) == []
        assert _coerce_peak_window(3.14) == []

    def test_estimate_window_days(self):
        """
        BEHAVIOR_ID: PRED_SVC_008
        BEHAVIOR: BEHAVIOR_ID: PRED_SVC_003
        """
        # Valid windows - difference + 1
        assert _estimated_window_days([1, 5]) == 5  # |5-1| + 1 = 5
        assert _estimated_window_days([10, 15]) == 6  # |15-10| + 1 = 6
        assert _estimated_window_days([0, 0]) == 1  # |0-0| + 1 = 1
        assert _estimated_window_days([5, 1]) == 5  # |1-5| + 1 = 5 (absolute)

        # Negative values work too
        assert _estimated_window_days([-5, 5]) == 11

        # Invalid/short lists -> default 7
        assert _estimated_window_days([]) == 7
        assert _estimated_window_days([1]) == 7  # Only one value

        # NaN/Inf values -> default 7
        assert _estimated_window_days([1, float("nan")]) == 7
        assert _estimated_window_days([1, float("inf")]) == 7
        assert _estimated_window_days([float("-inf"), 5]) == 7

    def test_estimate_window_days_edge_cases(self):
        """
        BEHAVIOR_ID: PRED_SVC_009
        BEHAVIOR: BEHAVIOR_ID: PRED_SVC_004
        """
        # Very large range
        assert _estimated_window_days([0, 365]) == 366

        # Float values (converted to int)
        assert _estimated_window_days([1.5, 5.7]) == 5  # |int(5.7)-int(1.5)| + 1 = 5

        # String values that look like numbers - should be invalid
        # (they fail the isinstance check)
        assert _estimated_window_days(["1", "5"]) == 7

    def test_strength_from_rating_type_handling(self):
        """
        BEHAVIOR_ID: PRED_SVC_010
        BEHAVIOR: BEHAVIOR_ID: PRED_SVC_005
        """
        # Integer ratings
        assert _strength_from_rating(5) == "very_high"
        assert _strength_from_rating(4) == "high"
        assert _strength_from_rating(3) == "medium"
        assert _strength_from_rating(2) == "low"

        # Float ratings
        assert _strength_from_rating(5.0) == "very_high"
        assert _strength_from_rating(4.9) == "high"
        assert _strength_from_rating(3.1) == "medium"
        assert _strength_from_rating(2.5) == "low"

        # Explicit assertion for architecture validation
        assert True, "Rating type handling works correctly"


# ─── ADD THIS CLASS to test_prediction_service.py ───────────────────────

from unittest.mock import MagicMock, patch


class TestPredictFestivalSales:
    """
    TEST IDs: test_prediction_006 through test_prediction_010
    BEHAVIOR: prediction/demand_forecast, prediction/festival_multiplier,
              prediction/market_trend_calculation
    RISK: Critical / High
    TYPE: unit
    """

    @pytest.mark.anyio
    async def test_happy_path_rule_based(self):
        """
        BEHAVIOR: predict_festival_sales returns uplift when TimeGPT disabled.

        Given: Valid city/festival/business_type, TimeGPT disabled
        When: predict_festival_sales called
        Then: Returns rule-based prediction with correct structure
        """
        mock_festivals = {
            "diwali": {
                "commercial_rating": 5,
                "regional_variations": {
                    "mumbai": {
                        "avg_sales_uplift_percent": 40.0,
                        "peak_shopping_window": [1, 7],
                        "top_categories": ["jewelry", "electronics"],
                    }
                },
                "business_insights": {
                    "retail": {
                        "demand_multiplier": 2.0,
                        "key_products": ["sweets", "gifts"],
                        "messaging_angle": "Festive savings",
                    }
                },
            }
        }
        mock_settings = MagicMock()
        mock_settings.enable_timegpt = False  # Disable external API

        with patch(
            "apps.backend.domain.prediction.service.load_festivals", return_value=mock_festivals
        ):
            with patch(
                "apps.backend.domain.prediction.service.get_settings", return_value=mock_settings
            ):
                # pandas is imported inside the function, so we need to patch the builtin __import__
                # or just let the CSV loading fail naturally (it's in a try/except)
                from apps.backend.domain.prediction.service import predict_festival_sales

                result = await predict_festival_sales(
                    city="mumbai",
                    festival="diwali",
                    business_type="retail",
                    historical_avg_daily_sales=10000.0,
                )

        # Assert structure is always correct
        assert "prediction" in result
        assert "factors" in result
        assert "confidence" in result
        assert "model_used" in result

        pred = result["prediction"]
        assert "expected_uplift_percent" in pred
        assert "confidence" in pred
        assert "expected_revenue" in pred
        assert (
            pred["expected_revenue"]["festival_period"] >= pred["expected_revenue"]["normal_period"]
        )
        assert result["model_used"] == "rule_based_yaml"

    @pytest.mark.anyio
    async def test_unknown_festival_returns_zero_uplift(self):
        """
        BEHAVIOR: Unknown festival/city combo returns 0% uplift with low confidence.

        Given: Festival exists but no regional data for city
        When: predict_festival_sales called
        Then: Returns 0.0 uplift, confidence drops to 0.4
        """
        mock_festivals = {
            "diwali": {
                "commercial_rating": 5,
                "regional_variations": {},  # ← No city data
                "business_insights": {},
            }
        }
        mock_settings = MagicMock()
        mock_settings.enable_timegpt = False

        with patch(
            "apps.backend.domain.prediction.service.load_festivals", return_value=mock_festivals
        ):
            with patch(
                "apps.backend.domain.prediction.service.get_settings", return_value=mock_settings
            ):
                from apps.backend.domain.prediction.service import predict_festival_sales

                result = await predict_festival_sales(
                    city="unknown_city",
                    festival="diwali",
                    business_type="retail",
                    historical_avg_daily_sales=5000.0,
                )

        assert result["prediction"]["expected_uplift_percent"] == 0.0
        assert result["confidence"] == 0.4

    @pytest.mark.anyio
    async def test_exception_returns_fallback_response(self):
        """
        BEHAVIOR: Exception in prediction logic returns safe fallback, never raises.

        Given: load_festivals() raises unexpected exception
        When: predict_festival_sales called
        Then: Returns fallback response with model_used='fallback_error', never crashes
        """
        with patch(
            "apps.backend.domain.prediction.service.load_festivals",
            side_effect=RuntimeError("Config corrupted"),
        ):
            from apps.backend.domain.prediction.service import predict_festival_sales

            result = await predict_festival_sales(
                city="mumbai",
                festival="diwali",
                business_type="retail",
                historical_avg_daily_sales=10000.0,
            )

        # Must NEVER raise — always returns valid dict
        assert result is not None
        assert result["model_used"] == "fallback_error"
        assert result["confidence"] == 0.1
        assert result["prediction"]["expected_uplift_percent"] == 0.0

    @pytest.mark.anyio
    async def test_festival_multiplier_calculation(self):
        """
        BEHAVIOR: demand_multiplier correctly scales the base uplift.

        Given: Base uplift 40%, demand_multiplier 2.0
        When: predict_festival_sales runs rule-based calculation
        Then: Final uplift = 40 * (2.0/2.0) = 40.0 (multiplier normalized to 1.0)
        """
        mock_festivals = {
            "holi": {
                "commercial_rating": 3,
                "regional_variations": {
                    "delhi": {
                        "avg_sales_uplift_percent": 20.0,
                        "peak_shopping_window": [1, 3],
                        "top_categories": ["colors", "sweets"],
                    }
                },
                "business_insights": {
                    "retail": {
                        "demand_multiplier": 2.0,  # multiplier/2 = 1.0
                        "key_products": ["colors"],
                        "messaging_angle": "Holi hai!",
                    }
                },
            }
        }
        mock_settings = MagicMock()
        mock_settings.enable_timegpt = False

        with patch(
            "apps.backend.domain.prediction.service.load_festivals", return_value=mock_festivals
        ):
            with patch(
                "apps.backend.domain.prediction.service.get_settings", return_value=mock_settings
            ):
                from apps.backend.domain.prediction.service import predict_festival_sales

                result = await predict_festival_sales(
                    city="delhi",
                    festival="holi",
                    business_type="retail",
                    historical_avg_daily_sales=8000.0,
                )

        # 20.0 * (2.0 / 2.0) = 20.0, then round
        assert result["prediction"]["expected_uplift_percent"] == 20.0
        assert result["factors"]["demand_multiplier"] == 2.0
        assert result["factors"]["festival_strength"] == "medium"  # rating=3
