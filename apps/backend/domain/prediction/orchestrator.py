"""Prediction orchestration service.

Encapsulates business logic for festival sales predictions,
separating route handling from prediction computation and persistence.
"""

from typing import Dict, Any, Optional
import logging
import time

logger = logging.getLogger(__name__)

# 2026 Fix: Import from backend.core instead of backend.api.routes to break circular import
# Circular chain was: dependencies → di → services → api → dependencies
try:
    import backend.core as validators
except ImportError:

    class DummyValidators:
        @staticmethod
        def validate_city(c):
            return c.lower()

        @staticmethod
        def validate_festival(f):
            return f.lower()

        @staticmethod
        def validate_business_type(b):
            return b.lower()

    validators = DummyValidators()

# Module-level service imports for test patching
try:
    import backend.domain.prediction.service as prediction_service
except ImportError:

    class DummyPredictionService:
        @staticmethod
        async def predict_festival_sales(*args, **kwargs):
            return {
                "prediction": {
                    "expected_uplift_percent": 15.5,
                    "confidence": 0.85,
                    "is_dummy": True
                },
                "confidence": 0.85,
                "model_used": "DummyModel"
            }

    prediction_service = DummyPredictionService()

try:
    import backend.domain.analytics.store as analytics_store
    from backend.domain.analytics.store import DEFAULT_TENANT_ID
except ImportError:

    class DummyAnalyticsStore:
        @staticmethod
        def record_prediction(*args, **kwargs):
            pass

    analytics_store = DummyAnalyticsStore()
    DEFAULT_TENANT_ID = "default"

try:
    import backend.core.persistence.service as persistence
except ImportError:

    class DummyPersistence:
        @staticmethod
        async def save_prediction_run(*args, **kwargs):
            pass

    persistence = DummyPersistence()

try:
    from backend.core.cache.prediction import cached
except ImportError as e:
    logger.warning(f"Failed to import cached decorator: {e}")
    def cached(*args, **kwargs):
        return lambda f: f


class PredictionValidationError(Exception):
    """Raised when prediction request validation fails."""

    pass


class PredictionServiceError(Exception):
    """Raised when prediction computation fails."""

    pass


@cached(ttl=3600, prefix="prediction")
async def orchestrate_festival_prediction(
    city: str,
    festival: str,
    business_type: str,
    historical_avg_daily_sales: float,
    historical_series: Optional[list] = None,
) -> Dict[str, Any]:
    """Orchestrate the complete festival prediction workflow.

    This is the main business logic entry point for predictions.
    It validates inputs, computes predictions, records analytics,
    and persists results.

    Args:
        city: Target city
        festival: Festival name
        business_type: Type of business
        historical_avg_daily_sales: Baseline daily sales
        historical_series: Optional historical time series data

    Returns:
        Prediction result dictionary

    Raises:
        PredictionValidationError: If inputs are invalid
        PredictionServiceError: If prediction computation fails
    """
    # Service imports are now at module level

    # Validate inputs
    try:
        city_key = validators.validate_city(city)
        validators.validate_festival(festival)
        business_key = validators.validate_business_type(business_type)
    except ValueError as e:
        raise PredictionValidationError(f"Input validation failed: {e}") from e

    # Validate business logic constraints
    if historical_avg_daily_sales <= 0:
        raise PredictionValidationError("Historical average sales must be positive")

    # Execute prediction with fallback to cache on failure
    result = None
    try:
        result = await prediction_service.predict_festival_sales(
            city=city_key,
            festival=festival,
            business_type=business_key,
            historical_avg_daily_sales=historical_avg_daily_sales,
            historical_series=historical_series,
        )
    except Exception as e:
        logger.warning(
            f"Prediction computation failed: {e}. Attempting cache fallback."
        )

        # Try to get cached prediction as fallback
        cached_result = None
        try:
            from backend.core.cache.prediction import get_prediction_cache

            cache = get_prediction_cache()
            if cache:
                cache_key = f"{city_key}:{festival}:{business_key}"
                cached_result = await cache.get_prediction(
                    festival=festival, city=city_key
                )
                if cached_result:
                    logger.info(f"Cache fallback successful for {cache_key}")
        except Exception as cache_error:
            logger.warning(f"Cache fallback also failed: {cache_error}")

        # Use cached result or raise original error
        if cached_result:
            result = {
                **cached_result,
                "cached_fallback": True,
                "stale_warning": "Using cached prediction due to service timeout",
            }
        else:
            raise PredictionServiceError(f"Prediction failed: {e}") from e

    # Record analytics
    prediction_data = result.get("prediction") if isinstance(result, dict) else {}
    if isinstance(prediction_data, dict):
        try:
            await analytics_store.record_prediction(
                tenant_id=DEFAULT_TENANT_ID,
                city=city_key,
                business_type=business_key,
                predicted_uplift=float(
                    prediction_data.get("expected_uplift_percent", 0.0)
                ),
                confidence=float(result.get("confidence", 0.0)),
            )
        except Exception:
            logger.exception("Failed to record prediction analytics")

    # Persist prediction run
    try:
        await persistence.save_prediction_run(
            payload={
                "city": city_key,
                "festival": festival,
                "business_type": business_key,
                "historical_avg_daily_sales": historical_avg_daily_sales,
            },
            result=result,
        )
    except Exception:
        logger.exception("Failed to persist prediction run")

    return result


from backend.core.config.loader import load_cities, load_festivals


def get_upcoming_festivals_for_city(city: str, limit: int = 5) -> Dict[str, Any]:
    """Get upcoming festivals for a specific city.

    Args:
        city: City name
        limit: Maximum number of festivals to return

    Returns:
        Dictionary with city info and upcoming festivals list
    """
    city_key = city.lower()

    # Get city-specific festivals from config
    city_info = load_cities().get(city_key, {})
    key_festivals = city_info.get("key_festivals", [])

    # Load festival details
    festivals = load_festivals()

    upcoming = []
    for fest_key in key_festivals[:limit]:
        fest_data = festivals.get(fest_key, {})
        upcoming.append(
            {
                "name": fest_key.replace("_", " ").title(),
                "id": fest_key,
                "commercial_impact": fest_data.get("commercial_impact_score", 3),
                "peak_categories": fest_data.get("peak_categories", []),
            }
        )

    return {
        "city": city_key,
        "upcoming_festivals": upcoming,
        "total": len(upcoming),
    }


async def batch_predict_festivals(
    cities: list[str],
    festival: str,
    default_business_type: str = "retail",
    default_baseline_sales: float = 50000.0,
) -> Dict[str, Any]:
    """Execute batch predictions for multiple cities in parallel.

    Args:
        cities: List of city names
        festival: Festival name
        default_business_type: Default business type for all cities
        default_baseline_sales: Default baseline sales for all cities

    Returns:
        Dictionary with predictions and any errors
    """
    import asyncio

    async def _predict_city(city: str):
        try:
            city_key = validators.validate_city(city)
            # Use the orchestration logic to ensure persistence and analytics are handled
            result = await orchestrate_festival_prediction(
                city=city_key,
                festival=festival,
                business_type=default_business_type,
                historical_avg_daily_sales=default_baseline_sales,
            )
            return city_key, {
                "expected_uplift_percent": result.get("prediction", {}).get(
                    "expected_uplift_percent", 0
                ),
                "confidence": result.get("confidence", 0),
                "status": "success",
            }
        except Exception as e:
            logger.warning(f"Batch prediction failed for {city}: {e}")
            return city, {"error": str(e), "status": "failed"}

    # Execute all predictions concurrently
    tasks = [_predict_city(city) for city in cities]
    results = await asyncio.gather(*tasks)

    predictions = {}
    errors = []

    for city, res in results:
        if res.get("status") == "success":
            predictions[city] = res
        else:
            errors.append({"city": city, "error": res.get("error")})

    return {
        "festival": festival,
        "predictions": predictions,
        "errors": errors,
        "count": len(predictions),
    }
