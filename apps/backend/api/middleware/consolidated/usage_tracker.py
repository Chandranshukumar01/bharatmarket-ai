"""Usage tracking middleware for API cost control and performance monitoring.

Tracks API usage by endpoint, estimates costs, prevents quota overruns,
and provides real-time visibility into API spend.
"""

from __future__ import annotations

import logging
import time
from collections import defaultdict, deque
from datetime import date, datetime
from typing import Any, Optional

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger(__name__)

# 2026 FIX: Max latency samples to prevent unbounded memory growth
# At 500 RPS, an unbounded list would accumulate 43.2M entries/day
_MAX_LATENCY_SAMPLES = 100


from starlette.datastructures import MutableHeaders

class UsageTracker:
    """
    Tracks API usage by endpoint, cost, and performance.
    Prevents quota overruns and optimizes spend.
    
    2026 ASGI Rewrite: Bypasses BaseHTTPMiddleware for maximum throughput.
    Uses pure ASGI to avoid object allocations in event loop.
    """

    def __init__(self, app):
        self.app = app
        self.daily_stats: dict[str, dict] = defaultdict(
            lambda: {
                "calls": 0,
                "cost_usd": 0.0,
                "latency_ms": deque(maxlen=_MAX_LATENCY_SAMPLES),  # 2026 FIX: bounded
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
        # BUG-084 FIX: store the date stats were last reset
        self._last_reset_date: date = datetime.now().date()

    def _reset_daily_stats(self):
        """Reset stats when the calendar date has advanced past the last reset."""
        today = datetime.now().date()
        if today != self._last_reset_date:
            self.daily_stats.clear()
            self._last_reset_date = today
            logger.info("Daily usage stats reset for %s", today.isoformat())

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            if self.app is not None:
                return await self.app(scope, receive, send)
            return
            
        self._reset_daily_stats()

        path = scope.get("path", "")
        start_time = time.time()

        # Pre-request quota check
        service = self._detect_service(path)
        if service and not self._check_quota(service):
            # Pure ASGI 429 response
            body = (f'{{"detail": "Daily quota exceeded for {service}", '
                    f'"quota_reset": "00:00 UTC", '
                    f'"current_usage": {self.daily_stats[service]["calls"]}}}').encode("utf-8")
            
            await send({
                "type": "http.response.start",
                "status": 429,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(body)).encode("utf-8"))
                ]
            })
            await send({
                "type": "http.response.body",
                "body": body,
            })
            return

        status_code = [500]
        cost = self._calculate_cost(path)
        
        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                status_code[0] = message.get("status", 500)
                
                # Inject usage headers dynamically
                latency = (time.time() - start_time) * 1000
                headers = MutableHeaders(scope=message)
                headers.append("x-api-cost-usd", str(cost))
                headers.append("x-request-latency-ms", str(int(latency)))
            
            await send(message)

        # Process request
        try:
            if self.app is not None:
                await self.app(scope, receive, send_wrapper)
            else:
                status_code[0] = 500
        except Exception:
            status_code[0] = 500
            self._record(path, 0, 0, True)
            raise
        else:
            latency = (time.time() - start_time) * 1000
            self._record(path, latency, cost, status_code[0] >= 400)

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

    def _calculate_cost(self, path: str) -> float:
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
        # 2026 FIX: No manual trimming needed — latency_ms uses bounded deque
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
def _get_endpoint_category(path: str) -> str:
    if '/api/' in path: return 'api'
    if '/webhooks/' in path: return 'webhooks'
    if '/health' in path or '/ready' in path: return 'health'
    return 'other'

def _is_excluded_path(path: str) -> bool:
    return any(p in path for p in ['/health', '/ready', '/metrics', '/static'])

def _get_client_id(scope) -> str:
    for k, v in scope.get("headers", []):
        if k in (b"x-client-id", b"cf-ray", b"x-forwarded-for"):
            return v.decode("latin-1").split(",")[0].strip()
    client = scope.get("client")
    if client:
        return client[0]
    return "unknown"

UsageTrackerMiddleware = UsageTracker
