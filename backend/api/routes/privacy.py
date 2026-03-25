"""
Real DPDPA Rights Routes
These routes connect the API to the active ConsentManager and DataPrincipalRightsService.
Replaces privacy_holding.py.
"""
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field
from datetime import datetime, timezone
import logging
from typing import Optional

from backend.services.consent_manager import consent_manager, ConsentPurpose
from backend.services.data_principal_rights import rights_service, GrievanceRequest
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

class RightsResponse(BaseModel):
    acknowledged: bool
    message: str
    reference_id: str
    received_at: str
    expected_response_days: int = 30

@router.post("/consent/grant", response_model=RightsResponse)
async def consent_grant(req: ConsentGrantRequest, current_user: str = Depends(get_current_user)):
    if req.user_id != current_user:
        raise HTTPException(status_code=403, detail="Unauthorized: identity verification failed")
    try:
        purpose_enum = ConsentPurpose(req.purpose)
        record = await consent_manager.request_consent(
            user_id=req.user_id,
            purpose=purpose_enum,
            ip_address=req.ip_address,
            user_agent=req.user_agent
        )
        # In a real app, the UI would have already shown the notice.
        # Here we grant it immediately as requested by the API.
        await consent_manager.grant_consent(record)
        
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
        raise HTTPException(status_code=500, detail="Internal error during consent grant")

@router.post("/consent/withdraw", response_model=RightsResponse)
async def consent_withdraw(req: ConsentGrantRequest, current_user: str = Depends(get_current_user)):
    if req.user_id != current_user:
        raise HTTPException(status_code=403, detail="Unauthorized: identity verification failed")
    try:
        purpose_enum = ConsentPurpose(req.purpose)
        record = await consent_manager.withdraw_consent(req.user_id, purpose_enum)
        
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
        raise HTTPException(status_code=500, detail="Internal error during consent withdrawal")

@router.get("/consent/verify/{user_id}")
async def consent_verify(user_id: str, purpose: str, current_user: str = Depends(get_current_user)):
    if user_id != current_user:
        raise HTTPException(status_code=403, detail="Unauthorized: identity verification failed")
    try:
        purpose_enum = ConsentPurpose(purpose)
        is_granted = await consent_manager.verify_consent(user_id, purpose_enum)
        return {
            "user_id": user_id,
            "purpose": purpose,
            "is_granted": is_granted,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/rights/erasure", response_model=RightsResponse)
async def right_to_erasure(req: RightsRequest, current_user: str = Depends(get_current_user)):
    if req.user_id != current_user:
        raise HTTPException(status_code=403, detail="Unauthorized: identity verification failed")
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
        raise HTTPException(status_code=500, detail="Internal error during erasure processing")

@router.get("/rights/access/{user_id}")
async def right_to_access(user_id: str, current_user: str = Depends(get_current_user)):
    if user_id != current_user:
        raise HTTPException(status_code=403, detail="Unauthorized: identity verification failed")
    try:
        summary = await rights_service.right_to_access(user_id)
        return summary
    except Exception as e:
        logger.error(f"Access request failed: {e}")
        raise HTTPException(status_code=500, detail="Internal error during access request")

@router.post("/rights/correction", response_model=RightsResponse)
async def right_to_correction(req: RightsRequest, corrections: dict, current_user: str = Depends(get_current_user)):
    if req.user_id != current_user:
        raise HTTPException(status_code=403, detail="Unauthorized: identity verification failed")
    try:
        success = await rights_service.right_to_correction(req.user_id, corrections)
        ref = f"COR-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{req.user_id[:8]}"
        
        rights_logger.warning(
            f"RIGHTS_REQUEST_PENDING: type=right_to_correction, user={req.user_id}, "
            f"ref={ref}, contact={req.contact_email}"
        )
        
        return RightsResponse(
            acknowledged=success,
            message="Corrections applied successfully" if success else "Failed to apply corrections",
            reference_id=ref,
            received_at=datetime.now(timezone.utc).isoformat(),
        )
    except Exception as e:
        logger.error(f"Correction failed: {e}")
        raise HTTPException(status_code=500, detail="Internal error during correction")

@router.post("/grievance/file", response_model=RightsResponse)
async def file_grievance(req: GrievanceRequest, current_user: str = Depends(get_current_user)):
    if req.user_id != current_user:
        raise HTTPException(status_code=403, detail="Unauthorized: identity verification failed")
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
        raise HTTPException(status_code=500, detail="Internal error during grievance filing")
