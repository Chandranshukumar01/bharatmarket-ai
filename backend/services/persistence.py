from __future__ import annotations

import asyncio
import functools
import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from typing import Any, Dict, List, Optional

from backend.services.db import (
    get_async_engine,
    get_async_session,
    is_postgres_configured,
)
from backend.services.db_models import Base, CampaignRun, PredictionRun

# Thread pool for running blocking DB operations
_db_executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="db_worker")

# Database operation timeout (seconds)
DB_TIMEOUT = 3


def _run_in_thread(func):
    """Decorator to run blocking function in thread pool with timeout."""

    @functools.wraps(func)
    async def wrapper(*args, **kwargs):
        loop = asyncio.get_event_loop()
        try:
            return await asyncio.wait_for(
                loop.run_in_executor(
                    _db_executor, functools.partial(func, *args, **kwargs)
                ),
                timeout=DB_TIMEOUT,
            )
        except asyncio.TimeoutError:
            logging.getLogger(__name__).warning(
                f"{func.__name__} timed out after {DB_TIMEOUT}s"
            )
            return None
        except Exception as e:
            logging.getLogger(__name__).warning(f"{func.__name__} failed: {e}")
            return None

    return wrapper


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


@_run_in_thread
def _save_campaign_run_sync(
    payload: Dict[str, Any], result: Dict[str, Any]
) -> Optional[int]:
    """Synchronous version of save_campaign_run to run in thread pool."""
    import asyncio

    async def _impl():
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
                    logging.getLogger(__name__).warning(f"Rollback failed: {e}")
                return None

    # Run the async function in the current thread's event loop
    try:
        return asyncio.run(_impl())
    except Exception:
        return None


async def save_campaign_run(
    *, payload: Dict[str, Any], result: Dict[str, Any]
) -> Optional[int]:
    if not is_postgres_configured() or CampaignRun is None:
        return None
    return await _save_campaign_run_sync(payload, result)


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
                pass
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
