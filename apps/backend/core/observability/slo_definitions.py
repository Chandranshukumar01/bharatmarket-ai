"""Service Level Objective (SLO) framework implementation."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum
from typing import Dict, List


class RiskLevel(Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass
class SLI:
    """Service Level Indicator definition."""
    name: str
    description: str
    target_value: float
    measurement_window: str


@dataclass
class SLO:
    """Service Level Objective definition."""
    name: str
    slis: List[SLI]
    error_budget: float


# BharatMarket AI SLOs
CAMPAIGN_GENERATION_SLO = SLO(
    name="Campaign Generation Service",
    slis=[
        SLI("availability", "Campaign generation API availability", 0.995, "30d"),
        SLI("latency_p99", "99th percentile response time", 5.0, "30d"),
        SLI("success_rate", "Successful campaign generations", 0.99, "7d"),
    ],
    error_budget=0.005
)

API_GATEWAY_SLO = SLO(
    name="API Gateway",
    slis=[
        SLI("availability", "API Gateway availability", 0.999, "30d"),
        SLI("latency_p95", "95th percentile response time", 0.5, "30d"),
        SLI("error_rate", "HTTP 5xx error rate", 0.001, "30d"),
    ],
    error_budget=0.001
)

LLM_SERVICE_SLO = SLO(
    name="LLM Service (Gemini)",
    slis=[
        SLI("availability", "LLM API availability", 0.99, "30d"),
        SLI("latency_p99", "LLM response time", 30.0, "30d"),
    ],
    error_budget=0.01
)
