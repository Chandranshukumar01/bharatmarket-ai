"""Elite tests for prediction service - Industrial-grade coverage."""

import pytest


"""Elite tests for Prediction Service - Rule-based logic and TimeGPT integration.

Tests for predict_festival_sales covering:
- Rule-based prediction from YAML config
- TimeGPT integration when enabled
- Confidence calculation
- Revenue projections
- Error handling and graceful degradation
"""

from unittest.mock import MagicMock, AsyncMock, patch


@pytest.mark.unit
@pytest.mark.critical
class TestPredictionServiceRuleBased:
    """Elite tests for rule-based prediction logic."""

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_predict_returns_expected_structure(self):
        """CRITICAL: Prediction result has correct structure.

        Contract: Result must have prediction, factors, comparison, confidence, model_used.
        """
        from backend.domain.prediction.service import predict_festival_sales

        with patch("backend.domain.prediction.service.load_festivals") as mock_load:
            mock_load.return_value = {
                "diwali": {
                    "regional_variations": {
                        "jaipur": {
                            "avg_sales_uplift_percent": 200.0,
                            "peak_shopping_window": [1, 5],
                        }
                    },
                    "business_insights": {
                        "jewelry": {
                            "demand_multiplier": 2.5,
                            "key_products": ["gold", "silver"],
                        }
                    },
                    "commercial_rating": 5,
                }
            }

            result = await predict_festival_sales(
                city="jaipur",
                festival="diwali",
                business_type="jewelry",
                historical_avg_daily_sales=50000.0,
            )

        # Verify structure
        assert "prediction" in result
        assert "factors" in result
        assert "comparison" in result
        assert "confidence" in result
        assert "model_used" in result

        # Verify prediction fields
        pred = result["prediction"]
        assert "expected_uplift_percent" in pred
        assert "confidence" in pred
        assert "peak_days" in pred
        assert "expected_revenue" in pred
        assert "normal_period" in pred["expected_revenue"]
        assert "festival_period" in pred["expected_revenue"]

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_predict_uses_yaml_rules_when_timegpt_disabled(self):
        """CRITICAL: When TimeGPT disabled, uses rule-based YAML config.

        Fallback: Rule-based logic from festivals config.
        """
        from backend.domain.prediction.service import predict_festival_sales
        from backend.core.config.settings import get_settings

        with patch("backend.domain.prediction.service.load_festivals") as mock_load:
            mock_load.return_value = {
                "diwali": {
                    "regional_variations": {
                        "delhi": {"avg_sales_uplift_percent": 180.0}
                    },
                    "business_insights": {"retail": {"demand_multiplier": 2.0}},
                    "commercial_rating": 5,
                }
            }

            with patch.object(get_settings(), "enable_timegpt", False):
                result = await predict_festival_sales(
                    city="delhi",
                    festival="diwali",
                    business_type="retail",
                    historical_avg_daily_sales=40000.0,
                )

        # Should use rule-based model
        assert result["model_used"] == "rule_based_yaml"
        # Should calculate uplift from YAML data
        assert result["prediction"]["expected_uplift_percent"] > 0

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_predict_calculates_confidence_correctly(self):
        """CRITICAL: Confidence score based on data availability.

        Logic: Base 0.6 + bonuses for data presence.
        """
        from backend.domain.prediction.service import predict_festival_sales

        with patch("backend.domain.prediction.service.load_festivals") as mock_load:
            # Full data available
            mock_load.return_value = {
                "holi": {
                    "regional_variations": {
                        "mumbai": {
                            "avg_sales_uplift_percent": 150.0,
                            "peak_shopping_window": [1, 3],
                        }
                    },
                    "business_insights": {
                        "fashion": {
                            "demand_multiplier": 2.0,
                            "key_products": ["colors"],
                        }
                    },
                    "commercial_rating": 4,
                }
            }

            with patch(
                "backend.domain.prediction.service.get_settings"
            ) as mock_settings:
                mock_settings.return_value = MagicMock(enable_timegpt=False)

                result = await predict_festival_sales(
                    city="mumbai",
                    festival="holi",
                    business_type="fashion",
                    historical_avg_daily_sales=30000.0,
                )

        # Confidence should be boosted by data presence
        # Base 0.6 + uplift bonus (0.15) + insights bonus (0.1) + multiplier bonus (0.05) = 0.9
        # But capped at 0.95
        assert result["confidence"] >= 0.6
        assert result["confidence"] <= 0.95

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_predict_returns_graceful_error_response_on_exception(self):
        """CRITICAL: Exception returns graceful error response, not crash.

        Resilience: Fuzzing resilience pattern - return valid structure with error indicators.
        """
        from backend.domain.prediction.service import predict_festival_sales

        with patch("backend.domain.prediction.service.load_festivals") as mock_load:
            mock_load.side_effect = Exception("Database error")

            result = await predict_festival_sales(
                city="jaipur",
                festival="diwali",
                business_type="jewelry",
                historical_avg_daily_sales=50000.0,
            )

        # Should return graceful error response
        assert result["prediction"]["expected_uplift_percent"] == 0.0
        assert result["prediction"]["confidence"] == 0.1
        assert result["model_used"] == "fallback_error"


@pytest.mark.unit
@pytest.mark.high
class TestPredictionServiceTimeGPT:
    """Elite tests for TimeGPT integration."""

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_predict_uses_timegpt_when_enabled(self):
        """HIGH: When TimeGPT enabled and available, use it.

        Integration: TimeGPT result takes precedence over rule-based.
        """
        from backend.domain.prediction.service import predict_festival_sales

        with patch("backend.domain.prediction.service.load_festivals") as mock_load:
            mock_load.return_value = {
                "diwali": {
                    "regional_variations": {
                        "jaipur": {"avg_sales_uplift_percent": 200.0}
                    },
                    "business_insights": {"jewelry": {"demand_multiplier": 2.5}},
                    "commercial_rating": 5,
                }
            }

            with patch(
                "backend.domain.prediction.service.forecast_uplift",
                new_callable=AsyncMock,
            ) as mock_forecast:
                mock_forecast.return_value = {
                    "expected_uplift_percent": 280.0,
                    "forecast_mean": 90000.0,
                    "model_used": "timegpt",
                }

                with patch(
                    "backend.domain.prediction.service.get_settings"
                ) as mock_settings:
                    mock_settings.return_value = MagicMock(enable_timegpt=True)

                    result = await predict_festival_sales(
                        city="jaipur",
                        festival="diwali",
                        business_type="jewelry",
                        historical_avg_daily_sales=50000.0,
                    )

        # Should use TimeGPT result
        assert result["prediction"]["expected_uplift_percent"] == 280.0
        assert result["model_used"] == "timegpt"
        assert result["confidence"] >= 0.7  # TimeGPT boosts confidence

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_predict_falls_back_to_yaml_when_timegpt_returns_none(self):
        """HIGH: TimeGPT failure falls back to rule-based.

        Resilience: Graceful degradation when TimeGPT unavailable.
        """
        from backend.domain.prediction.service import predict_festival_sales

        with patch("backend.domain.prediction.service.load_festivals") as mock_load:
            mock_load.return_value = {
                "diwali": {
                    "regional_variations": {
                        "delhi": {"avg_sales_uplift_percent": 190.0}
                    },
                    "business_insights": {"retail": {"demand_multiplier": 2.0}},
                    "commercial_rating": 5,
                }
            }

            with patch(
                "backend.domain.prediction.service.forecast_uplift",
                new_callable=AsyncMock,
            ) as mock_forecast:
                mock_forecast.return_value = None  # TimeGPT failed

                with patch(
                    "backend.domain.prediction.service.get_settings"
                ) as mock_settings:
                    mock_settings.return_value = MagicMock(enable_timegpt=True)

                    result = await predict_festival_sales(
                        city="delhi",
                        festival="diwali",
                        business_type="retail",
                        historical_avg_daily_sales=40000.0,
                    )

        # Should fall back to rule-based
        assert result["model_used"] == "rule_based_yaml"
        # Should still have calculated uplift from YAML
        assert result["prediction"]["expected_uplift_percent"] > 0


@pytest.mark.unit
@pytest.mark.high
class TestPredictionServiceRevenueCalculation:
    """Elite tests for revenue projections."""

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_predict_calculates_revenue_projection(self):
        """HIGH: Revenue projection based on uplift and window days.

        Math: normal = baseline * days, festival = normal * (1 + uplift/100)
        Note: Actual uplift is adjusted by demand_multiplier/2 (max 2x)
        """
        from backend.domain.prediction.service import predict_festival_sales

        with patch("backend.domain.prediction.service.load_festivals") as mock_load:
            mock_load.return_value = {
                "diwali": {
                    "regional_variations": {
                        "mumbai": {
                            "avg_sales_uplift_percent": 200.0,
                            "peak_shopping_window": [1, 7],
                        }
                    },
                    "business_insights": {"jewelry": {"demand_multiplier": 2.5}},
                    "commercial_rating": 5,
                }
            }

            with patch(
                "backend.domain.prediction.service.get_settings"
            ) as mock_settings:
                mock_settings.return_value = MagicMock(enable_timegpt=False)

                result = await predict_festival_sales(
                    city="mumbai",
                    festival="diwali",
                    business_type="jewelry",
                    historical_avg_daily_sales=10000.0,  # 10K per day
                )

        revenue = result["prediction"]["expected_revenue"]
        # 7 days window, 10K/day = 70K normal
        assert revenue["normal_period"] == 70000.0
        # Actual calculation: 200% * (2.5/2.0) = 250% uplift = 3.5x normal
        # 70K * 3.5 = 245K
        assert revenue["festival_period"] == 245000.0  # 70K * 3.5


@pytest.mark.unit
@pytest.mark.medium
class TestPredictionServiceEdgeCases:
    """Elite tests for edge cases and input handling."""

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_predict_handles_missing_historical_series(self):
        """MEDIUM: Missing historical series handled gracefully.

        Defensive: None input should not crash.
        """
        from backend.domain.prediction.service import predict_festival_sales

        with patch("backend.domain.prediction.service.load_festivals") as mock_load:
            mock_load.return_value = {
                "diwali": {
                    "regional_variations": {
                        "jaipur": {"avg_sales_uplift_percent": 200.0}
                    },
                    "business_insights": {"jewelry": {"demand_multiplier": 2.5}},
                    "commercial_rating": 5,
                }
            }

            with patch(
                "backend.domain.prediction.service.get_settings"
            ) as mock_settings:
                mock_settings.return_value = MagicMock(enable_timegpt=False)

                # historical_series is None by default
                result = await predict_festival_sales(
                    city="jaipur",
                    festival="diwali",
                    business_type="jewelry",
                    historical_avg_daily_sales=50000.0,
                )

        # Should work without historical_series
        assert result["prediction"]["expected_uplift_percent"] > 0

    @pytest.mark.unit
    @pytest.mark.asyncio
    async def test_predict_handles_zero_uplift_gracefully(self):
        """MEDIUM: Zero uplift reduces confidence appropriately.

        Edge case: uplift = 0 should result in low confidence.
        """
        from backend.domain.prediction.service import predict_festival_sales

        with patch("backend.domain.prediction.service.load_festivals") as mock_load:
            mock_load.return_value = {
                "unknown_festival": {
                    "regional_variations": {
                        "jaipur": {"avg_sales_uplift_percent": None}
                    },
                    "business_insights": {},
                }
            }

            with patch(
                "backend.domain.prediction.service.get_settings"
            ) as mock_settings:
                mock_settings.return_value = MagicMock(enable_timegpt=False)

                result = await predict_festival_sales(
                    city="jaipur",
                    festival="unknown_festival",
                    business_type="retail",
                    historical_avg_daily_sales=50000.0,
                )

        # Zero uplift should result in low confidence (0.4 per code logic)
        assert result["confidence"] == 0.4
