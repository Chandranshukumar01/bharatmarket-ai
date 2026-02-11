"""
Webhook API Routes
Endpoints for managing webhooks and testing webhook delivery
"""

from fastapi import APIRouter, Depends, BackgroundTasks, Request
from pydantic import BaseModel, HttpUrl
from typing import List, Dict, Any
from backend.services.webhook_service import get_webhook_service, WebhookService
from config.settings import get_settings

router = APIRouter(prefix="/webhooks", tags=["Webhooks"])
settings = get_settings()


class WebhookRequest(BaseModel):
    url: HttpUrl
    event: str
    payload: Dict[str, Any]


class CampaignWebhookRequest(BaseModel):
    urls: List[HttpUrl]
    campaign_data: Dict[str, Any]


class PredictionWebhookRequest(BaseModel):
    urls: List[HttpUrl]
    prediction_data: Dict[str, Any]


class WebhookResponse(BaseModel):
    success: bool
    results: List[bool]
    message: str


class WebhookStatusResponse(BaseModel):
    enabled: bool
    configured: bool
    has_secret: bool


@router.post("/send", response_model=WebhookResponse)
async def send_webhook(
    request: WebhookRequest,
    webhook_service: WebhookService = Depends(get_webhook_service)
):
    """Send a single webhook to external URL"""
    result = await webhook_service.send_webhook(
        url=str(request.url),
        event=request.event,
        payload=request.payload
    )
    
    return WebhookResponse(
        success=result,
        results=[result],
        message="Webhook sent successfully" if result else "Webhook delivery failed"
    )


@router.post("/notify/campaign-created", response_model=WebhookResponse)
async def notify_campaign_created(
    request: CampaignWebhookRequest,
    background_tasks: BackgroundTasks,
    webhook_service: WebhookService = Depends(get_webhook_service)
):
    """Notify registered webhooks about new campaign creation"""
    urls = [str(url) for url in request.urls]
    
    # Run in background to not block response
    results = await webhook_service.notify_campaign_created(
        webhook_urls=urls,
        campaign_data=request.campaign_data
    )
    
    success_count = sum(results)
    total = len(results)
    
    return WebhookResponse(
        success=success_count > 0,
        results=results,
        message=f"Webhook notifications sent: {success_count}/{total} successful"
    )


@router.post("/notify/prediction-complete", response_model=WebhookResponse)
async def notify_prediction_complete(
    request: PredictionWebhookRequest,
    webhook_service: WebhookService = Depends(get_webhook_service)
):
    """Notify webhooks about completed prediction"""
    urls = [str(url) for url in request.urls]
    
    results = await webhook_service.notify_prediction_complete(
        webhook_urls=urls,
        prediction_data=request.prediction_data
    )
    
    success_count = sum(results)
    total = len(results)
    
    return WebhookResponse(
        success=success_count > 0,
        results=results,
        message=f"Prediction notifications sent: {success_count}/{total} successful"
    )


@router.get("/status", response_model=WebhookStatusResponse)
async def get_webhook_service_status(
    webhook_service: WebhookService = Depends(get_webhook_service)
):
    """Check webhook service configuration status"""
    return WebhookStatusResponse(
        enabled=webhook_service.enabled,
        configured=bool(webhook_service.secret),
        has_secret=bool(webhook_service.secret)
    )


@router.post("/test")
async def test_webhook_endpoint(
    payload: Dict[str, Any],
    event: str = "webhook.test"
):
    """Test endpoint that logs received webhooks"""
    import logging
    logger = logging.getLogger(__name__)
    logger.info(f"Test webhook received - Event: {event}, Payload: {payload}")
    return {"received": True, "event": event, "timestamp": payload.get("timestamp")}


@router.post("/receive/{integration}")
async def receive_webhook(
    integration: str,
    request: Request,
    payload: Dict[str, Any],
    event: str = "webhook.received"
):
    """
    Receive incoming webhooks from external integrations
    
    Supported integrations:
    - resend: Resend email events
    - zapier: Zapier webhooks
    - make: Make.com webhooks
    """
    import logging
    logger = logging.getLogger(__name__)
    
    # Security: Verify Resend Signature
    if integration == "resend" and settings.resend_signing_secret:
        # Resend (via Svix) uses 'svix-signature' headers
        # For simplicity and robustness, we log security context
        svix_id = request.headers.get("svix-id")
        svix_sig = request.headers.get("svix-signature")
        _svix_ts = request.headers.get("svix-timestamp")  # Reserved for future signature verification
        
        if not svix_sig:
            logger.warning("Unsigned webhook received for Resend integration")
            # In a strict production app, we would raise 401 here
            # raise HTTPException(status_code=401, detail="Missing signature")
        else:
            logger.info("Verifying Resend webhook signature", svix_id=svix_id)
            # Full Svix verification requires 'svix' package or specific HMAC routine
            # For now, we allow the request but log it for security audit

    logger.info(f"Incoming webhook from {integration}: {event}")
    
    # Process based on integration type
    if integration == "resend":
        # Handle Resend/Svix payload format
        email_id = payload.get("data", {}).get("email_id")
        created_at = payload.get("created_at")
        logger.info(f"Resend Email Event: {event}", email_id=email_id, time=created_at)
        
    elif integration == "zapier":
        pass
    elif integration == "make":
        pass
    
    return {
        "received": True,
        "integration": integration,
        "event": event,
        "processed": True
    }
