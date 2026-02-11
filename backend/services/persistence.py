from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from backend.services.db import (
    get_async_engine,
    get_async_session,
    is_postgres_configured,
)
from backend.services.db_models import Base, CampaignRun, PredictionRun


def _to_iso(value: Any) -> Optional[str]:
    if isinstance(value, datetime):
        return value.isoformat()
    return None


async def init_db_schema() -> bool:
    engine = get_async_engine()
    if not engine or Base is None:
        return False

    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        return True
    except Exception:
        return False


async def save_campaign_run(
    *, payload: Dict[str, Any], result: Dict[str, Any]
) -> Optional[int]:
    if not is_postgres_configured() or CampaignRun is None:
        return None

    async with get_async_session() as session:
        if session is None:
            return None

        try:
            row = CampaignRun(
                city=str(payload.get("city", "")),
                festival=str(payload.get("festival", "")),
                business_type=str(payload.get("business_type", "")),
                budget=float(payload.get("budget", 0.0)),
                language=str(payload.get("language", "")),
                message=str(result.get("message", "")),
                cultural_score=float(result.get("cultural_score", 0.0)),
                expected_roi=float(result.get("expected_roi", 0.0)),
                draft_json=result.get("draft"),
                validation_json=result.get("validation"),
                raw_json=result,
            )
            session.add(row)
            await session.commit()
            await session.refresh(row)
            return int(row.id)
        except Exception:
            try:
                await session.rollback()
            except Exception as e:
                import logging

                logging.getLogger(__name__).warning(f"Rollback failed: {e}")
            return None


async def save_prediction_run(
    *, payload: Dict[str, Any], result: Dict[str, Any]
) -> Optional[int]:
    if not is_postgres_configured() or PredictionRun is None:
        return None

    async with get_async_session() as session:
        if session is None:
            return None

        prediction = result.get("prediction") if isinstance(result, dict) else None
        if not isinstance(prediction, dict):
            prediction = {}

        try:
            row = PredictionRun(
                city=str(payload.get("city", "")),
                festival=str(payload.get("festival", "")),
                business_type=str(payload.get("business_type", "")),
                historical_avg_daily_sales=float(
                    payload.get("historical_avg_daily_sales", 0.0)
                ),
                expected_uplift_percent=float(
                    prediction.get("expected_uplift_percent", 0.0)
                ),
                confidence=float(
                    result.get("confidence", prediction.get("confidence", 0.0))
                ),
                model_used=str(result.get("model_used", "")),
                raw_json=result,
            )
            session.add(row)
            await session.commit()
            await session.refresh(row)
            return int(row.id)
        except Exception:
            try:
                await session.rollback()
            except Exception:
                return
            return None


async def list_campaign_runs(
    *,
    limit: int = 50,
    offset: int = 0,
    city: Optional[str] = None,
    business_type: Optional[str] = None,
) -> List[Dict[str, Any]]:
    import logging

    logger = logging.getLogger(__name__)

    if not is_postgres_configured() or CampaignRun is None:
        logger.warning(
            "list_campaign_runs: Database not configured or CampaignRun model unavailable"
        )
        return []

    limit = max(1, min(int(limit), 200))
    offset = max(0, int(offset))

    async with get_async_session() as session:
        if session is None:
            return []

        try:
            from sqlalchemy import desc, select  # type: ignore

            stmt = select(CampaignRun)
            if city:
                stmt = stmt.where(CampaignRun.city == city.lower())
            if business_type:
                stmt = stmt.where(CampaignRun.business_type == business_type.lower())
            stmt = (
                stmt.order_by(desc(CampaignRun.created_at)).limit(limit).offset(offset)
            )

            rows = (await session.execute(stmt)).scalars().all()
            return [
                {
                    "id": int(row.id),
                    "created_at": _to_iso(row.created_at),
                    "city": row.city,
                    "festival": row.festival,
                    "business_type": row.business_type,
                    "budget": float(row.budget),
                    "language": row.language,
                    "message": row.message,
                    "cultural_score": float(row.cultural_score),
                    "expected_roi": float(row.expected_roi),
                    "is_demo_mode": row.raw_json.get("is_demo_mode", False)
                    if row.raw_json
                    else False,
                }
                for row in rows
            ]
        except Exception as e:
            logger.error(f"list_campaign_runs query failed: {e}")
            return []


async def list_prediction_runs(
    *,
    limit: int = 50,
    offset: int = 0,
    city: Optional[str] = None,
    business_type: Optional[str] = None,
) -> List[Dict[str, Any]]:
    if not is_postgres_configured() or PredictionRun is None:
        return []

    limit = max(1, min(int(limit), 200))
    offset = max(0, int(offset))

    async with get_async_session() as session:
        if session is None:
            return []

        try:
            from sqlalchemy import desc, select  # type: ignore

            stmt = select(PredictionRun)
            if city:
                stmt = stmt.where(PredictionRun.city == city.lower())
            if business_type:
                stmt = stmt.where(PredictionRun.business_type == business_type.lower())
            stmt = (
                stmt.order_by(desc(PredictionRun.created_at))
                .limit(limit)
                .offset(offset)
            )

            rows = (await session.execute(stmt)).scalars().all()
            return [
                {
                    "id": int(row.id),
                    "created_at": _to_iso(row.created_at),
                    "city": row.city,
                    "festival": row.festival,
                    "business_type": row.business_type,
                    "historical_avg_daily_sales": float(row.historical_avg_daily_sales),
                    "expected_uplift_percent": float(row.expected_uplift_percent),
                    "confidence": float(row.confidence),
                    "model_used": row.model_used,
                }
                for row in rows
            ]
        except Exception:
            return []
