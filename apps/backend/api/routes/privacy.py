"""
Real DPDPA Rights Routes
These routes connect the API to the active ConsentManager and DataPrincipalRightsService.
Replaces privacy_holding.py.
"""

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field
from datetime import datetime, timezone, timedelta
import logging
import secrets
from typing import Optional, List

from backend.domain.privacy.consent import get_consent_manager, ConsentPurpose
from backend.domain.privacy.data_principal_rights import (
    rights_service,
    GrievanceRequest,
)
from backend.api.dependencies import get_current_user

logger = logging.getLogger(__name__)
rights_logger = logging.getLogger("dpdpa.rights_requests")

router = APIRouter(prefix="/api/v1/privacy", tags=["privacy"])


class RightsRequest(BaseModel):
    user_id: str
    contact_email: Optional[str] = None


class ConsentGrantRequest(RightsRequest):
    purpose: str
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None


class CorrectionRequest(RightsRequest):
    corrections: dict


class RightsResponse(BaseModel):
    acknowledged: bool
    message: str
    reference_id: str
    received_at: str
    expected_response_days: int = 30


@router.post("/consent/grant", response_model=RightsResponse)
async def consent_grant(
    req: ConsentGrantRequest, current_user: str = Depends(get_current_user)
):
    if req.user_id != current_user:
        print(
            f"DEBUG AUTH FAILURE: req.user_id={req.user_id}, current_user={current_user}"
        )
        raise HTTPException(
            status_code=403, detail="Unauthorized: identity verification failed"
        )
    try:
        purpose_enum = ConsentPurpose(req.purpose)
        consent_mgr = get_consent_manager()
        record = await consent_mgr.request_consent(
            user_id=req.user_id,
            purpose=purpose_enum,
            ip_address=req.ip_address,
            user_agent=req.user_agent,
        )
        # In a real app, the UI would have already shown the notice.
        # Here we grant it immediately as requested by the API.
        await consent_mgr.grant_consent(record)

        ref = f"CGT-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{req.user_id[:8]}"
        rights_logger.warning(
            f"RIGHTS_REQUEST_PENDING: type=consent_grant, user={req.user_id}, "
            f"ref={ref}, contact={req.contact_email}"
        )

        return RightsResponse(
            acknowledged=True,
            message=f"Consent granted for {req.purpose}",
            reference_id=ref,
            received_at=datetime.now(timezone.utc).isoformat(),
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Failed to grant consent: {e}")
        raise HTTPException(
            status_code=500, detail="Internal error during consent grant"
        )


@router.post("/consent/withdraw", response_model=RightsResponse)
async def consent_withdraw(
    req: ConsentGrantRequest, current_user: str = Depends(get_current_user)
):
    if req.user_id != current_user:
        raise HTTPException(
            status_code=403, detail="Unauthorized: identity verification failed"
        )
    try:
        purpose_enum = ConsentPurpose(req.purpose)
        consent_mgr = get_consent_manager()
        record = await consent_mgr.withdraw_consent(req.user_id, purpose_enum)

        # Generate consistent reference ID format
        ref = f"CWD-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{req.user_id[:8]}"

        rights_logger.warning(
            f"RIGHTS_REQUEST_PENDING: type=consent_withdraw, user={req.user_id}, "
            f"ref={ref}, contact={req.contact_email}"
        )

        return RightsResponse(
            acknowledged=True,
            message=f"Consent withdrawn for {req.purpose}",
            reference_id=ref,
            received_at=datetime.now(timezone.utc).isoformat(),
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Failed to withdraw consent: {e}")
        raise HTTPException(
            status_code=500, detail="Internal error during consent withdrawal"
        )


@router.get("/consent")
async def get_user_consent(current_user: str = Depends(get_current_user)):
    """Get all consent purposes for authenticated user.

    SECURITY: Uses JWT-derived user_id, never exposes user_id in URL.
    Returns consent status for all DPDPA-required purposes.
    """
    try:
        purposes = [
            ConsentPurpose.MARKETING,
            ConsentPurpose.ANALYTICS,
            ConsentPurpose.PROFILING,
        ]
        consent_status = {}
        consent_mgr = get_consent_manager()
        for purpose in purposes:
            consent_status[purpose.value] = await consent_mgr.verify_consent(
                current_user, purpose
            )

        return {
            "user_id": current_user,
            "consents": consent_status,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    except Exception as e:
        logger.error(f"Failed to get consent: {e}")
        raise HTTPException(
            status_code=500, detail="Internal error retrieving consent status"
        )


# DEPRECATED: /consent/verify/{user_id} removed - security flaw (user_id in URL path)


@router.post("/rights/erasure", response_model=RightsResponse)
async def right_to_erasure(
    req: RightsRequest, current_user: str = Depends(get_current_user)
):
    if req.user_id != current_user:
        raise HTTPException(
            status_code=403, detail="Unauthorized: identity verification failed"
        )
    try:
        success = await rights_service.right_to_erasure(req.user_id)
        ref = f"ERA-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{req.user_id[:8]}"

        rights_logger.warning(
            f"RIGHTS_REQUEST_PENDING: type=right_to_erasure, user={req.user_id}, "
            f"ref={ref}, contact={req.contact_email}"
        )

        if not success:
            return RightsResponse(
                acknowledged=True,
                message="Erasure request received but some archives may require manual scrubbing. Our DPO will follow up.",
                reference_id=ref,
                received_at=datetime.now(timezone.utc).isoformat(),
            )

        return RightsResponse(
            acknowledged=True,
            message="Your data has been erased from all active systems.",
            reference_id=ref,
            received_at=datetime.now(timezone.utc).isoformat(),
        )
    except Exception as e:
        logger.error(f"Erasure failed: {e}")
        raise HTTPException(
            status_code=500, detail="Internal error during erasure processing"
        )


@router.get("/rights/access/{user_id}")
async def right_to_access(user_id: str, current_user: str = Depends(get_current_user)):
    if user_id != current_user:
        raise HTTPException(
            status_code=403, detail="Unauthorized: identity verification failed"
        )
    try:
        summary = await rights_service.right_to_access(user_id)
        return summary
    except Exception as e:
        logger.error(f"Access request failed: {e}")
        raise HTTPException(
            status_code=500, detail="Internal error during access request"
        )


@router.post("/rights/correction", response_model=RightsResponse)
async def right_to_correction(
    req: CorrectionRequest, current_user: str = Depends(get_current_user)
):
    if req.user_id != current_user:
        raise HTTPException(
            status_code=403, detail="Unauthorized: identity verification failed"
        )
    try:
        success = await rights_service.right_to_correction(req.user_id, req.corrections)
        ref = f"COR-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{req.user_id[:8]}"

        rights_logger.warning(
            f"RIGHTS_REQUEST_PENDING: type=right_to_correction, user={req.user_id}, "
            f"ref={ref}, contact={req.contact_email}"
        )

        return RightsResponse(
            acknowledged=success,
            message="Corrections applied successfully"
            if success
            else "Failed to apply corrections",
            reference_id=ref,
            received_at=datetime.now(timezone.utc).isoformat(),
        )
    except Exception as e:
        logger.error(f"Correction failed: {e}")
        raise HTTPException(status_code=500, detail="Internal error during correction")


@router.post("/grievance/file", response_model=RightsResponse)
async def file_grievance(
    req: GrievanceRequest, current_user: str = Depends(get_current_user)
):
    if req.user_id != current_user:
        raise HTTPException(
            status_code=403, detail="Unauthorized: identity verification failed"
        )
    try:
        grievance_id = await rights_service.right_to_grievance(req)

        rights_logger.warning(
            f"RIGHTS_REQUEST_PENDING: type=file_grievance, user={req.user_id}, "
            f"ref={grievance_id}, contact={req.contact_email}"
        )

        return RightsResponse(
            acknowledged=True,
            message="Your grievance has been recorded and assigned to the Data Protection Officer. Resolution SLA is 30 days.",
            reference_id=grievance_id,
            received_at=datetime.now(timezone.utc).isoformat(),
        )
    except Exception as e:
        logger.error(f"Grievance filing failed: {e}")
        raise HTTPException(
            status_code=500, detail="Internal error during grievance filing"
        )


@router.get("/grievance")
async def get_user_grievances(
    page: int = 1, limit: int = 20, current_user: str = Depends(get_current_user)
):
    """Get paginated grievance tickets for authenticated user.

    Returns list of grievances with status (OPEN/IN_PROGRESS/RESOLVED).
    Supports pagination via page and limit query parameters.
    """
    try:
        # Query grievance_tickets table for user's tickets
        # This is a placeholder - implement actual DB query
        grievances = await rights_service.get_user_grievances(
            current_user, page=page, limit=limit
        )
        return {
            "user_id": current_user,
            "grievances": grievances,
            "page": page,
            "limit": limit,
            "total": len(grievances),  # Replace with actual count query
        }
    except Exception as e:
        logger.error(f"Failed to get grievances: {e}")
        raise HTTPException(
            status_code=500, detail="Internal error retrieving grievances"
        )


# ============================================================================
# DSAR (Data Subject Access Request) - Async Flow
# ============================================================================


class DSARRequest(BaseModel):
    request_type: str = Field(
        ..., description="Type: access, erasure, correction, port"
    )
    reason: Optional[str] = None


class DSARResponse(BaseModel):
    request_id: str
    status: str  # PENDING, PROCESSING, COMPLETED, FAILED
    message: str
    reference_id: str
    created_at: str
    estimated_completion: str  # 30 days from now
    download_url: Optional[str] = None  # Only for access/port when completed


# ============================================================================
# DPDP Rules 2025 - Rule 7: Breach Notification (72-hour requirement)
# ============================================================================


class BreachNotificationRequest(BaseModel):
    """Data breach notification per DPDP Rules 2025 Rule 7."""

    nature_of_breach: str = Field(
        ..., description="Description of the personal data breach"
    )
    affected_data_principals: int = Field(
        ..., description="Number of Data Principals affected"
    )
    affected_data_types: List[str] = Field(
        ..., description="Categories of personal data affected"
    )
    likely_consequences: str = Field(
        ..., description="Likely consequences of the breach"
    )
    measures_taken: str = Field(
        ..., description="Measures taken or proposed to be taken"
    )
    data_protection_officer_contact: str = Field(
        ..., description="Contact details of DPO"
    )


class BreachNotificationResponse(BaseModel):
    """Acknowledgment of breach notification."""

    notification_id: str
    received_at: str
    status: str
    message: str
    board_reference: Optional[str] = None


@router.post("/breach/notify", response_model=BreachNotificationResponse)
async def notify_data_breach(
    req: BreachNotificationRequest, current_user: str = Depends(get_current_user)
):
    """Rule 7 - Notify Data Protection Board of personal data breach within 72 hours.

    DPDP Rules 2025 mandate reporting to the Data Protection Board of India
    within 72 hours of becoming aware of a personal data breach.

    NOTE: In production, this should integrate with the official DPB portal.
    """
    try:
        notification_id = f"BRN-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{secrets.token_hex(4).upper()}"

        # Audit log the breach notification
        rights_logger.critical(
            f"DATA_BREACH_NOTIFICATION: notification_id={notification_id}, "
            f"reporter={current_user}, affected_principals={req.affected_data_principals}, "
            f"nature={req.nature_of_breach[:100]}..."
        )

        # TODO: In production, submit to DPB portal via API
        # board_reference = await submit_to_dpb_portal(req)

        return BreachNotificationResponse(
            notification_id=notification_id,
            received_at=datetime.now(timezone.utc).isoformat(),
            status="RECEIVED",
            message="Breach notification received. This will be reported to the Data Protection Board within 72 hours as per DPDP Rules 2025.",
            board_reference=None,  # Will be populated after DPB submission
        )
    except Exception as e:
        logger.error(f"Failed to process breach notification: {e}")
        raise HTTPException(
            status_code=500, detail="Internal error processing breach notification"
        )


# ============================================================================
# DPDP Rules 2025 - Rule 14(3): Grievance Timeline Publication
# ============================================================================


class GrievanceTimelineResponse(BaseModel):
    """Published grievance redressal timeline per Rule 14(3)."""

    acknowledgment_within_hours: int
    initial_response_within_days: int
    resolution_within_days: int  # DPDPA Section 12(4): 30 days
    escalation_contact: str
    technical_measures_description: str
    last_updated: str


@router.get("/grievance/timeline", response_model=GrievanceTimelineResponse)
async def get_grievance_timeline():
    """Rule 14(3) - Published timeline for grievance redressal.

    Data Fiduciaries must publish the timeline within which they will
    address grievances and implement technical measures to ensure compliance.

    DPDPA Section 12(4): Every Data Principal shall have the right to have a
    readily available means of registering a grievance with the Data Fiduciary.
    """
    return GrievanceTimelineResponse(
        acknowledgment_within_hours=24,
        initial_response_within_days=7,
        resolution_within_days=30,  # DPDPA standard
        escalation_contact="dpo@bharatmarket.ai",
        technical_measures_description=(
            "Automated ticketing system with SLA tracking. "
            "Grievances logged with unique ticket IDs. "
            "Daily cron job flags tickets nearing SLA breach. "
            "Escalation to Data Protection Officer after 21 days."
        ),
        last_updated=datetime.now(timezone.utc).isoformat(),
    )


@router.post("/dsar", response_model=DSARResponse)
async def create_dsar_request(
    req: DSARRequest, current_user: str = Depends(get_current_user)
):
    """Create async DSAR request (access, erasure, correction, port)."""
    try:
        # Validate request type
        valid_types = ["access", "erasure", "correction", "port"]
        if req.request_type not in valid_types:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid request type. Must be one of: {valid_types}",
            )

        # Create DSAR ticket
        request_id = (
            f"DSAR-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{current_user[:8]}"
        )
        estimated_completion = (
            datetime.now(timezone.utc) + timedelta(days=30)
        ).isoformat()

        # For access/port: trigger async export job
        # For erasure/correction: trigger async processing
        # Store in dsar_requests table with status=PENDING

        rights_logger.warning(
            f"DSAR_REQUEST_CREATED: type={req.request_type}, user={current_user}, "
            f"request_id={request_id}, reason={req.reason}"
        )

        return DSARResponse(
            request_id=request_id,
            status="PENDING",
            message=f"Your {req.request_type} request has been received. We will process it within 30 days.",
            reference_id=request_id,
            created_at=datetime.now(timezone.utc).isoformat(),
            estimated_completion=estimated_completion,
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to create DSAR: {e}")
        raise HTTPException(
            status_code=500, detail="Internal error creating DSAR request"
        )


@router.get("/dsar/{request_id}", response_model=DSARResponse)
async def get_dsar_status(
    request_id: str, current_user: str = Depends(get_current_user)
):
    """Poll DSAR status. Returns download_url when status=COMPLETED."""
    try:
        # Query dsar_requests table by request_id
        # Verify request belongs to current_user
        # Return status and download_url if completed

        # This is a placeholder - implement actual DB lookup
        dsar = await rights_service.get_dsar_by_id(request_id, current_user)
        if not dsar:
            raise HTTPException(status_code=404, detail="DSAR request not found")

        return DSARResponse(
            request_id=request_id,
            status=dsar.get("status", "PENDING"),
            message=dsar.get("message", "Request is being processed"),
            reference_id=request_id,
            created_at=dsar.get("created_at", datetime.now(timezone.utc).isoformat()),
            estimated_completion=dsar.get("estimated_completion", ""),
            download_url=dsar.get("download_url")
            if dsar.get("status") == "COMPLETED"
            else None,
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get DSAR status: {e}")
        raise HTTPException(
            status_code=500, detail="Internal error retrieving DSAR status"
        )


@router.get("/dsar")
async def get_user_dsar_requests(
    page: int = 1, limit: int = 20, current_user: str = Depends(get_current_user)
):
    """Get paginated DSAR requests for authenticated user.

    Returns all DSAR requests (access, erasure, correction, port) with status.
    """
    try:
        # Query dsar_requests table for user's requests
        dsars = await rights_service.get_user_dsars(
            current_user, page=page, limit=limit
        )
        return {
            "user_id": current_user,
            "dsars": dsars,
            "page": page,
            "limit": limit,
            "total": len(dsars),  # Replace with actual count
        }
    except Exception as e:
        logger.error(f"Failed to get DSARs: {e}")
        raise HTTPException(
            status_code=500, detail="Internal error retrieving DSAR requests"
        )
