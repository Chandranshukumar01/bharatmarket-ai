"""Webhook API Routes
Endpoints for managing webhooks and testing webhook delivery.
"""

from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, HttpUrl

from backend.services.webhook_service import WebhookService, get_webhook_service
from config.settings import get_settings

router = APIRouter(tags=["Webhooks"])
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
    webhook_service: WebhookService = Depends(get_webhook_service),
):
    """Send a single webhook to external URL."""
    result = await webhook_service.send_webhook(
        url=str(request.url), event=request.event, payload=request.payload
    )

    return WebhookResponse(
        success=result,
        results=[result],
        message="Webhook sent successfully" if result else "Webhook delivery failed",
    )


@router.post("/notify/campaign-created", response_model=WebhookResponse)
async def notify_campaign_created(
    request: CampaignWebhookRequest,
    webhook_service: WebhookService = Depends(get_webhook_service),
):
    """Notify registered webhooks about new campaign creation."""
    urls = [str(url) for url in request.urls]

    # Run in background to not block response
    results = await webhook_service.notify_campaign_created(
        webhook_urls=urls, campaign_data=request.campaign_data
    )

    success_count = sum(results)
    total = len(results)

    return WebhookResponse(
        success=success_count > 0,
        results=results,
        message=f"Webhook notifications sent: {success_count}/{total} successful",
    )


@router.post("/notify/prediction-complete", response_model=WebhookResponse)
async def notify_prediction_complete(
    request: PredictionWebhookRequest,
    webhook_service: WebhookService = Depends(get_webhook_service),
):
    """Notify webhooks about completed prediction."""
    urls = [str(url) for url in request.urls]

    results = await webhook_service.notify_prediction_complete(
        webhook_urls=urls, prediction_data=request.prediction_data
    )

    success_count = sum(results)
    total = len(results)

    return WebhookResponse(
        success=success_count > 0,
        results=results,
        message=f"Prediction notifications sent: {success_count}/{total} successful",
    )


@router.get("/status", response_model=WebhookStatusResponse)
async def get_webhook_service_status(
    webhook_service: WebhookService = Depends(get_webhook_service),
):
    """Check webhook service configuration status."""
    return WebhookStatusResponse(
        enabled=webhook_service.enabled,
        configured=bool(webhook_service.secret),
        has_secret=bool(webhook_service.secret),
    )


@router.post("/test")
async def test_webhook_endpoint(payload: Dict[str, Any], event: str = "webhook.test"):
    """Test endpoint that logs received webhooks."""
    import logging

    logger = logging.getLogger(__name__)
    logger.info(f"Test webhook received - Event: {event}, Payload: {payload}")
    return {"received": True, "event": event, "timestamp": payload.get("timestamp")}


@router.post("/receive/{integration}")
async def receive_webhook(
    integration: str,
    request: Request,
    payload: Dict[str, Any],
    event: str = "webhook.received",
):
    """Receive incoming webhooks from external integrations.

    Supported integrations:
    - resend: Resend email events
    - zapier: Zapier webhooks
    - make: Make.com webhooks
    """
    import logging

    logger = logging.getLogger(__name__)

    # Security: Verify Resend Signature using official Svix library
    if integration == "resend" and settings.resend_signing_secret:
        svix_id = request.headers.get("svix-id")
        svix_timestamp = request.headers.get("svix-timestamp")
        svix_signature = request.headers.get("svix-signature")

        if not svix_signature:
            logger.warning("Unsigned webhook received for Resend integration")
            if settings.app_env == "production":
                raise HTTPException(status_code=401, detail="Missing signature")
        else:
            try:
                from svix.webhooks import Webhook

                # Create webhook verifier with Resend signing secret
                wh = Webhook(settings.resend_signing_secret)

                # Get raw body bytes
                body = await request.body()

                # Verify signature
                wh.verify(
                    body,
                    {
                        "svix-id": svix_id or "",
                        "svix-timestamp": svix_timestamp or "",
                        "svix-signature": svix_signature,
                    },
                )

                # Security: Prevent replay attacks (5 minute tolerance)
                import time

                if svix_timestamp:
                    timestamp = int(svix_timestamp)
                    now = int(time.time())
                    if abs(now - timestamp) > 300:  # 5 minutes
                        raise HTTPException(status_code=401, detail="Timestamp too old")

                logger.info("Resend webhook signature verified", svix_id=svix_id)

            except Exception as e:
                logger.error(f"Webhook signature verification failed: {e}")
                raise HTTPException(status_code=401, detail="Invalid signature") from e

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
        "processed": True,
    }


# Alias for /receive/resend for backward compatibility with tests
@router.post("/resend")
async def resend_webhook(
    request: Request,
    payload: Dict[str, Any],
):
    """Receive Resend webhooks (alias for /receive/resend).
    
    This endpoint exists for backward compatibility with tests.
    """
    return await receive_webhook(
        integration="resend",
        request=request,
        payload=payload,
        event=payload.get("event", "email.delivered")
    )
