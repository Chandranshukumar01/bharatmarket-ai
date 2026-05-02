"""Email API Routes
Endpoints for sending email notifications.
"""

from fastapi import APIRouter, Depends, HTTPException, status, Request
from pydantic import BaseModel, EmailStr
from slowapi import Limiter
from slowapi.util import get_remote_address

from backend.domain.communication.email import EmailService, get_email_service

router = APIRouter(prefix="/emails", tags=["Emails"])
limiter = Limiter(key_func=get_remote_address)


class SendCampaignEmailRequest(BaseModel):
    to_email: EmailStr
    user_name: str
    campaign_data: dict


class SendWeeklyReportRequest(BaseModel):
    to_email: EmailStr
    user_name: str
    stats: dict


class EmailResponse(BaseModel):
    success: bool
    message: str


@router.post("/campaign-generated", response_model=EmailResponse)
@limiter.limit("10/minute")
async def send_campaign_generated_email(
    request: Request,
    email_request: SendCampaignEmailRequest,
    email_service: EmailService = Depends(get_email_service),
):
    """Send campaign generation confirmation email."""
    result = await email_service.send_campaign_generated(
        to_email=email_request.to_email,
        user_name=email_request.user_name,
        campaign_data=email_request.campaign_data,
    )

    if result:
        return EmailResponse(success=True, message="Campaign email sent successfully")
    else:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Email service unavailable or disabled",
        )


@router.post("/weekly-report", response_model=EmailResponse)
@limiter.limit("5/minute")
async def send_weekly_report_email(
    request: Request,
    email_request: SendWeeklyReportRequest,
    email_service: EmailService = Depends(get_email_service),
):
    """Send weekly campaign performance report."""
    result = await email_service.send_weekly_report(
        to_email=email_request.to_email,
        user_name=email_request.user_name,
        stats=email_request.stats,
    )

    if result:
        return EmailResponse(success=True, message="Weekly report sent successfully")
    else:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Email service unavailable or disabled",
        )


@router.get("/status")
async def get_email_service_status(
    email_service: EmailService = Depends(get_email_service),
):
    """Check email service configuration status."""
    return {
        "enabled": email_service.enabled,
        "configured": bool(email_service.api_key),
        "from_email": email_service.from_email if email_service.enabled else None,
    }
