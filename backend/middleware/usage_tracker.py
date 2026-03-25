"""Usage tracking middleware for API cost control and performance monitoring.

Tracks API usage by endpoint, estimates costs, prevents quota overruns,
and provides real-time visibility into API spend.
"""

from __future__ import annotations

import logging
import time
from collections import defaultdict
from datetime import date, datetime
from typing import Any, Optional

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger(__name__)


class UsageTracker(BaseHTTPMiddleware):
    """
    Tracks API usage by endpoint, cost, and performance.
    Prevents quota overruns and optimizes spend.
    """

    def __init__(self, app):
        super().__init__(app)
        self.daily_stats: dict[str, dict] = defaultdict(
            lambda: {
                "calls": 0,
                "cost_usd": 0.0,
                "latency_ms": [],
                "errors": 0,
                "last_reset": datetime.now().isoformat(),
            }
        )
        self.quota_limits = {
            "gemini": 1000,  # Daily limit
            "timegpt": 100,
            "openai": 500,
        }
        self.costs = {
            "gemini_pro": 0.0005,  # $0.0005 per 1K tokens
            "timegpt": 0.01,       # $0.01 per prediction
            "openai_gpt4": 0.03,
        }
        # BUG-084 FIX: store the date stats were last reset so per-request
        # comparisons are meaningful.  The old code compared now.date() with
        # midnight.date() — both derived from the same datetime.now() call —
        # which was always equal, so the reset branch never executed.
        self._last_reset_date: date = datetime.now().date()

    def _reset_daily_stats(self):
        """Reset stats when the calendar date has advanced past the last reset."""
        today = datetime.now().date()
        if today != self._last_reset_date:
            self.daily_stats.clear()
            self._last_reset_date = today
            logger.info("Daily usage stats reset for %s", today.isoformat())

    async def dispatch(self, request: Request, call_next):
        # BUG-084 FIX: check for day rollover on every request, not just at
        # __init__ time (a long-lived process would otherwise never reset).
        self._reset_daily_stats()

        path = request.url.path
        start_time = time.time()

        # Pre-request quota check
        service = self._detect_service(path)
        if service and not self._check_quota(service):
            return JSONResponse(
                status_code=429,
                content={
                    "detail": f"Daily quota exceeded for {service}",
                    "quota_reset": "00:00 UTC",
                    "current_usage": self.daily_stats[service]["calls"],
                },
            )

        # Process request
        try:
            response = await call_next(request)
            status_code = response.status_code

            # Calculate cost
            cost = self._calculate_cost(path, request, response)

            # Record stats
            latency = (time.time() - start_time) * 1000
            self._record(path, latency, cost, status_code >= 400)

            # Add usage headers
            response.headers["X-API-Cost-USD"] = str(cost)
            response.headers["X-Request-Latency-MS"] = str(int(latency))

            return response

        except Exception:
            self._record(path, 0, 0, True)
            raise

    def _detect_service(self, path: str) -> Optional[str]:
        """Detect which external service this endpoint uses."""
        if "generate" in path or "predict" in path:
            return "gemini"
        if "forecast" in path or "timegpt" in path:
            return "timegpt"
        return None

    def _check_quota(self, service: str) -> bool:
        """Check if we're within daily quota."""
        return self.daily_stats[service]["calls"] < self.quota_limits.get(service, 1000)

    def _calculate_cost(self, path: str, request: Request, response: Any) -> float:
        """Estimate API call cost."""
        if "generate" in path:
            return 0.005  # Conservative estimate: $0.005 per generation
        if "forecast" in path:
            return self.costs["timegpt"]
        return 0.0

    def _record(self, path: str, latency: float, cost: float, error: bool):
        """Record usage statistics."""
        self.daily_stats[path]["calls"] += 1
        self.daily_stats[path]["cost_usd"] += cost
        self.daily_stats[path]["latency_ms"].append(latency)
        if error:
            self.daily_stats[path]["errors"] += 1

        if cost > 0.01:
            logger.info(f"High-cost call: {path} = ${cost:.4f}")

    def get_report(self) -> dict:
        """Generate daily usage report."""
        # Clean old latency data (keep last 100 entries per endpoint)
        for path in self.daily_stats:
            latencies = self.daily_stats[path]["latency_ms"]
            if len(latencies) > 100:
                self.daily_stats[path]["latency_ms"] = latencies[-100:]

        recommendations = []
        for path, stats in self.daily_stats.items():
            if path in ["gemini", "timegpt", "openai"]:
                continue

            latencies = stats["latency_ms"]
            if latencies:
                avg_latency = sum(latencies) / len(latencies)
                if avg_latency > 1000:
                    recommendations.append(
                        f"{path}: Slow ({avg_latency:.0f}ms) - consider caching"
                    )

            if stats["calls"] > 0 and stats["errors"] / stats["calls"] > 0.01:
                recommendations.append(
                    f"{path}: High error rate ({stats['errors']}/{stats['calls']})"
                )

        total_cost = sum(s["cost_usd"] for s in self.daily_stats.values())
        total_calls = sum(s["calls"] for s in self.daily_stats.values())

        return {
            "date": datetime.now().isoformat(),
            "endpoints": dict(self.daily_stats),
            "total_cost_usd": round(total_cost, 4),
            "total_calls": total_calls,
            "recommendations": recommendations,
            "quota_status": {
                "gemini": f"{self.daily_stats['gemini']['calls']}/{self.quota_limits['gemini']}",
                "timegpt": f"{self.daily_stats['timegpt']['calls']}/{self.quota_limits['timegpt']}",
            },
        }


# Global instance
usage_tracker = UsageTracker(None)
