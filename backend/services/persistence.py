from __future__ import annotations

import asyncio
import functools
import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
import hashlib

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
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            # No running loop - create a new one for this context
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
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
        from backend.services.db_models import (
            CampaignRun, CampaignOutcome, PromptTestResult, PredictionRun, 
            ForecastPrediction, ForecastActual, ConsentAudit, GrievanceTicket, 
            OptimizationAction
        )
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
        except Exception as e:
            logging.getLogger(__name__).error(f"Error in save_campaign_run: {e}")
            try:
                await session.rollback()
            except Exception as rollback_err:
                logging.getLogger(__name__).warning(f"Rollback failed: {rollback_err}")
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
                pass
            return None


async def list_campaign_runs(
    *,
    limit: int = 50,
    offset: int = 0,
    city: Optional[str] = None,
    business_type: Optional[str] = None,
    business_id: Optional[Any] = None,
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

            result = await session.execute(stmt)
            rows = result.scalars().all()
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
        except Exception as e:
            import traceback
            traceback.print_exc()
            return []


async def save_optimization_run(
    campaign_id: int,
    optimization_data: Dict[str, Any]
) -> Optional[int]:
    """Save optimization run results to database.
    
    Args:
        campaign_id: ID of the campaign that was optimized
        optimization_data: Optimization result data including status, recommendations, etc.
        
    Returns:
        ID of the saved optimization run record, or None if failed
    """
    from backend.services.db_models import OptimizationRun
    
    if not is_postgres_configured() or OptimizationRun is None:
        logger = logging.getLogger(__name__)
        logger.info(f"Optimization run stub for campaign {campaign_id}: {optimization_data.get('status', 'unknown')}")
        return 1  # Return dummy ID for non-DB mode
    
    async with get_async_session() as session:
        if session is None:
            return None
        
        try:
            run = OptimizationRun(
                campaign_id=campaign_id,
                status=optimization_data.get('status', 'completed'),
                recommendations=optimization_data.get('recommendations', {}),
                metrics_before=optimization_data.get('metrics_before', {}),
                metrics_after=optimization_data.get('metrics_after', {}),
                confidence_score=optimization_data.get('confidence_score', 0.0),
                raw_data=optimization_data
            )
            session.add(run)
            await session.commit()
            await session.refresh(run)
            return int(run.id)
        except Exception as e:
            logging.getLogger(__name__).error(f"save_optimization_run failed: {e}")
            await session.rollback()
            return None


# Industrial Phase 6: "BHARAT-Audit" Implementation
import uuid

def _to_uuid_or_none(value: str | None) -> uuid.UUID | None:
    """
    Safely convert string to UUID. Returns None if invalid.
    Accepts: UUID strings, plain strings (for non-UUID user IDs per D2 decision).
    """
    if value is None:
        return None
    if isinstance(value, uuid.UUID):
        return value
    try:
        return uuid.UUID(str(value))
    except (ValueError, AttributeError):
        return None


async def get_user_data_summary(business_id: str) -> Dict[str, Any]:
    """Implement DPDP Section 12(1) - Right to obtain summary of personal data."""
    if not is_postgres_configured() or CampaignRun is None:
        return {"campaigns_count": 0, "latest_activity": None}

    async with get_async_session() as session:
        if session is None:
            return {"campaigns_count": 0, "latest_activity": None}

        try:
            from sqlalchemy import desc, func, select, cast, String

            b_uuid = _to_uuid_or_none(business_id)
            
            # Count campaigns (is_erased filter applied for Step 2c)
            stmt_count = select(func.count(CampaignRun.id))
            if b_uuid is not None:
                stmt_count = stmt_count.where(CampaignRun.business_id == b_uuid, CampaignRun.is_erased.is_(False))
            else:
                stmt_count = stmt_count.where(cast(CampaignRun.business_id, String) == str(business_id), CampaignRun.is_erased.is_(False))
                
            result_count = await session.execute(stmt_count)
            count = result_count.scalar() or 0

            # Latest activity
            stmt_latest = select(CampaignRun.created_at)
            if b_uuid is not None:
                stmt_latest = stmt_latest.where(CampaignRun.business_id == b_uuid)
            else:
                stmt_latest = stmt_latest.where(cast(CampaignRun.business_id, String) == str(business_id))
            
            stmt_latest = stmt_latest.order_by(desc(CampaignRun.created_at)).limit(1)
            result_latest = await session.execute(stmt_latest)
            latest = result_latest.scalar()

            return {
                "user_id": str(business_id),
                "campaigns_count": count,
                "latest_activity": _to_iso(latest) if latest else None,
                "analytics_stored": count > 0,  # Industrial heuristic: if campaigns exist, analytics exist
                "processing_purposes": ["Hyperlocal Marketing", "Festival Prediction", "ROI Optimization"],
                "data_retention_days": 365
            }
        except Exception as e:
            logging.getLogger(__name__).error(f"get_user_data_summary failed: {e}")
            return None


async def delete_user_data(business_id: str) -> bool:
    """Implement DPDP Section 12(3) - Right to Erasure (Audit-Ready scrubbing)."""
    if not is_postgres_configured() or CampaignRun is None:
        return False

    async with get_async_session() as session:
        if session is None:
            return False

        try:
            from sqlalchemy import update, cast, String

            b_uuid = _to_uuid_or_none(business_id)

            # Scrubbing Pattern: Redact PII but keep stats for industrial audit
            stmt = update(CampaignRun)
            if b_uuid is not None:
                stmt = stmt.where(CampaignRun.business_id == b_uuid)
            else:
                stmt = stmt.where(cast(CampaignRun.business_id, String) == str(business_id))
                
            stmt = stmt.values(
                    message="[ERASED PER DPDP REQUEST]",
                    draft_json=None,
                    validation_json=None,
                    raw_json=None,
                    is_erased=True
                )
            await session.execute(stmt)
            await session.commit()
            
            logging.getLogger(__name__).info(f"DATA_ERASED: business={business_id}")
            return True
        except Exception as e:
            logging.getLogger(__name__).error(f"delete_user_data failed: {e}")
            await session.rollback()
            return False


async def save_optimization_action(
    campaign_id: int,
    attribute: str,
    old_val: float,
    new_val: float,
    reason: str,
    risk_score: float = 0.0
) -> bool:
    """Record an industrial-grade optimization action for transparency."""
    from backend.services.db_models import OptimizationAction
    
    if not is_postgres_configured() or OptimizationAction is None:
        return False

    async with get_async_session() as session:
        if session is None:
            return False

        try:
            action = OptimizationAction(
                campaign_id=campaign_id,
                attribute=attribute,
                old_value=old_val,
                new_value=new_val,
                reason=reason,
                risk_score=risk_score
            )
            session.add(action)
            await session.commit()
            return True
        except Exception as e:
            logging.getLogger(__name__).error(f"save_optimization_action failed: {e}")
            await session.rollback()
            return False


async def save_consent_audit(
    user_id: str,
    purpose: str,
    status: str,
    audit_hash: str,
    granted_at: Optional[datetime] = None,
    expires_at: Optional[datetime] = None,
    ip_address: Optional[str] = None
) -> bool:
    """Record a cryptographic evidence of consent per DPDP Section 6."""
    from backend.services.db_models import ConsentAudit
    from sqlalchemy import select
    
    if not is_postgres_configured() or ConsentAudit is None:
        return False

    async with get_async_session() as session:
        if session is None:
            return False

        try:
            # Normalize timestamps to UTC for reliable audit chronology.
            normalized_granted_at = (
                granted_at.astimezone(timezone.utc)
                if isinstance(granted_at, datetime) and granted_at.tzinfo is not None
                else granted_at
            )
            normalized_expires_at = (
                expires_at.astimezone(timezone.utc)
                if isinstance(expires_at, datetime) and expires_at.tzinfo is not None
                else expires_at
            )
            normalized_user_id = str(user_id)
            normalized_purpose = str(purpose)
            normalized_status = str(status)
            normalized_audit_hash = str(audit_hash)

            # Idempotency: duplicate retries for the same cryptographic evidence should be no-op.
            existing_stmt = select(ConsentAudit.id).where(
                ConsentAudit.user_id == normalized_user_id,
                ConsentAudit.purpose == normalized_purpose,
                ConsentAudit.status == normalized_status,
                ConsentAudit.audit_hash == normalized_audit_hash,
            ).limit(1)
            existing = await session.execute(existing_stmt)
            if existing.scalar_one_or_none() is not None:
                return True

            # Tamper-evidence: chain each record to the previous audit hash for the same user/purpose.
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
                audit_hash=chained_hash
            )
            session.add(audit)
            await session.commit()
            return True
        except Exception as e:
            logging.getLogger(__name__).error(f"save_consent_audit failed: {e}")
            await session.rollback()
            return False


async def save_grievance_ticket(
    ticket_id: str,
    user_id: str,
    category: str,
    status: str,
    sla_deadline: datetime,
    description: str
) -> bool:
    """Record an automated ticket lifecycle for DPDP Section 12(4)."""
    from backend.services.db_models import GrievanceTicket
    from sqlalchemy import select
    
    if not is_postgres_configured() or GrievanceTicket is None:
        return False

    async with get_async_session() as session:
        if session is None:
            return False

        try:
            normalized_ticket_id = str(ticket_id)
            normalized_user_id = str(user_id)
            normalized_category = str(category)
            normalized_status = str(status)

            # Idempotency: if exact same ticket payload already exists, treat as success.
            existing_stmt = select(GrievanceTicket).where(
                GrievanceTicket.id == normalized_ticket_id
            ).limit(1)
            existing_res = await session.execute(existing_stmt)
            existing_ticket = existing_res.scalar_one_or_none()
            if existing_ticket is not None:
                same_payload = (
                    existing_ticket.user_id == normalized_user_id
                    and existing_ticket.category == normalized_category
                    and existing_ticket.status == normalized_status
                    and existing_ticket.sla_deadline == sla_deadline
                    and existing_ticket.description == description
                )
                if same_payload:
                    return True
                logging.getLogger(__name__).warning(
                    "save_grievance_ticket idempotency conflict for ticket_id=%s",
                    normalized_ticket_id,
                )
                return False

            ticket = GrievanceTicket(
                id=normalized_ticket_id,
                user_id=normalized_user_id,
                category=normalized_category,
                status=normalized_status,
                sla_deadline=sla_deadline,
                description=description
            )
            session.add(ticket)
            await session.commit()
            return True
        except Exception as e:
            logging.getLogger(__name__).error(f"save_grievance_ticket failed: {e}")
            await session.rollback()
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
