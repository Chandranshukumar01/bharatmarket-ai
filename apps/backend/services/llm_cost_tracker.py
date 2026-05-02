"""LLM cost tracking and optimization."""

from typing import Dict, Any, Optional
from datetime import datetime, timedelta
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
import logging

logger = logging.getLogger(__name__)


@dataclass
class LLMUsage:
    """Record of LLM API usage."""

    model: str
    input_tokens: int
    output_tokens: int
    cost_usd: float
    timestamp: datetime
    user_id: Optional[str] = None
    campaign_id: Optional[str] = None


class LLMCostTracker:
    """Track and optimize LLM API costs."""

    # Pricing per 1M tokens (2026 verified rates)
    PRICING = {
        "gemini-1.5-flash": {"input": 0.075, "output": 0.30},
        "gemini-2.5-flash-lite": {"input": 0.10, "output": 0.40},
        "gemini-2.5-flash": {"input": 0.30, "output": 2.50},
        "gemini-2.5-pro": {"input": 1.25, "output": 10.00},
        "gpt-4o-mini": {"input": 0.15, "output": 0.60},
        "gpt-4o": {"input": 2.50, "output": 10.00},
    }

    # Context length threshold for surcharge (200k tokens)
    CONTEXT_LENGTH_THRESHOLD = 200_000

    # Surcharge multiplier for context-length pricing
    CONTEXT_SURCHARGE_MULTIPLIER = 2.0

    def __init__(self):
        self.usage_history: list[LLMUsage] = []
        self.max_history_entries = 10000
        self._cache_hits = 0
        self._cache_misses = 0

    def _apply_context_surcharge(
        self, base_cost: Decimal, total_tokens: int
    ) -> Decimal:
        """Apply 2x surcharge for context above 200k tokens."""
        if total_tokens > self.CONTEXT_LENGTH_THRESHOLD:
            return base_cost * Decimal(str(self.CONTEXT_SURCHARGE_MULTIPLIER))
        return base_cost

    def calculate_cost(
        self, model: str, input_tokens: int, output_tokens: int
    ) -> float:
        """Calculate cost for API call with context-length awareness."""
        pricing = self.PRICING.get(model, self.PRICING["gemini-2.5-flash"])

        # Calculate base costs with Decimal precision
        input_cost = (
            Decimal(str(input_tokens))
            / Decimal("1_000_000")
            * Decimal(str(pricing["input"]))
        )
        output_cost = (
            Decimal(str(output_tokens))
            / Decimal("1_000_000")
            * Decimal(str(pricing["output"]))
        )
        base_cost = input_cost + output_cost

        # Apply context-length surcharge if applicable
        total_tokens = input_tokens + output_tokens
        final_cost = self._apply_context_surcharge(base_cost, total_tokens)

        # Round to $0.000001 precision
        return float(final_cost.quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP))

    def record_usage(
        self,
        model: str,
        input_tokens: int,
        output_tokens: int,
        user_id: Optional[str] = None,
        campaign_id: Optional[str] = None,
    ) -> float:
        """Record LLM usage and return cost."""
        cost = self.calculate_cost(model, input_tokens, output_tokens)

        usage = LLMUsage(
            model=model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost_usd=cost,
            timestamp=datetime.utcnow(),
            user_id=user_id,
            campaign_id=campaign_id,
        )

        self.usage_history.append(usage)
        if len(self.usage_history) > self.max_history_entries:
            # Keep recent window to prevent unbounded memory growth.
            self.usage_history = self.usage_history[-self.max_history_entries :]

        logger.info(
            f"LLM_USAGE: model={model}, tokens={input_tokens}+{output_tokens}, "
            f"cost=${cost:.6f}, user={user_id}"
        )

        return cost

    def get_cost_summary(self, days: int = 30) -> Dict[str, Any]:
        """Get cost summary for time period."""
        cutoff = datetime.utcnow() - timedelta(days=days)
        recent_usage = [u for u in self.usage_history if u.timestamp > cutoff]

        total_cost = sum(u.cost_usd for u in recent_usage)
        total_calls = len(recent_usage)
        total_input = sum(u.input_tokens for u in recent_usage)
        total_output = sum(u.output_tokens for u in recent_usage)

        # Cost by model
        by_model = {}
        for u in recent_usage:
            by_model[u.model] = by_model.get(u.model, 0) + u.cost_usd

        # Cost by user (top 10)
        by_user = {}
        for u in recent_usage:
            if u.user_id:
                by_user[u.user_id] = by_user.get(u.user_id, 0) + u.cost_usd

        top_users = sorted(by_user.items(), key=lambda x: x[1], reverse=True)[:10]

        return {
            "period_days": days,
            "total_cost_usd": round(total_cost, 4),
            "total_calls": total_calls,
            "total_input_tokens": total_input,
            "total_output_tokens": total_output,
            "avg_cost_per_call": round(total_cost / total_calls, 6)
            if total_calls > 0
            else 0,
            "by_model": {k: round(v, 4) for k, v in by_model.items()},
            "top_users_by_cost": [
                {"user_id": u, "cost": round(c, 4)} for u, c in top_users
            ],
            "cache_hit_rate": self._get_cache_hit_rate(),
        }

    def record_cache_hit(self):
        """Record a cache hit."""
        self._cache_hits += 1

    def record_cache_miss(self):
        """Record a cache miss."""
        self._cache_misses += 1

    def _get_cache_hit_rate(self) -> float:
        """Calculate cache hit rate."""
        total = self._cache_hits + self._cache_misses
        if total == 0:
            return 0.0
        return round(self._cache_hits / total, 4)

    def calculate_ceai(self) -> float:
        """Cost per Effective AI Interaction (2026 KPI)."""
        successful = [u for u in self.usage_history if u.cost_usd > 0]
        if not successful:
            return 0.0
        return sum(u.cost_usd for u in successful) / len(successful)

    def calculate_roi_per_token(self, total_revenue: float) -> dict:
        """ROI per 1k tokens — The Most Important Metric of 2026."""
        total_tokens = sum(u.input_tokens + u.output_tokens for u in self.usage_history)
        total_cost = sum(u.cost_usd for u in self.usage_history)
        if total_tokens == 0:
            return {"roi_per_1k_tokens": 0, "total_tokens": 0, "revenue": total_revenue}
        return {
            "roi_per_1k_tokens": round(
                (total_revenue - total_cost) / (total_tokens / 1000), 4
            ),
            "total_tokens": total_tokens,
            "total_cost_usd": round(total_cost, 4),
            "revenue": total_revenue,
            "profit": round(total_revenue - total_cost, 4),
        }


# Global instance
cost_tracker = LLMCostTracker()
