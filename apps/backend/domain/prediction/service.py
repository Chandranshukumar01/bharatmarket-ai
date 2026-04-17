from __future__ import annotations

import math
from typing import Any, Dict

from backend.core.config.loader import load_cities, load_festivals
from backend.domain.prediction.timegpt import forecast_uplift
from backend.core.config.settings import get_settings


def _strength_from_rating(rating: int | float | None) -> str:
    if rating is None:
        return "unknown"
    if rating >= 5:
        return "very_high"
    if rating >= 4:
        return "high"
    if rating >= 3:
        return "medium"
    return "low"


def _coerce_peak_window(value) -> list:
    if isinstance(value, list):
        return value
    return []


def _estimated_window_days(peak_window: list) -> int:
    if len(peak_window) >= 2 and all(
        isinstance(v, (int, float)) and not (isinstance(v, float) and (math.isnan(v) or math.isinf(v)))
        for v in peak_window[:2]
    ):
        return max(1, int(abs(peak_window[1] - peak_window[0]) + 1))
    return 7


async def predict_festival_sales(
    *,
    city: str,
    festival: str,
    business_type: str,
    historical_avg_daily_sales: float,
    historical_series: list | None = None,
) -> Dict[str, Any]:
    """Predict festival sales uplift with TimeGPT integration.

    This function is now async to support TimeGPT's async API with caching
    and fallback mechanisms.
    """
    try:
        festivals = load_festivals()
        if not isinstance(city, str):
            city = str(city) if city is not None else ""
        if not isinstance(festival, str):
            festival = str(festival) if festival is not None else ""
        if not isinstance(business_type, str):
            business_type = str(business_type) if business_type is not None else ""

        try:
            historical_avg_daily_sales = float(historical_avg_daily_sales)
        except (ValueError, TypeError):
            historical_avg_daily_sales = 0.0

        festival_key = festival.lower()
        festival_key = festival_key.split("_")[0] if festival_key else festival_key
        city_key = city.lower()
        business_key = business_type.lower()

        festival_obj = (
            festivals.get(festival_key, {}) if isinstance(festivals, dict) else {}
        )
        regional = (
            (festival_obj.get("regional_variations") or {}).get(city_key, {})
            if isinstance(festival_obj, dict)
            else {}
        )
        business_insights = (
            (festival_obj.get("business_insights") or {}).get(business_key, {})
            if isinstance(festival_obj, dict)
            else {}
        )

        # Load historical sales from CSV if available and not provided
        if historical_series is None:
            try:
                import os

                import pandas as pd

                csv_path = "data/processed/historical_sales.csv"
                if os.path.exists(csv_path):
                    df = pd.read_csv(csv_path)
                    historical_series = df["sales"].tolist()
            except Exception as e:
                import logging

                logging.getLogger(__name__).debug(f"Failed to load historical CSV: {e}")

        base_uplift = regional.get("avg_sales_uplift_percent")
        if base_uplift is None:
            base_uplift = 0.0

        demand_multiplier = business_insights.get("demand_multiplier")
        if demand_multiplier is None:
            demand_multiplier = 1.0

        multiplier = max(0.5, min(2.0, float(demand_multiplier) / 2.0))
        predicted_uplift = round(float(base_uplift) * multiplier, 2)

        confidence = 0.6
        if base_uplift:
            confidence += 0.15
        if business_insights:
            confidence += 0.1
        if demand_multiplier and demand_multiplier > 1:
            confidence += 0.05
        if predicted_uplift == 0:
            confidence = 0.4

        model_used = "rule_based_yaml"

        # Check TimeGPT feature flag before calling
        settings = get_settings()
        timegpt_result = None

        if settings.enable_timegpt:
            timegpt_result = await forecast_uplift(
                historical_avg_daily_sales=historical_avg_daily_sales,
                horizon_days=_estimated_window_days(
                    _coerce_peak_window(regional.get("peak_shopping_window"))
                ),
                historical_series=historical_series,
            )
            if timegpt_result:
                predicted_uplift = float(
                    timegpt_result.get("expected_uplift_percent", predicted_uplift)
                )
                confidence = max(confidence, 0.7)
                # Use the model_used from timegpt_result if available (indicates fallback)
                timegpt_model = timegpt_result.get("model_used", "timegpt")
                model_used = timegpt_model

        confidence = round(min(confidence, 0.95), 2)

        peak_window = _coerce_peak_window(regional.get("peak_shopping_window"))
        window_days = _estimated_window_days(peak_window)
        normal_period = float(historical_avg_daily_sales) * window_days
        festival_period = normal_period * (1 + predicted_uplift / 100.0)

        factors = {
            "festival_strength": _strength_from_rating(
                festival_obj.get("commercial_rating")
            ),
            "demand_multiplier": demand_multiplier,
            "top_categories": regional.get("top_categories", []),
            "key_products": business_insights.get("key_products", []),
            "peak_window": peak_window,
            "messaging_angle": business_insights.get("messaging_angle", ""),
        }
        if timegpt_result:
            factors["timegpt_forecast_mean"] = timegpt_result.get("forecast_mean")

        return {
            "prediction": {
                "expected_uplift_percent": predicted_uplift,
                "confidence": confidence,
                "peak_days": peak_window,
                "expected_revenue": {
                    "normal_period": max(0.0, round(normal_period, 2)),
                    "festival_period": max(0.0, round(festival_period, 2)),
                },
            },
            "factors": factors,
            "comparison": {},
            "confidence": confidence,
            "model_used": model_used,
        }
    except Exception as e:
        # Fuzzing Resilience: Fallback for calculation errors
        import logging

        logging.getLogger(__name__).warning(f"Prediction logic error: {e}")
        return {
            "prediction": {
                "expected_uplift_percent": 0.0,
                "confidence": 0.1,
                "peak_days": [],
                "expected_revenue": {"normal_period": 0, "festival_period": 0},
            },
            "factors": {},
            "comparison": {},
            "confidence": 0.1,
            "model_used": "fallback_error",
        }


class PredictionService:
    """Service wrapper for prediction functionality."""

    async def predict(
        self,
        *,
        city: str,
        festival: str,
        business_type: str,
        historical_avg_daily_sales: float,
        historical_series: list | None = None,
    ) -> dict:
        """Predict festival sales uplift."""
        return await predict_festival_sales(
            city=city,
            festival=festival,
            business_type=business_type,
            historical_avg_daily_sales=historical_avg_daily_sales,
            historical_series=historical_series,
        )
