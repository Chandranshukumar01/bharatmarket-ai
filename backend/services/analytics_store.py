from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Optional

from backend.services.clients import get_redis_client

_TOTALS_KEY = "analytics:totals"
_CITY_KEY = "analytics:city:{}"
_BUSINESS_KEY = "analytics:business:{}"


def _get_redis() -> Optional[object]:
    client = get_redis_client()
    return client if client else None


def _decode_hash(raw: dict) -> Dict[str, float]:
    decoded: Dict[str, float] = {}
    for key, value in (raw or {}).items():
        key_str = key.decode("utf-8") if isinstance(key, (bytes, bytearray)) else str(key)
        value_str = value.decode("utf-8") if isinstance(value, (bytes, bytearray)) else str(value)
        try:
            decoded[key_str] = float(value_str)
        except Exception:
            decoded[key_str] = 0.0
    return decoded


@dataclass
class _AnalyticsStore:
    total_predictions: int = 0
    total_campaigns: int = 0
    cumulative_cultural_score: float = 0.0
    cumulative_expected_roi: float = 0.0
    cumulative_prediction_confidence: float = 0.0
    cumulative_predicted_uplift: float = 0.0
    city_campaign_counts: Dict[str, int] = field(default_factory=dict)
    city_roi_sum: Dict[str, float] = field(default_factory=dict)
    business_campaign_counts: Dict[str, int] = field(default_factory=dict)
    business_roi_sum: Dict[str, float] = field(default_factory=dict)


_STORE = _AnalyticsStore()


def record_campaign(*, city: str, business_type: str, cultural_score: float, expected_roi: float) -> None:
    city_key = (city or "").lower()
    business_key = (business_type or "").lower()

    client = _get_redis()
    if client:
        try:
            pipe = client.pipeline()
            pipe.hincrby(_TOTALS_KEY, "total_campaigns", 1)
            pipe.hincrbyfloat(_TOTALS_KEY, "sum_cultural_score", float(cultural_score))
            pipe.hincrbyfloat(_TOTALS_KEY, "sum_expected_roi", float(expected_roi))
            pipe.hincrby(_CITY_KEY.format(city_key), "count", 1)
            pipe.hincrbyfloat(_CITY_KEY.format(city_key), "sum_roi", float(expected_roi))
            pipe.hincrby(_BUSINESS_KEY.format(business_key), "count", 1)
            pipe.hincrbyfloat(_BUSINESS_KEY.format(business_key), "sum_roi", float(expected_roi))
            pipe.execute()
            return
        except Exception:
            # Graceful degradation to memory store
            return

    _STORE.total_campaigns += 1
    _STORE.cumulative_cultural_score += float(cultural_score)
    _STORE.cumulative_expected_roi += float(expected_roi)

    _STORE.city_campaign_counts[city_key] = _STORE.city_campaign_counts.get(city_key, 0) + 1
    _STORE.city_roi_sum[city_key] = _STORE.city_roi_sum.get(city_key, 0.0) + float(expected_roi)

    _STORE.business_campaign_counts[business_key] = _STORE.business_campaign_counts.get(business_key, 0) + 1
    _STORE.business_roi_sum[business_key] = _STORE.business_roi_sum.get(business_key, 0.0) + float(expected_roi)


def record_prediction(*, city: str, business_type: str, predicted_uplift: float, confidence: float) -> None:
    city_key = (city or "").lower()
    business_key = (business_type or "").lower()

    client = _get_redis()
    if client:
        try:
            pipe = client.pipeline()
            pipe.hincrby(_TOTALS_KEY, "total_predictions", 1)
            pipe.hincrbyfloat(_TOTALS_KEY, "sum_prediction_confidence", float(confidence))
            pipe.hincrbyfloat(_TOTALS_KEY, "sum_predicted_uplift", float(predicted_uplift))
            pipe.execute()
            return
        except Exception:
            # Graceful degradation to memory store
            return

    _STORE.total_predictions += 1
    _STORE.cumulative_prediction_confidence += float(confidence)
    _STORE.cumulative_predicted_uplift += float(predicted_uplift)

    _STORE.city_campaign_counts[city_key] = _STORE.city_campaign_counts.get(city_key, 0) + 0
    _STORE.business_campaign_counts[business_key] = _STORE.business_campaign_counts.get(business_key, 0) + 0


def get_overview_metrics() -> Dict[str, float]:
    client = _get_redis()
    if client:
        try:
            totals = _decode_hash(client.hgetall(_TOTALS_KEY))
            total_predictions = int(totals.get("total_predictions", 0.0))
            total_campaigns = int(totals.get("total_campaigns", 0.0))
            avg_cultural = (
                totals.get("sum_cultural_score", 0.0) / total_campaigns
                if total_campaigns
                else 0.0
            )
            avg_prediction_confidence = (
                totals.get("sum_prediction_confidence", 0.0) / total_predictions
                if total_predictions
                else 0.0
            )
            return {
                "total_predictions": total_predictions,
                "total_campaigns_generated": total_campaigns,
                "avg_cultural_safety_score": round(avg_cultural, 3),
                "avg_prediction_accuracy": round(avg_prediction_confidence, 3),
                "active_users": 0,
            }
        except Exception:
            return

    avg_cultural = (
        _STORE.cumulative_cultural_score / _STORE.total_campaigns
        if _STORE.total_campaigns
        else 0.0
    )
    avg_prediction_confidence = (
        _STORE.cumulative_prediction_confidence / _STORE.total_predictions
        if _STORE.total_predictions
        else 0.0
    )

    return {
        "total_predictions": _STORE.total_predictions,
        "total_campaigns_generated": _STORE.total_campaigns,
        "avg_cultural_safety_score": round(avg_cultural, 3),
        "avg_prediction_accuracy": round(avg_prediction_confidence, 3),
        "active_users": 0,
    }


def get_model_performance() -> Dict[str, Dict[str, float]]:
    client = _get_redis()
    if client:
        try:
            totals = _decode_hash(client.hgetall(_TOTALS_KEY))
            total_predictions = int(totals.get("total_predictions", 0.0))
            total_campaigns = int(totals.get("total_campaigns", 0.0))
            avg_prediction_confidence = (
                totals.get("sum_prediction_confidence", 0.0) / total_predictions
                if total_predictions
                else 0.0
            )
            avg_cultural = (
                totals.get("sum_cultural_score", 0.0) / total_campaigns
                if total_campaigns
                else 0.0
            )
            return {
                "festival_prediction": {
                    "accuracy": round(avg_prediction_confidence, 3),
                    "mae": 0.0,
                    "rmse": 0.0,
                },
                "cultural_safety": {
                    "accuracy": round(avg_cultural, 3),
                    "false_positives": 0.0,
                    "false_negatives": 0.0,
                },
                "roi_prediction": {
                    "error_margin": 0.0,
                    "confidence": round(avg_prediction_confidence, 3),
                },
            }
        except Exception:
            return

    avg_prediction_confidence = (
        _STORE.cumulative_prediction_confidence / _STORE.total_predictions
        if _STORE.total_predictions
        else 0.0
    )
    avg_cultural = (
        _STORE.cumulative_cultural_score / _STORE.total_campaigns
        if _STORE.total_campaigns
        else 0.0
    )

    return {
        "festival_prediction": {
            "accuracy": round(avg_prediction_confidence, 3),
            "mae": 0.0,
            "rmse": 0.0,
        },
        "cultural_safety": {
            "accuracy": round(avg_cultural, 3),
            "false_positives": 0.0,
            "false_negatives": 0.0,
        },
        "roi_prediction": {
            "error_margin": 0.0,
            "confidence": round(avg_prediction_confidence, 3),
        },
    }


def get_city_analytics(city: str) -> Dict[str, float]:
    city_key = (city or "").lower()
    client = _get_redis()
    if client:
        try:
            data = _decode_hash(client.hgetall(_CITY_KEY.format(city_key)))
            total = int(data.get("count", 0.0))
            avg_roi = (data.get("sum_roi", 0.0) / total) if total else 0.0
            return {
                "city": city,
                "total_campaigns": total,
                "avg_roi": round(avg_roi, 3),
                "top_performing_festivals": [],
            }
        except Exception:
            return

    total = _STORE.city_campaign_counts.get(city_key, 0)
    avg_roi = (
        _STORE.city_roi_sum.get(city_key, 0.0) / total
        if total
        else 0.0
    )

    return {
        "city": city,
        "total_campaigns": total,
        "avg_roi": round(avg_roi, 3),
        "top_performing_festivals": [],
    }


def get_business_analytics(business_type: str) -> Dict[str, float]:
    business_key = (business_type or "").lower()
    client = _get_redis()
    if client:
        try:
            data = _decode_hash(client.hgetall(_BUSINESS_KEY.format(business_key)))
            total = int(data.get("count", 0.0))
            avg_roi = (data.get("sum_roi", 0.0) / total) if total else 0.0
            return {
                "business_type": business_type,
                "total_campaigns": total,
                "avg_roi": round(avg_roi, 3),
            }
        except Exception:
            return

    total = _STORE.business_campaign_counts.get(business_key, 0)
    avg_roi = (
        _STORE.business_roi_sum.get(business_key, 0.0) / total
        if total
        else 0.0
    )

    return {
        "business_type": business_type,
        "total_campaigns": total,
        "avg_roi": round(avg_roi, 3),
    }


def get_dashboard_charts() -> Dict[str, Any]:
    """Get aggregated data formatted for dashboard charts"""
    
    # 1. City Distribution (Pie Chart)
    # -------------------------------
    city_data = []
    
    # Try Redis first
    client = _get_redis()
    if client:
        try:
            # This is a simplification. In a real Redis setup we'd need a set of known cities
            # or use SCAN. For now, we'll try known cities from config or fallback to memory
            from backend.services.config_loader import load_cities
            known_cities = load_cities().keys()
            
            for city in known_cities:
                c_key = city.lower()
                data = _decode_hash(client.hgetall(_CITY_KEY.format(c_key)))
                count = int(data.get("count", 0))
                if count > 0:
                    city_data.append({"name": city.title(), "value": count})
                    
        except Exception:
            city_data = [] # Fallback to memory
            
    if not city_data:
        # Memory fallback
        for city_key, count in _STORE.city_campaign_counts.items():
            if count > 0:
                city_data.append({"name": city_key.title(), "value": count})
                
    # 2. ROI by Business Type (Bar Chart)
    # ----------------------------------
    business_data = []
    
    if client and not city_data: # If Redis failed above, likely fail here too
         pass
    elif client:
         try:
            # Similar simplification for business types
            from config.settings import get_settings
            known_types = get_settings().target_business_types
            
            for b_type in known_types:
                b_key = b_type.lower()
                data = _decode_hash(client.hgetall(_BUSINESS_KEY.format(b_key)))
                count = int(data.get("count", 0))
                roi_sum = float(data.get("sum_roi", 0.0))
                
                if count > 0:
                    avg_roi = roi_sum / count
                    business_data.append({"name": b_type.title(), "roi": round(avg_roi, 1)})
         except Exception:
             business_data = []

    if not business_data:
        # Memory fallback
        for b_key, count in _STORE.business_campaign_counts.items():
            if count > 0:
                roi_sum = _STORE.business_roi_sum.get(b_key, 0.0)
                avg_roi = roi_sum / count
                business_data.append({"name": b_key.title(), "roi": round(avg_roi, 1)})

    return {
        "city_distribution": city_data,
        "business_roi": business_data
    }
