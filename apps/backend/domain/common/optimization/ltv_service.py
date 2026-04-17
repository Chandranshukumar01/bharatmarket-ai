"""Predictive LTV Service
Uses Gemini to predict 90-day customer spend based on RFM data.
Includes caching and batching support.
"""

from __future__ import annotations

import json
import logging
import os
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from uuid import UUID

from langchain_google_genai import ChatGoogleGenerativeAI
from pydantic import BaseModel

from backend.core.clients import get_redis_client
from backend.core.db import get_async_session
from backend.core.db.models import Customer
from backend.domain.analytics.budget_manager import get_budget_manager
from backend.core.config.settings import get_settings

logger = logging.getLogger(__name__)


class LTVResult(BaseModel):
    customer_id: str
    predicted_90d_spend: float
    confidence_score: float
    reasoning: str


class LTVService:
    def __init__(self):
        self.settings = get_settings()
        self.redis = get_redis_client()

    async def predict_ltv(self, customer_id: UUID) -> Optional[LTVResult]:
        """Predict LTV for a single customer with caching."""
        if os.getenv("DEMO_MODE") == "true":
            return self._get_mock_result(str(customer_id))

        # 1. Check Cache
        cache_key = f"ltv_cache:{customer_id}"
        if self.redis:
            try:
                cached = self.redis.get(cache_key)
                if cached:
                    return LTVResult.model_validate_json(cached)
            except Exception:
                pass

        # 2. Get Data
        session = get_async_session()
        if session is None:
            return self._get_mock_result(str(customer_id))
        
        async with session as session:
            customer = await session.get(Customer, customer_id)
            if not customer:
                return None

            rfm_data = self._extract_rfm(customer)

        # 3. Predict
        results = await self.predict_ltv_batch([rfm_data])
        result = results[0] if results else None

        # 4. Cache
        if result and self.redis:
            try:
                self.redis.setex(cache_key, 86400, result.model_dump_json())
            except Exception:
                pass

        return result

    async def predict_ltv_batch(
        self, customers_rfm: List[Dict[str, Any]]
    ) -> List[LTVResult]:
        """Batch predict LTV for multiple customers to optimize API usage."""
        if not customers_rfm:
            return []

        # If no API key or budget reached, use fallback
        if (
            not self.settings.google_api_key
            or not get_budget_manager().check_and_increment("gemini_api")
        ):
            return [self._get_fallback_result(c["id"], c) for c in customers_rfm]

        prompt = f"""
        You are a financial analyst for Indian SMEs. Predict the next 90-day spend
        (in INR) for the following customers.
        Consider:
        - High recency (low days since last order) + High frequency = Very High LTV.
        - High AOV = High potential.
        - Old customers who stopped buying = Churn risk (Low LTV).

        Customer Data (JSON List):
        {json.dumps(customers_rfm, indent=2)}

        Return ONLY a JSON list with fields: customer_id, predicted_90d_spend,
        confidence_score (0.0-1.0), and reasoning.
        """

        try:
            llm = ChatGoogleGenerativeAI(
                model=self.settings.google_model,
                google_api_key=self.settings.google_api_key,
                temperature=0.2,
            )
            response = await llm.ainvoke(prompt)

            # Parse JSON from response
            match = re.search(r"\[.*\]", response.content, re.DOTALL)
            if match:
                data_list = json.loads(match.group())
                return [LTVResult(**d) for d in data_list]

        except Exception as e:
            logger.error(f"Batch LTV prediction failed: {e}")

        # Fallback for all
        return [self._get_fallback_result(c["id"], c) for c in customers_rfm]

    def _extract_rfm(self, customer: Customer) -> Dict[str, Any]:
        now = datetime.now(timezone.utc)
        # Handle possible timezone-aware vs naive comparison
        last_order_at = customer.last_order_at
        if last_order_at and last_order_at.tzinfo is None:
            last_order_at = last_order_at.replace(tzinfo=timezone.utc)

        last_order_days = (now - last_order_at).days if last_order_at else 365
        return {
            "id": str(customer.id),
            "total_orders": customer.total_orders,
            "total_revenue": customer.total_revenue,
            "avg_order_value": customer.avg_order_value,
            "days_since_last_order": last_order_days,
            "city_tier": customer.city_tier or 2,
        }

    def _get_fallback_result(self, customer_id: str, rfm: Dict[str, Any]) -> LTVResult:
        # Simple heuristic fallback
        aov = rfm.get("avg_order_value", 0)
        recency = rfm.get("days_since_last_order", 365)
        frequency = rfm.get("total_orders", 0)

        multiplier = 0.0
        if recency < 30:
            multiplier = 1.5 if frequency > 5 else 1.0
        elif recency < 90:
            multiplier = 0.5
        else:
            multiplier = 0.1

        predicted = round(aov * multiplier, 2)
        return LTVResult(
            customer_id=customer_id,
            predicted_90d_spend=predicted,
            confidence_score=0.3,
            reasoning="Heuristic fallback based on recency and AOV.",
        )

    def _get_mock_result(self, customer_id: str) -> LTVResult:
        return LTVResult(
            customer_id=customer_id,
            predicted_90d_spend=12500.0,
            confidence_score=0.88,
            reasoning=(
                "High-value 'Champion' segment detected. Consistent quarterly purchases "
                "during Jaipur jewelry festivals suggest 2.5x increase in 90-day spend."
            ),
        )


_ltv_service: Optional[LTVService] = None


def get_ltv_service() -> LTVService:
    global _ltv_service
    if _ltv_service is None:
        _ltv_service = LTVService()
    return _ltv_service
