"""DEPRECATED: Forwarding module for prediction service.

This module is maintained for backward compatibility.
All functionality has been migrated to backend.domain.prediction.service

Migration Path:
    OLD: from backend.services.prediction_service import predict_festival_sales
    NEW: from backend.domain.prediction.service import predict_festival_sales
"""

# Forward all exports from the new domain location
from backend.domain.prediction.service import (
    PredictionService,
    predict_festival_sales,
    _strength_from_rating,
    _coerce_peak_window,
    _estimated_window_days,
)

__all__ = [
    "PredictionService",
    "predict_festival_sales",
    "_strength_from_rating",
    "_coerce_peak_window",
    "_estimated_window_days",
]
