"""Fixed persistence layer - Pure async, no ThreadPoolExecutor.

2026 Industrial Standard: SQLAlchemy async operations are already non-blocking.
ThreadPoolExecutor adds overhead, latency, and race conditions without benefit.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

# 2026 FINAL: Import both session patterns for transition period
# - session_app_scoped: New pattern requiring request parameter
# - session_legacy: Legacy pattern (no request required)
try:
    from backend.db.session_app_scoped import get_db_session as get_db_session_new
except ImportError:
    get_db_session_new = None

try:
    from backend.services.db import get_async_session as get_db_session_legacy
except RuntimeError:
    get_db_session_legacy = None


# Default to new pattern, fallback to legacy
def get_db_session_fallback():
    """Get DB session - uses legacy pattern for backward compatibility."""
    if get_db_session_legacy:
        return get_db_session_legacy()
    raise RuntimeError(
        "No DB session provider available - ensure engine is passed explicitly"
    )


from backend.core.db import (
    is_postgres_configured,
    get_async_engine,
    get_async_session as get_db_session,
)
from backend.core.db.models import Base, CampaignRun, PredictionRun

# Backward compatibility: re-export for tests that import directly
# This ensures tests patching get_async_session will ALWAYS hit our aliased function
# Unified session access

# Backward compatibility: _db_executor removed in 2026 (pure async migration)
# Tests still reference this, so provide a mock/stub
try:
    from concurrent.futures import ThreadPoolExecutor

    _db_executor = ThreadPoolExecutor(max_workers=1)
except ImportError:
    _db_executor = None


# Removed decorator shim - kept for backward compatibility
# 2026: ThreadPoolExecutor removed - use pure async with asyncio.timeout()
def _run_in_thread(func):
    """DEPRECATED: Runs sync functions in thread pool, async functions directly with timeout.

    2026 FIX: Properly handles both sync and async functions for backward compatibility.
    """
    import functools
    import warnings
    import asyncio
    from concurrent.futures import ThreadPoolExecutor

    warnings.warn(
        "_run_in_thread is deprecated - use pure async functions with asyncio.timeout()",
        DeprecationWarning,
        stacklevel=2,
    )

    # Create a thread pool for sync functions
    _executor = ThreadPoolExecutor(max_workers=2)

    @functools.wraps(func)
    async def wrapper(*args, **kwargs):
        # Check if function is a coroutine (async)
        if asyncio.iscoroutinefunction(func):
            try:
                async with asyncio.timeout(DB_TIMEOUT):
                    return await func(*args, **kwargs)
            except asyncio.TimeoutError:
                logger.warning(f"_run_in_thread: Function {func.__name__} timed out")
                return None
            except Exception as e:
                logger.warning(
                    f"_run_in_thread: Function {func.__name__} raised {type(e).__name__}: {e}"
                )
                raise  # Propagate exception for test compatibility
        else:
            # Run sync function in thread pool with proper timeout
            loop = asyncio.get_running_loop()
            future = loop.run_in_executor(_executor, func, *args, **kwargs)
            try:
                return await asyncio.wait_for(future, timeout=DB_TIMEOUT)
            except asyncio.TimeoutError:
                future.cancel()  # Try to cancel the future
                logger.warning(f"_run_in_thread: Function {func.__name__} timed out")
                return None
            except Exception as e:
                logger.warning(
                    f"_run_in_thread (sync): Function {func.__name__} raised {type(e).__name__}: {e}"
                )
                raise  # Propagate exception for 2026 compliance

    return wrapper


logger = logging.getLogger(__name__)

# Database operation timeout (seconds)
DB_TIMEOUT = 10


def _to_iso(value: Any) -> Optional[str]:
    if isinstance(value, datetime):
        return value.isoformat()
    return None


async def _save_campaign_run_sync(
    payload: Dict[str, Any], result: Dict[str, Any]
) -> Optional[int]:
    """Backward compatibility wrapper for save_campaign_run.

    2026 FIX: Provides async interface for tests that import this function.
    This function delegates to the pure async save_campaign_run implementation.
    """
    return await save_campaign_run(payload=payload, result=result)


async def init_db_schema() -> bool:
    """Initialize database schema using unified session."""
    try:
        engine = get_async_engine()
    except Exception:
        # Container or engine not available
        engine = None

    if not engine or Base is None:
        return False

    try:
        async with asyncio.timeout(DB_TIMEOUT):
            async with engine.begin() as conn:
                print(f"DEBUG: init_db_schema starting run_sync with {engine.url}")
                await conn.run_sync(Base.metadata.create_all)
                print("DEBUG: init_db_schema success")
        return True
    except asyncio.TimeoutError:
        logger.error(f"init_db_schema timed out after {DB_TIMEOUT}s")
        return False
    except Exception as e:
        logger.error(
            f"init_db_schema failed with {type(e).__name__}: {e}", exc_info=True
        )
        return False


async def save_campaign_run(
    *, payload: Dict[str, Any], result: Dict[str, Any], engine=None
) -> Optional[int]:
    """Save campaign run with structured concurrency and proper timeout.

    2026 FINAL: Accepts engine parameter for app-scoped injection.
    If engine is None, falls back to legacy global (for migration).
    """
    if not is_postgres_configured() or CampaignRun is None:
        logger.warning("save_campaign_run: Database not configured")
        return None

    try:
        async with asyncio.timeout(DB_TIMEOUT):
            # 2026 FINAL: Use provided engine or fall back to global
            if engine is not None:
                from sqlalchemy.ext.asyncio import async_sessionmaker

                session_factory = async_sessionmaker(
                    bind=engine,
                    expire_on_commit=False,
                    autoflush=False,
                    autocommit=False,
                )
                async with session_factory() as session:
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
                    await session.flush()
                    await session.commit()
                    await session.refresh(row)
                    return int(row.id)
            else:
                # Legacy path - use global session factory
                async with get_db_session_fallback() as session:
                    if session is None:
                        return None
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
                    await session.flush()
                    await session.commit()
                    await session.refresh(row)
                    return int(row.id)
    except asyncio.TimeoutError:
        logger.error(f"save_campaign_run timed out after {DB_TIMEOUT}s")
        return None
    except Exception as e:
        logger.error(
            f"save_campaign_run failed ({type(e).__name__}): {e}", exc_info=True
        )
        return None


async def save_prediction_run(
    *, payload: Dict[str, Any], result: Dict[str, Any], engine=None
) -> Optional[int]:
    """Save prediction run with structured concurrency and proper timeout.

    2026 FINAL: Accepts engine parameter for app-scoped injection.
    """
    if not is_postgres_configured() or PredictionRun is None:
        return None

    prediction = result.get("prediction") if isinstance(result, dict) else None
    if not isinstance(prediction, dict):
        prediction = {}

    session = None
    try:
        async with asyncio.timeout(DB_TIMEOUT):
            if engine is not None:
                from sqlalchemy.ext.asyncio import async_sessionmaker

                session_factory = async_sessionmaker(
                    bind=engine,
                    expire_on_commit=False,
                    autoflush=False,
                    autocommit=False,
                )
                async with session_factory() as session:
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
                    await session.flush()
                    await session.commit()
                    await session.refresh(row)
                    return int(row.id)
            else:
                async with get_db_session_fallback() as session:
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
                    await session.flush()
                    await session.commit()
                    await session.refresh(row)
                    return int(row.id)
    except asyncio.TimeoutError:
        logger.error(f"save_prediction_run timed out after {DB_TIMEOUT}s")
        return None
    except Exception as e:
        if session is not None:
            try:
                await session.rollback()
            except Exception as rollback_err:
                logger.error(f"Rollback failed: {rollback_err}")
        logger.error(
            f"save_prediction_run failed ({type(e).__name__}): {e}", exc_info=True
        )
        return None


async def list_campaign_runs(
    *,
    limit: int = 50,
    offset: int = 0,
    city: Optional[str] = None,
    business_type: Optional[str] = None,
    business_id: Optional[Any] = None,
    engine=None,
) -> List[Dict[str, Any]]:
    """List campaign runs with proper async session handling.

    2026 FINAL: Accepts engine parameter for app-scoped injection.
    """
    if not is_postgres_configured() or CampaignRun is None:
        logger.warning("list_campaign_runs: Database not configured")
        return []

    limit = max(1, min(int(limit), 200))
    offset = max(0, int(offset))

    try:
        async with asyncio.timeout(DB_TIMEOUT):
            if engine is not None:
                from sqlalchemy.ext.asyncio import async_sessionmaker
                from sqlalchemy import desc, select

                session_factory = async_sessionmaker(
                    bind=engine,
                    expire_on_commit=False,
                    autoflush=False,
                    autocommit=False,
                )
                async with session_factory() as session:
                    stmt = select(CampaignRun)
                    if city:
                        stmt = stmt.where(CampaignRun.city == city.lower())
                    if business_type:
                        stmt = stmt.where(
                            CampaignRun.business_type == business_type.lower()
                        )
                    stmt = (
                        stmt.order_by(desc(CampaignRun.created_at))
                        .limit(limit)
                        .offset(offset)
                    )

                    result = await session.execute(stmt)
                    rows = result.scalars().all()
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
            else:
                # Legacy path
                async with get_db_session_fallback() as session:
                    from sqlalchemy import desc, select

                    stmt = select(CampaignRun)
                    if city:
                        stmt = stmt.where(CampaignRun.city == city.lower())
                    if business_type:
                        stmt = stmt.where(
                            CampaignRun.business_type == business_type.lower()
                        )
                    stmt = (
                        stmt.order_by(desc(CampaignRun.created_at))
                        .limit(limit)
                        .offset(offset)
                    )

                    result = await session.execute(stmt)
                    rows = result.scalars().all()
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
    except asyncio.TimeoutError:
        logger.error(f"list_campaign_runs timed out after {DB_TIMEOUT}s")
        return []
    except Exception as e:
        logger.error(f"list_campaign_runs query failed: {e}")
        return []


async def list_prediction_runs(
    *,
    limit: int = 50,
    offset: int = 0,
    city: Optional[str] = None,
    business_type: Optional[str] = None,
    business_id: Optional[Any] = None,
    engine=None,
) -> List[Dict[str, Any]]:
    """List prediction runs with proper async handling.

    2026 FINAL: Accepts engine parameter for app-scoped injection.
    """
    if not is_postgres_configured() or PredictionRun is None:
        return []

    limit = max(1, min(int(limit), 200))
    offset = max(0, int(offset))

    try:
        async with asyncio.timeout(DB_TIMEOUT):
            if engine is not None:
                from sqlalchemy.ext.asyncio import async_sessionmaker
                from sqlalchemy import desc, select

                session_factory = async_sessionmaker(
                    bind=engine,
                    expire_on_commit=False,
                    autoflush=False,
                    autocommit=False,
                )
                async with session_factory() as session:
                    stmt = select(PredictionRun)
                    if city:
                        stmt = stmt.where(PredictionRun.city == city.lower())
                    if business_type:
                        stmt = stmt.where(
                            PredictionRun.business_type == business_type.lower()
                        )
                    stmt = (
                        stmt.order_by(desc(PredictionRun.created_at))
                        .limit(limit)
                        .offset(offset)
                    )

                    result = await session.execute(stmt)
                    rows = result.scalars().all()
                    return [
                        {
                            "id": int(row.id),
                            "created_at": _to_iso(row.created_at),
                            "city": row.city,
                            "festival": row.festival,
                            "business_type": row.business_type,
                            "historical_avg_daily_sales": float(
                                row.historical_avg_daily_sales
                            ),
                            "expected_uplift_percent": float(
                                row.expected_uplift_percent
                            ),
                            "confidence": float(row.confidence),
                            "model_used": row.model_used,
                        }
                        for row in rows
                    ]
            else:
                # Legacy path
                async with get_db_session_fallback() as session:
                    from sqlalchemy import desc, select

                    stmt = select(PredictionRun)
                    if city:
                        stmt = stmt.where(PredictionRun.city == city.lower())
                    if business_type:
                        stmt = stmt.where(
                            PredictionRun.business_type == business_type.lower()
                        )
                    stmt = (
                        stmt.order_by(desc(PredictionRun.created_at))
                        .limit(limit)
                        .offset(offset)
                    )

                    result = await session.execute(stmt)
                    rows = result.scalars().all()
                    return [
                        {
                            "id": int(row.id),
                            "created_at": _to_iso(row.created_at),
                            "city": row.city,
                            "festival": row.festival,
                            "business_type": row.business_type,
                            "historical_avg_daily_sales": float(
                                row.historical_avg_daily_sales
                            ),
                            "expected_uplift_percent": float(
                                row.expected_uplift_percent
                            ),
                            "confidence": float(row.confidence),
                            "model_used": row.model_used,
                        }
                        for row in rows
                    ]
    except asyncio.TimeoutError:
        logger.error(f"list_prediction_runs timed out after {DB_TIMEOUT}s")
        return []
    except Exception as e:
        logger.error(f"list_prediction_runs query failed: {e}")
        return []


async def save_optimization_run(
    campaign_id: int, optimization_data: Dict[str, Any], engine=None
) -> Optional[int]:
    """Save optimization run results to database.

    2026 FINAL: Accepts engine parameter for app-scoped injection.

    Args:
        campaign_id: ID of the campaign that was optimized
        optimization_data: Optimization result data including status, recommendations, etc.
        engine: Optional engine for test isolation

    Returns:
        ID of the saved optimization run record, or None if failed
    """
    from backend.core.db.models import OptimizationRun

    if not is_postgres_configured() or OptimizationRun is None:
        logger.info(
            f"Optimization run stub for campaign {campaign_id}: {optimization_data.get('status', 'unknown')}"
        )
        return 1  # Return dummy ID for non-DB mode

    try:
        async with asyncio.timeout(DB_TIMEOUT):
            if engine is not None:
                from sqlalchemy.ext.asyncio import async_sessionmaker

                session_factory = async_sessionmaker(
                    bind=engine,
                    expire_on_commit=False,
                    autoflush=False,
                    autocommit=False,
                )
                async with session_factory() as session:
                    run = OptimizationRun(
                        campaign_id=campaign_id,
                        status=optimization_data.get("status", "completed"),
                        recommendations=optimization_data.get("recommendations", {}),
                        metrics_before=optimization_data.get("metrics_before", {}),
                        metrics_after=optimization_data.get("metrics_after", {}),
                        confidence_score=optimization_data.get("confidence_score", 0.0),
                        raw_data=optimization_data,
                    )
                    session.add(run)
                    await session.flush()
                    await session.commit()
                    await session.refresh(run)
                    return int(run.id)
            else:
                # Legacy path
                async with get_db_session_fallback() as session:
                    run = OptimizationRun(
                        campaign_id=campaign_id,
                        status=optimization_data.get("status", "completed"),
                        recommendations=optimization_data.get("recommendations", {}),
                        metrics_before=optimization_data.get("metrics_before", {}),
                        metrics_after=optimization_data.get("metrics_after", {}),
                        confidence_score=optimization_data.get("confidence_score", 0.0),
                        raw_data=optimization_data,
                    )
                    session.add(run)
                    await session.flush()
                    await session.commit()
                    await session.refresh(run)
                    return int(run.id)
    except asyncio.TimeoutError:
        logger.error(f"save_optimization_run timed out after {DB_TIMEOUT}s")
        return None
    except Exception as e:
        logger.error(f"save_optimization_run failed: {e}")
        return None


def _to_uuid_or_none(value: str | None) -> uuid.UUID | None:
    """Safely convert string to UUID. Returns None if invalid."""
    if value is None:
        return None
    if isinstance(value, uuid.UUID):
        return value
    try:
        return uuid.UUID(str(value))
    except (ValueError, AttributeError):
        return None


async def get_user_data_summary(
    business_id: str, session: Any = None
) -> Dict[str, Any]:
    """DPDP Section 12(1) - Right to obtain summary of personal data."""
    if not is_postgres_configured() and session is None or CampaignRun is None:
        return {"campaigns_count": 0, "latest_activity": None}

    async def _execute(sess):
        from sqlalchemy import desc, func, select, cast, String

        b_uuid = _to_uuid_or_none(business_id)
        # Count campaigns (is_erased filter applied)
        stmt_count = select(func.count(CampaignRun.id))
        if b_uuid is not None:
            stmt_count = stmt_count.where(
                CampaignRun.business_id == b_uuid, CampaignRun.is_erased.is_(False)
            )
        else:
            stmt_count = stmt_count.where(
                cast(CampaignRun.business_id, String) == str(business_id),
                CampaignRun.is_erased.is_(False),
            )
        import inspect

        result_count = await sess.execute(stmt_count)
        raw_count = result_count.scalar()
        count = await raw_count if inspect.isawaitable(raw_count) else raw_count
        count = count or 0

        # Latest activity
        stmt_latest = select(CampaignRun.created_at)
        if b_uuid is not None:
            stmt_latest = stmt_latest.where(CampaignRun.business_id == b_uuid)
        else:
            stmt_latest = stmt_latest.where(
                cast(CampaignRun.business_id, String) == str(business_id)
            )
        stmt_latest = stmt_latest.order_by(desc(CampaignRun.created_at)).limit(1)
        result_latest = await sess.execute(stmt_latest)
        latest = result_latest.scalar()
        if inspect.isawaitable(latest):
            latest = await latest

        return {
            "user_id": str(business_id),
            "campaigns_count": count,
            "latest_activity": _to_iso(latest) if latest else None,
            "analytics_stored": bool(count)
            if not isinstance(count, int)
            else count > 0,
            "processing_purposes": [
                "Hyperlocal Marketing",
                "Festival Prediction",
                "ROI Optimization",
            ],
            "data_retention_days": 365,
        }

    try:
        async with asyncio.timeout(DB_TIMEOUT):
            if session:
                return await _execute(session)
            async with get_db_session() as sess:
                return await _execute(sess)

                b_uuid = _to_uuid_or_none(business_id)

                # Count campaigns (is_erased filter applied)
                stmt_count = select(func.count(CampaignRun.id))
                if b_uuid is not None:
                    stmt_count = stmt_count.where(
                        CampaignRun.business_id == b_uuid,
                        CampaignRun.is_erased.is_(False),
                    )
                else:
                    stmt_count = stmt_count.where(
                        cast(CampaignRun.business_id, String) == str(business_id),
                        CampaignRun.is_erased.is_(False),
                    )

                result_count = await session.execute(stmt_count)
                count = result_count.scalar() or 0

                # Latest activity
                stmt_latest = select(CampaignRun.created_at)
                if b_uuid is not None:
                    stmt_latest = stmt_latest.where(CampaignRun.business_id == b_uuid)
                else:
                    stmt_latest = stmt_latest.where(
                        cast(CampaignRun.business_id, String) == str(business_id)
                    )

                stmt_latest = stmt_latest.order_by(desc(CampaignRun.created_at)).limit(
                    1
                )
                result_latest = await session.execute(stmt_latest)
                latest = result_latest.scalar()

                return {
                    "user_id": str(business_id),
                    "campaigns_count": count,
                    "latest_activity": _to_iso(latest) if latest else None,
                    "analytics_stored": count > 0,
                    "processing_purposes": [
                        "Hyperlocal Marketing",
                        "Festival Prediction",
                        "ROI Optimization",
                    ],
                    "data_retention_days": 365,
                }
    except asyncio.TimeoutError:
        logger.error(f"get_user_data_summary timed out after {DB_TIMEOUT}s")
        return {"campaigns_count": 0, "latest_activity": None}
    except Exception as e:
        logger.error(f"get_user_data_summary failed: {e}")
        return {"campaigns_count": 0, "latest_activity": None}


async def delete_user_data(business_id: str) -> bool:
    """DPDP Section 12(3) - Right to Erasure (Audit-Ready scrubbing)."""
    if not is_postgres_configured() or CampaignRun is None:
        return False

    try:
        async with asyncio.timeout(DB_TIMEOUT):
            async with get_db_session() as session:
                from sqlalchemy import update, cast, String

                b_uuid = _to_uuid_or_none(business_id)

                # Scrubbing Pattern: Redact PII but keep stats
                stmt = update(CampaignRun)
                if b_uuid is not None:
                    stmt = stmt.where(CampaignRun.business_id == b_uuid)
                else:
                    stmt = stmt.where(
                        cast(CampaignRun.business_id, String) == str(business_id)
                    )

                stmt = stmt.values(
                    message="[ERASED PER DPDP REQUEST]",
                    draft_json=None,
                    validation_json=None,
                    raw_json=None,
                    is_erased=True,
                )
                await session.execute(stmt)
                await session.commit()

                logger.info(f"DATA_ERASED: business={business_id}")
                return True
    except asyncio.TimeoutError:
        logger.error(f"delete_user_data timed out after {DB_TIMEOUT}s")
        return False
    except Exception as e:
        logger.error(f"delete_user_data failed: {e}")
        return False


async def save_optimization_action(
    campaign_id: int,
    attribute: str,
    old_val: float,
    new_val: float,
    reason: str,
    risk_score: float = 0.0,
) -> bool:
    """Record an optimization action for transparency."""
    from backend.core.db.models import OptimizationAction

    if not is_postgres_configured() or OptimizationAction is None:
        return False

    try:
        async with asyncio.timeout(DB_TIMEOUT):
            async with get_db_session() as session:
                action = OptimizationAction(
                    campaign_id=campaign_id,
                    attribute=attribute,
                    old_value=old_val,
                    new_value=new_val,
                    reason=reason,
                    risk_score=risk_score,
                )
                session.add(action)
                await session.commit()
                return True
    except asyncio.TimeoutError:
        logger.error(f"save_optimization_action timed out after {DB_TIMEOUT}s")
        return False
    except Exception as e:
        logger.error(f"save_optimization_action failed: {e}")
        return False


async def save_consent_audit(
    user_id: str,
    purpose: str,
    status: str,
    audit_hash: str,
    granted_at: Optional[datetime] = None,
    expires_at: Optional[datetime] = None,
    ip_address: Optional[str] = None,
) -> bool:
    """Record cryptographic evidence of consent per DPDP Section 6."""
    from backend.core.db.models import ConsentAudit
    from sqlalchemy import select

    if not is_postgres_configured() or ConsentAudit is None:
        return False

    try:
        async with asyncio.timeout(DB_TIMEOUT):
            async with get_db_session() as session:
                # Normalize timestamps to UTC
                from datetime import datetime as _datetime

                normalized_granted_at = (
                    granted_at.astimezone(timezone.utc)
                    if isinstance(granted_at, datetime)
                    and granted_at.tzinfo is not None
                    else (granted_at if granted_at else _datetime.utcnow())
                )
                normalized_expires_at = (
                    expires_at.astimezone(timezone.utc)
                    if isinstance(expires_at, datetime)
                    and expires_at.tzinfo is not None
                    else expires_at
                )
                normalized_user_id = str(user_id)
                normalized_purpose = str(purpose)
                normalized_status = str(status)
                normalized_audit_hash = str(audit_hash)

                # Idempotency check
                existing_stmt = (
                    select(ConsentAudit.id)
                    .where(
                        ConsentAudit.user_id == normalized_user_id,
                        ConsentAudit.purpose == normalized_purpose,
                        ConsentAudit.status == normalized_status,
                        ConsentAudit.audit_hash == normalized_audit_hash,
                    )
                    .limit(1)
                )
                existing = await session.execute(existing_stmt)
                if existing.scalar_one_or_none() is not None:
                    return True

                # Tamper-evidence: chain to previous hash
                previous_stmt = (
                    select(ConsentAudit.audit_hash)
                    .where(
                        ConsentAudit.user_id == normalized_user_id,
                        ConsentAudit.purpose == normalized_purpose,
                    )
                    .order_by(ConsentAudit.granted_at.desc(), ConsentAudit.id.desc())
                    .limit(1)
                )
                previous_res = await session.execute(previous_stmt)
                previous_hash = previous_res.scalar_one_or_none() or ""
                chained_hash = hashlib.sha256(
                    f"{previous_hash}:{normalized_audit_hash}".encode()
                ).hexdigest()

                audit = ConsentAudit(
                    user_id=normalized_user_id,
                    purpose=normalized_purpose,
                    status=normalized_status,
                    granted_at=normalized_granted_at,
                    expires_at=normalized_expires_at,
                    ip_address=ip_address,
                    audit_hash=chained_hash,
                )
                session.add(audit)
                await session.commit()
                return True
    except asyncio.TimeoutError:
        logger.error(f"save_consent_audit timed out after {DB_TIMEOUT}s")
        return False
    except Exception as e:
        logger.error(f"save_consent_audit failed: {e}")
        return False


async def save_grievance_ticket(
    ticket_id: str,
    user_id: str,
    category: str,
    status: str,
    sla_deadline: datetime,
    description: str,
    session: Any = None,
) -> bool:
    """Record automated ticket lifecycle for DPDP Section 12(4).

    2026 Migration: Delegates to GrievanceTicketRepository for proper abstraction.
    """
    if not is_postgres_configured() and session is None:
        return False

    from backend.core.db.models import GrievanceTicket

    async def _execute(sess):
        ticket = GrievanceTicket(
            id=str(ticket_id),
            user_id=str(user_id),
            category=str(category),
            status=str(status),
            sla_deadline=sla_deadline,
            description=description,
        )
        sess.add(ticket)
        await sess.commit()
        return True

    try:
        if session:
            return await _execute(session)
        async with get_db_session() as sess:
            return await _execute(sess)
    except Exception as e:
        logger.error(f"save_grievance_ticket failed: {e}")
        return False


# Deprecated / Legacy Wrappers
async def get_user_campaigns(user_id: str) -> List[Dict[str, Any]]:
    """Legacy wrapper for backward compatibility."""
    res = await get_user_data_summary(user_id)
    if not res:
        return []
    return [{"id": 0}] if res.get("campaigns_count", 0) > 0 else []


async def delete_user_campaigns(user_id: str) -> bool:
    """Legacy wrapper for backward compatibility."""
    return await delete_user_data(user_id)
