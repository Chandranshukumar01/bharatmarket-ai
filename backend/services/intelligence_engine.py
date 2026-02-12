"""Predictive Campaign Intelligence Engine
5-Layer Stack: Historical, Cultural, Competitive, Predictive, and Auto-Optimization.
"""

import logging
from datetime import datetime
from typing import Any, Dict, Optional

from sqlalchemy import func, select

from backend.services.clients import get_redis_client
from backend.services.db import get_async_session
from backend.services.db_models import (
    CampaignEngagement,
    CampaignRun,
    IntelligenceCache,
)
from config.settings import get_settings

logger = logging.getLogger(__name__)


class IntelligenceEngine:
    """Predicts campaign performance and evaluates results using a 5-layer intelligence stack."""

    # Layer 2: Cultural Pattern Recognition (Hardcoded for Free Tier)
    FESTIVAL_PATTERNS = {
        "diwali": {
            "mumbai": {
                "retail": {"optimal_days_before": 7, "optimal_hour": 18, "uplift": 3.5}
            },
            "jaipur": {
                "jewelry": {
                    "optimal_days_before": 10,
                    "optimal_hour": 11,
                    "uplift": 4.2,
                }
            },
            "surat": {
                "textiles": {
                    "optimal_days_before": 5,
                    "optimal_hour": 17,
                    "uplift": 3.8,
                }
            },
        },
        "navratri": {
            "mumbai": {
                "fashion": {"optimal_days_before": 3, "optimal_hour": 19, "uplift": 2.9}
            },
            "surat": {
                "textiles": {
                    "optimal_days_before": 7,
                    "optimal_hour": 12,
                    "uplift": 3.2,
                }
            },
        },
        "dhanteras": {
            "jaipur": {
                "jewelry": {"optimal_days_before": 1, "optimal_hour": 10, "uplift": 5.0}
            }
        },
    }

    def __init__(self):
        self.settings = get_settings()
        self.redis = get_redis_client()

    # --- Layer 1: Historical Performance Base ---

    async def refresh_performance_matrix(self):
        """Aggregate campaign history into a performance matrix."""
        async with get_async_session() as session:
            if session is None:
                return

            # Group by city, festival, business_type and calculate avg ROI
            stmt = select(
                CampaignRun.city,
                CampaignRun.festival,
                CampaignRun.business_type,
                func.avg(CampaignRun.expected_roi).label("avg_roi"),
                func.count().label("sample_size"),
            ).group_by(
                CampaignRun.city, CampaignRun.festival, CampaignRun.business_type
            )

            result = await session.execute(stmt)
            matrix = {}
            for row in result:
                key = f"{row.city}_{row.festival}_{row.business_type}"
                matrix[key] = {
                    "avg_roi": round(float(row.avg_roi), 2),
                    "n": int(row.sample_size),
                }

            # Cache the matrix in DB
            cache_row = IntelligenceCache(
                key="performance_matrix", data=matrix, updated_at=datetime.utcnow()
            )
            await session.merge(cache_row)
            await session.commit()
            logger.info("✅ Intelligence Engine: Layer 1 Performance Matrix refreshed.")

    async def get_historical_benchmark(
        self, city: str, festival: str, business_type: str
    ) -> Optional[Dict[str, Any]]:
        async with get_async_session() as session:
            if session is None:
                return None
            cache = await session.get(IntelligenceCache, "performance_matrix")
            if not cache:
                return None

            key = f"{city.lower()}_{festival.lower()}_{business_type.lower()}"
            return cache.data.get(key)

    # --- Layer 2: Cultural Pattern Recognition ---

    def get_cultural_recommendation(
        self, city: str, festival: str, business_type: str
    ) -> Dict[str, Any]:
        festival_data = self.FESTIVAL_PATTERNS.get(festival.lower(), {})
        city_data = festival_data.get(city.lower(), {})
        category_data = city_data.get(business_type.lower(), {})

        if not category_data:
            # Market average fallback
            return {
                "optimal_days_before": 3,
                "optimal_hour": 18,
                "uplift_multiplier": 1.5,
                "is_fallback": True,
            }

        return {
            "optimal_days_before": category_data["optimal_days_before"],
            "optimal_hour": category_data["optimal_hour"],
            "uplift_multiplier": category_data["uplift"],
            "is_fallback": False,
        }

    # --- Layer 3: Competitive Intelligence (Simulated Benchmark) ---

    async def get_market_benchmarks(
        self, city: str, business_type: str
    ) -> Dict[str, Any]:
        """Anonymized industry benchmarks for Indian SMEs."""
        # In a real app, this comes from an aggregated global project
        # For demo, we use regional heuristics
        benchmarks = {
            "mumbai": {"retail": {"open_rate": 0.22, "conv_rate": 0.035, "roi": 1.8}},
            "jaipur": {"jewelry": {"open_rate": 0.28, "conv_rate": 0.042, "roi": 2.4}},
            "surat": {"textiles": {"open_rate": 0.25, "conv_rate": 0.038, "roi": 2.1}},
        }

        city_bench = benchmarks.get(city.lower(), {}).get(business_type.lower())
        if not city_bench:
            return {
                "open_rate": 0.18,
                "conv_rate": 0.028,
                "roi": 1.5,
                "is_generic": True,
            }

        return {**city_bench, "is_generic": False}

    # --- Layer 4: Predictive Scoring Engine ---

    async def predict_campaign_performance(
        self, params: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Weighted ensemble prediction engine."""
        city = params.get("city", "")
        festival = params.get("festival", "")
        biz_type = params.get("business_type", "")
        params.get("budget", 0)

        # 1. Historical Data (40% weight)
        hist = await self.get_historical_benchmark(city, festival, biz_type)
        hist_score = hist["avg_roi"] if hist else 1.0

        # 2. Cultural Patterns (30% weight)
        cult = self.get_cultural_recommendation(city, festival, biz_type)
        cult_score = cult["uplift_multiplier"]

        # 3. Market Benchmarks (20% weight)
        market = await self.get_market_benchmarks(city, biz_type)
        market_score = market["roi"]

        # 4. Model Ensemble
        # Simple weighted sum for ROI prediction
        predicted_roi = (hist_score * 0.4) + (cult_score * 0.3) + (market_score * 0.3)
        predicted_roi = round(predicted_roi, 2)

        # Confidence calculation
        confidence = 0.5
        if hist:
            confidence += 0.2
        if not cult.get("is_fallback"):
            confidence += 0.15
        if not market.get("is_generic"):
            confidence += 0.1

        # Ranges
        margin_of_error = 0.5 * (1.1 - confidence)

        return {
            "predicted_roi": predicted_roi,
            "roi_range": [
                round(predicted_roi - margin_of_error, 2),
                round(predicted_roi + margin_of_error, 2),
            ],
            "confidence": round(confidence, 2),
            "open_rate": market["open_rate"],
            "conversion_rate": market["conv_rate"],
            "recommendations": {
                "send_time": f"{cult['optimal_hour']}:00 (IST)",
                "days_before": cult["optimal_days_before"],
                "action": "✅ Proceed" if predicted_roi > 1.8 else "⚠️ Optimize Tone",
            },
        }

    # --- Layer 5: Auto-Optimization Loop ---

    async def record_actual_performance(self, campaign_id: int, actual_roi: float):
        """Feedback loop to improve models."""
        async with get_async_session() as session:
            if session is None:
                return

            # Record engagement
            engagement = CampaignEngagement(
                campaign_id=campaign_id,
                engagement_type="conversion",
                value=actual_roi,
                created_at=datetime.utcnow(),
            )
            session.add(engagement)

            # Trigger refresh if needed (In a real app, this might be throttled)
            # await self.refresh_performance_matrix()

            await session.commit()
            logger.info(
                f"🔄 Feedback loop: Recorded {actual_roi}x ROI for campaign {campaign_id}"
            )


_intelligence_engine: Optional[IntelligenceEngine] = None


def get_intelligence_engine() -> IntelligenceEngine:
    global _intelligence_engine
    if _intelligence_engine is None:
        _intelligence_engine = IntelligenceEngine()
    return _intelligence_engine
