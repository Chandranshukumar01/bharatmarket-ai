"""DEPRECATED: Forwarding module for TimeGPT service.

This module is maintained for backward compatibility.
All functionality has been migrated to backend.domain.prediction.timegpt

Migration Path:
    OLD: from backend.services.timegpt_service import TimeGPTService, forecast_uplift
    NEW: from backend.domain.prediction.timegpt import TimeGPTService, forecast_uplift
"""

# Forward all exports from the new domain location
from backend.domain.prediction.timegpt import (
    ForecastCacheEntry,
    TimeGPTService,
    TimeGPTClient,  # backward compat alias
    get_timegpt_service,
    get_timegpt_client,  # backward compat alias
    forecast_uplift,
)

# Re-export all public names from domain module
__all__ = [
    "ForecastCacheEntry",
    "TimeGPTService",
    "TimeGPTClient",
    "get_timegpt_service",
    "get_timegpt_client",
    "forecast_uplift",
]
