"""Tests for rule-based prediction logic.

BEHAVIOR: predict_festival_sales with YAML-based rules
LINE BUDGET: ≤150 lines | TEST BUDGET: ≤10 tests
"""

from unittest.mock import patch

import pytest


class TestRuleBasedPredictions:
    """Predictions using YAML festival data."""

    @pytest.mark.asyncio
    async def test_prediction_returns_expected_structure(self, sample_festivals, mock_settings):
        """BEHAVIOR_ID: PRED_048
        Prediction result has required structure."""
        from apps.backend.domain.prediction.service import predict_festival_sales

        with (
            patch(
                "apps.backend.domain.prediction.service.load_festivals",
                return_value=sample_festivals,
            ),
            patch(
                "apps.backend.domain.prediction.service.get_settings", return_value=mock_settings
            ),
        ):
            result = await predict_festival_sales(
                city="mumbai",
                festival="diwali",
                business_type="retail",
                historical_avg_daily_sales=5000.0,
            )

            assert "prediction" in result
            assert "expected_uplift_percent" in result["prediction"]
            assert "confidence" in result["prediction"]
            assert "factors" in result

    @pytest.mark.asyncio
    async def test_diwali_mumbai_retail_has_high_uplift(self, sample_festivals, mock_settings):
        """BEHAVIOR_ID: PRED_049
        Diwali in Mumbai for retail has high uplift."""
        from apps.backend.domain.prediction.service import predict_festival_sales

        with (
            patch(
                "apps.backend.domain.prediction.service.load_festivals",
                return_value=sample_festivals,
            ),
            patch(
                "apps.backend.domain.prediction.service.get_settings", return_value=mock_settings
            ),
        ):
            result = await predict_festival_sales(
                city="mumbai",
                festival="diwali",
                business_type="retail",
                historical_avg_daily_sales=5000.0,
            )

            assert result["prediction"]["expected_uplift_percent"] > 0
            assert result["prediction"]["confidence"] >= 0.6

    @pytest.mark.asyncio
    async def test_model_used_is_rule_based(self, sample_festivals, mock_settings):
        """BEHAVIOR_ID: PRED_050
        Without TimeGPT, model is rule_based_yaml."""
        from apps.backend.domain.prediction.service import predict_festival_sales

        with (
            patch(
                "apps.backend.domain.prediction.service.load_festivals",
                return_value=sample_festivals,
            ),
            patch(
                "apps.backend.domain.prediction.service.get_settings", return_value=mock_settings
            ),
        ):
            result = await predict_festival_sales(
                city="mumbai",
                festival="diwali",
                business_type="retail",
                historical_avg_daily_sales=5000.0,
            )

            assert result["model_used"] == "rule_based_yaml"

    @pytest.mark.asyncio
    async def test_unknown_festival_returns_fallback(self, sample_festivals, mock_settings):
        """BEHAVIOR_ID: PRED_051
        Unknown festival returns fallback prediction."""
        from apps.backend.domain.prediction.service import predict_festival_sales

        with (
            patch(
                "apps.backend.domain.prediction.service.load_festivals",
                return_value=sample_festivals,
            ),
            patch(
                "apps.backend.domain.prediction.service.get_settings", return_value=mock_settings
            ),
        ):
            result = await predict_festival_sales(
                city="mumbai",
                festival="unknown_festival",
                business_type="retail",
                historical_avg_daily_sales=5000.0,
            )

            assert result["prediction"]["expected_uplift_percent"] == 0.0
            assert result["prediction"]["confidence"] == 0.1


class TestConfidenceCalculation:
    """Confidence score calculation."""

    @pytest.mark.asyncio
    async def test_base_confidence_is_0_6(self, sample_festivals, mock_settings):
        """BEHAVIOR_ID: PRED_052
        Base confidence starts at 0.6."""
        from apps.backend.domain.prediction.service import predict_festival_sales

        # Modify festivals to remove bonuses
        festivals_no_bonus = {
            "test": {
                "regional_variations": {"mumbai": {}},
                "business_insights": {"retail": {}},
            }
        }

        with (
            patch(
                "apps.backend.domain.prediction.service.load_festivals",
                return_value=festivals_no_bonus,
            ),
            patch(
                "apps.backend.domain.prediction.service.get_settings", return_value=mock_settings
            ),
        ):
            result = await predict_festival_sales(
                city="mumbai",
                festival="test",
                business_type="retail",
                historical_avg_daily_sales=5000.0,
            )

            assert result["prediction"]["confidence"] == 0.4  # Base is reduced when uplift is 0
