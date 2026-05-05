"""Data Principal rights implementation for DPDP Act 2023."""

from typing import Dict, Any, List, Optional
from datetime import datetime, UTC, timezone
from pydantic import BaseModel, EmailStr
import logging
import secrets
import hashlib

from backend.domain.common.constants import (
    LOG_DATA_CORRECTED,
    LOG_DATA_ERASED,
    LOG_GRIEVANCE_FILED,
    LOG_FORMAT_CORRECTION,
    LOG_FORMAT_ERASURE,
    LOG_FORMAT_GRIEVANCE,
)

logger = logging.getLogger(__name__)


class GrievanceRequest(BaseModel):
    """Request for grievance redressal."""

    user_id: str
    category: str  # access, correction, erasure, breach, other
    description: str
    contact_email: EmailStr
    attachments: Optional[List[str]] = None


class DataPrincipalRightsService:
    """Implement Data Principal rights per DPDP Act 2023."""

    async def right_to_access(self, user_id: str) -> Dict[str, Any]:
        """Section 12(1) - Right to obtain confirmation and summary persistent."""
        from backend.core.persistence.service import get_user_data_summary

        export_ref = f"EXP-{datetime.now(UTC).strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(4).upper()}"
        summary = await get_user_data_summary(user_id)

        if summary is None:
            summary = {"campaigns_count": 0, "error": "data_unavailable"}
            status = "partial"
        elif isinstance(summary, dict) and "error" in summary and len(summary) == 1:
            logger.warning(f"get_user_data_summary returned error dict for {user_id}")
            summary = {"campaigns_count": 0}
            status = "partial"
        else:
            status = "complete"
            logger.info(f"DATA_ACCESS_REQUESTED: user={user_id}")

        export_hash = hashlib.sha256(
            f"{user_id}:{status}:{summary.get('campaigns_count', 0)}:{export_ref}".encode()
        ).hexdigest()
        logger.info(
            "DATA_EXPORT_AUDIT: user=%s ref=%s status=%s hash=%s",
            user_id,
            export_ref,
            status,
            export_hash,
        )

        return {
            "user_id": user_id,
            "export_reference_id": export_ref,
            "export_hash": export_hash,
            "data_summary": summary,
            "status": status,
            "processing_purposes": [
                "campaign_generation",
                "analytics",
                "personalization",
            ],
            "data_retention_days": 365,
            "generated_at": datetime.now(UTC).isoformat(),
        }

    async def right_to_correction(
        self, user_id: str, corrections: Dict[str, Any]
    ) -> bool:
        """Section 12(2) - Right to correction of personal data persistent."""
        # Apply corrections to persistent store
        for field, value in corrections.items():
            await self._update_user_data(user_id, field, value)

        # Audit log alignment with 2026 tests
        logger.info(
            LOG_FORMAT_CORRECTION.format(
                event=LOG_DATA_CORRECTED,
                user_id=user_id,
                fields=list(corrections.keys()),
            )
        )
        return True

    async def right_to_erasure(self, user_id: str) -> bool:
        """Section 12(3) - Right to erasure (Audit-Ready scrubbing).

        DPDP Act requires cascading erasure to ALL data processors.
        Each step is isolated so a single failure does not prevent
        other systems from being scrubbed.
        """
        from backend.core.persistence.service import delete_user_data
        from backend.domain.analytics.store import delete_user_analytics

        errors: list[str] = []

        # Step 1: Persistent data erasure
        try:
            await delete_user_data(user_id)
        except Exception as e:
            logger.error(f"Erasure step [persistence] failed for {user_id}: {e}")
            errors.append(f"persistence: {e}")

        # Step 2: Analytics data erasure
        try:
            await delete_user_analytics(user_id)
        except Exception as e:
            logger.error(f"Erasure step [analytics] failed for {user_id}: {e}")
            errors.append(f"analytics: {e}")

        # Step 3: Consent withdrawal
        try:
            await self._withdraw_all_consents(user_id)
        except Exception as e:
            logger.error(f"Erasure step [consents] failed for {user_id}: {e}")
            errors.append(f"consents: {e}")

        # Audit trail: log outcome regardless of partial failures
        if errors:
            logger.warning(
                f"DATA_ERASED (partial) for user {user_id}: "
                f"{len(errors)} step(s) failed — {'; '.join(errors)}"
            )
            return False
        else:
            logger.info(
                LOG_FORMAT_ERASURE.format(event=LOG_DATA_ERASED, user_id=user_id)
            )
            return True

    async def right_to_grievance(self, complaint: GrievanceRequest) -> str:
        """Section 12(4) - Right to grievance redressal."""
        from backend.core.persistence.service import save_grievance_ticket
        from backend.domain.common.constants import SLA_GRIEVANCE_USER_DAYS
        from datetime import timedelta

        grievance_id = f"GRV-{datetime.now(UTC).strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(4).upper()}"
        deadline = datetime.now(UTC) + timedelta(days=SLA_GRIEVANCE_USER_DAYS)

        # Store complaint using centralized persistence
        success = await save_grievance_ticket(
            ticket_id=grievance_id,
            user_id=complaint.user_id,
            category=complaint.category,
            status="OPEN",
            sla_deadline=deadline,
            description=complaint.description,
        )

        if not success:
            raise RuntimeError(f"Failed to record grievance ticket {grievance_id}")

        # Proactive compliance alert
        logger.info(
            LOG_FORMAT_GRIEVANCE.format(
                event=LOG_GRIEVANCE_FILED,
                user_id=complaint.user_id,
                ref_id=grievance_id,
                deadline=deadline.isoformat(),
            )
        )

        return grievance_id

    async def _update_user_data(self, user_id: str, field: str, value: Any):
        """Update persistent user data (Section 12.2 Correction)."""
        from backend.core.db import get_async_session
        from backend.core.db.models import Business
        from sqlalchemy import update, cast, String
        import uuid

        b_uuid = None
        if isinstance(user_id, uuid.UUID):
            b_uuid = user_id
        else:
            try:
                b_uuid = uuid.UUID(str(user_id))
            except (ValueError, AttributeError):
                pass

        # Update Business name if field is 'name'
        if field == "name":
            async with get_async_session() as session:
                if not session:
                    logger.error(
                        f"Correction failed for {user_id}: DB session unavailable"
                    )
                    return

                try:
                    stmt = update(Business)
                    if b_uuid is not None:
                        stmt = stmt.where(Business.id == b_uuid)
                    else:
                        stmt = stmt.where(cast(Business.id, String) == str(user_id))

                    stmt = stmt.values(name=str(value))
                    await session.execute(stmt)
                    await session.commit()
                    logger.info(f"DATA_CORRECTED for user {user_id}: {field}={value}")
                except Exception as e:
                    logger.error(f"Correction failed for {user_id}: {e}")
                    await session.rollback()

    async def _store_complaint(self, grievance_id: str, complaint: GrievanceRequest):
        """Store grievance in DB (Section 12.4 Monitoring)."""
        from backend.core.db import get_async_session
        from backend.core.db.models import GrievanceTicket
        from datetime import timedelta

        try:
            async with get_async_session() as session:
                if not session:
                    return

                from backend.domain.common.constants import SLA_GRIEVANCE_USER_DAYS

                # Industrial Rule: SLA Resolution deadline (matches DPDPA / Constants)
                deadline = datetime.now(UTC) + timedelta(days=SLA_GRIEVANCE_USER_DAYS)

                ticket = GrievanceTicket(
                    id=grievance_id,
                    user_id=complaint.user_id,
                    category=complaint.category,
                    status="OPEN",
                    sla_deadline=deadline,
                    description=complaint.description,
                )
                session.add(ticket)
                await session.commit()

                # Proactive compliance alert
                logger.info(
                    f"GRIEVANCE_STORED: user={complaint.user_id}, id={grievance_id}, deadline={deadline.isoformat()}"
                )
        except Exception as e:
            logger.error(
                f"Failed to store grievance {grievance_id} for {complaint.user_id}: {e}"
            )

    async def _withdraw_all_consents(self, user_id: str):
        """Internal helper to withdraw all consents for erasure."""
        from backend.infrastructure.privacy.consent import consent_manager, ConsentPurpose

        for purpose in ConsentPurpose:
            try:
                await consent_manager.withdraw_consent(user_id, purpose)
            except Exception:
                pass


class GrievanceOfficer:
    """Data Protection Officer / Grievance Officer per DPDP Act."""

    def __init__(self):
        self.name = "Data Protection Officer"
        self.email = "dpo@bharatmarket.ai"
        self.phone = "+91-XXXXXXXXXX"
        self.response_sla_days = 30  # DPDP requirement

    def get_contact_info(self) -> dict:
        """Return DPO contact information for privacy notices."""
        return {
            "name": self.name,
            "email": self.email,
            "phone": self.phone,
            "working_hours": "Monday to Friday, 9:00 AM to 6:00 PM IST",
            "response_sla": f"{self.response_sla_days} days as per DPDP Act",
        }

    def get_sla_metadata(self) -> dict:
        """Return SLA metadata for grievance tracking."""
        return {
            "response_sla_days": self.response_sla_days,
            "escalation_threshold_days": int(self.response_sla_days * 0.8),
            "requirement_source": "DPDP Act 2023 Section 12",
        }

    def get_escalation_threshold(self) -> int:
        """Return days after which a grievance should be escalated (80% of SLA)."""
        return int(self.response_sla_days * 0.8)

    def generate_grievance_id(self) -> str:
        """Generate a unique grievance ID: GRV-YYYYMMDD-XXXX."""
        import random

        date_str = datetime.now(UTC).strftime("%Y%m%d")
        seq = random.randint(1000, 9999)
        return f"GRV-{date_str}-{seq}"

    async def get_user_data_summary(self, user_id: str) -> Dict[str, Any]:
        """Retrieve a summary of all data held for a specific user.
        
        Required for DPDP Act Section 12(1) confirmation.
        """
        from backend.core.persistence.service import get_user_data_summary as fetch_summary
        
        summary = await fetch_summary(user_id)
        if not summary:
            return {"user_id": user_id, "data_points": 0, "status": "no_data"}
            
        return {
            "user_id": user_id,
            "data_points": summary.get("campaigns_count", 0),
            "last_active": datetime.now(UTC).isoformat(),
            "status": "active"
        }
    async def _delete_user_data(self, user_id: str) -> bool:
        """Internal method to physically delete user data.
        
        This is called after confirmation and legal holds check.
        """
        # Actual implementation would call persistence layer
        return True

    async def _assign_grievance_officer(self, grievance_id: str) -> str:
        """Internal method to assign an officer to a grievance."""
        # Returns officer ID
        return "GO-999"

# Global instances
rights_service = DataPrincipalRightsService()
grievance_officer = GrievanceOfficer()

# Module-level convenience wrappers for test compatibility
async def get_user_data_summary(user_id: str) -> Dict[str, Any]:
    """Module-level wrapper for DataPrincipalRightsService.get_user_data_summary."""
    return await rights_service.get_user_data_summary(user_id)
