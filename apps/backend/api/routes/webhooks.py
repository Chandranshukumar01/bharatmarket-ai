"""Webhook API Routes
Endpoints for managing webhooks and testing webhook delivery.
"""

import hashlib
import hmac
import json
import logging
import time
import uuid
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, HttpUrl

from backend.core.db import get_async_session
from backend.domain.communication.webhook import WebhookService, get_webhook_service
from backend.domain.analytics.order import OrderService, get_order_service
from backend.api.dependencies import get_current_user
from backend.core.config.settings import get_settings

router = APIRouter(tags=["Webhooks"])
settings = get_settings()
logger = logging.getLogger(__name__)
_REPLAY_WINDOW_SECONDS = 300
_MAX_REPLAY_KEYS = 10000
_webhook_replay_cache: Dict[str, float] = {}


def _prune_replay_cache(now_ts: float) -> None:
    """Bound replay cache memory and drop expired keys."""
    expired = [k for k, expiry in _webhook_replay_cache.items() if expiry <= now_ts]
    for key in expired:
        _webhook_replay_cache.pop(key, None)
    if len(_webhook_replay_cache) > _MAX_REPLAY_KEYS:
        # Drop oldest-expiring keys first to keep memory bounded.
        overflow = len(_webhook_replay_cache) - _MAX_REPLAY_KEYS
        for key, _ in sorted(_webhook_replay_cache.items(), key=lambda item: item[1])[
            :overflow
        ]:
            _webhook_replay_cache.pop(key, None)


def _check_and_store_replay_key(replay_key: str) -> bool:
    """Return True if replay detected, else store key and return False."""
    now_ts = time.time()
    _prune_replay_cache(now_ts)
    expiry = _webhook_replay_cache.get(replay_key)
    if expiry and expiry > now_ts:
        return True
    _webhook_replay_cache[replay_key] = now_ts + _REPLAY_WINDOW_SECONDS
    _prune_replay_cache(now_ts)
    return False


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
    logger.info(f"Test webhook received - Event: {event}, Payload: {payload}")
    return {"received": True, "event": event, "timestamp": payload.get("timestamp")}


@router.post("/receive/{integration}")
async def receive_webhook(
    integration: str,
    request: Request,
    event: str = "webhook.received",
):
    """Receive incoming webhooks from external integrations.

    Supported integrations:
    - resend: Resend email events
    - zapier: Zapier webhooks
    - make: Make.com webhooks
    """
    raw_body = await request.body()
    try:
        payload = json.loads(raw_body.decode("utf-8")) if raw_body else {}
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail="Invalid JSON payload") from exc

    # Security: Verify Standard Webhooks (Zapier, Make) with HMAC-SHA256 (2026 Spec)
    # Get fresh settings to allow proper mocking in tests
    current_settings = get_settings()
    if integration != "resend":
        if not current_settings.webhook_secret:
            logger.error("Webhook secret is not configured in environment")
            raise HTTPException(
                status_code=503, detail="Webhook authentication not configured"
            )

        sig_header = request.headers.get("x-webhook-signature")
        ts_header = request.headers.get("x-webhook-timestamp")
        delivery_id = request.headers.get("x-webhook-id")

        if not sig_header or not ts_header:
            logger.warning(f"Unsigned webhook received for {integration} integration")
            raise HTTPException(
                status_code=401,
                detail="Missing signature headers (StandardWebhooks format expected)",
            )
        else:
            try:
                ts = int(ts_header)
                if abs(time.time() - ts) > 300:  # 5 minute replay window
                    raise HTTPException(
                        status_code=401,
                        detail="Webhook timestamp out of bounds (Replay Attack Prevention)",
                    )
            except ValueError:
                raise HTTPException(status_code=401, detail="Invalid timestamp format")
            webhook_service = get_webhook_service()
            raw_payload = raw_body.decode("utf-8", errors="ignore")
            expected_sig = hmac.new(
                current_settings.webhook_secret.encode(),
                raw_payload.encode(),
                hashlib.sha256,
            ).hexdigest()
            if not (
                webhook_service.verify_webhook_signature(raw_payload, sig_header)
                or hmac.compare_digest(expected_sig, sig_header.strip())
            ):
                raise HTTPException(status_code=401, detail="Invalid webhook signature")
            replay_material = (
                delivery_id
                or hashlib.sha256(
                    f"{integration}:{ts_header}:{sig_header}".encode()
                ).hexdigest()
            )
            replay_key = f"{integration}:{replay_material}"
            if _check_and_store_replay_key(replay_key):
                raise HTTPException(
                    status_code=409, detail="Duplicate webhook delivery detected"
                )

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

                # Verify signature
                wh.verify(
                    raw_body,
                    {
                        "svix-id": svix_id or "",
                        "svix-timestamp": svix_timestamp or "",
                        "svix-signature": svix_signature,
                    },
                )

                # Security: Prevent replay attacks (5 minute tolerance)
                timestamp = int(svix_timestamp)
                now = int(time.time())
                if abs(now - timestamp) > 300:  # 5 minutes
                    raise HTTPException(status_code=401, detail="Timestamp too old")
                replay_material = (
                    svix_id
                    or hashlib.sha256(
                        f"{integration}:{svix_timestamp or ''}:{svix_signature}".encode()
                    ).hexdigest()
                )
                replay_key = f"{integration}:{replay_material}"
                if _check_and_store_replay_key(replay_key):
                    raise HTTPException(
                        status_code=409, detail="Duplicate webhook delivery detected"
                    )

                logger.info(
                    "Resend webhook signature verified", extra={"svix_id": svix_id}
                )

            except Exception as e:
                logger.error(f"Webhook signature verification failed: {e}")
                raise HTTPException(status_code=401, detail="Invalid signature") from e

    logger.info(f"Incoming webhook from {integration}: {event}")

    # Process based on integration type
    if integration == "resend":
        # Handle Resend/Svix payload format
        email_id = payload.get("data", {}).get("email_id")
        created_at = payload.get("created_at")
        logger.info(
            f"Resend Email Event: {event}",
            extra={"email_id": email_id, "time": created_at},
        )

    elif integration == "zapier":
        pass
    elif integration == "make":
        pass
    elif integration == "order":
        # Handle order ingestion
        customer_id = payload.get("customer_id")
        business_id = payload.get("business_id")
        amount = payload.get("amount")

        if customer_id and business_id and amount:
            async with get_async_session() as db:
                order_service = OrderService(db)
                await order_service.record_order(
                    business_id=uuid.UUID(str(business_id)),
                    customer_id=uuid.UUID(str(customer_id)),
                    amount=float(amount),
                    discount_amount=float(payload.get("discount_amount", 0.0)),
                )
            logger.info(f"Order ingested via webhook for customer {customer_id}")

    return {
        "received": True,
        "integration": integration,
        "event": event,
        "processed": True,
    }


@router.post("/order")
async def ingest_order_direct(
    payload: Dict[str, Any],
    user_id: str = Depends(get_current_user),
    order_service: OrderService = Depends(get_order_service),
):
    """Direct order ingestion endpoint for external systems."""
    customer_id = payload.get("customer_id")
    business_id = payload.get("business_id")
    amount = payload.get("amount")

    if not all([customer_id, business_id, amount]):
        raise HTTPException(
            status_code=400, detail="Missing customer_id, business_id, or amount"
        )

    import uuid

    order = await order_service.record_order(
        business_id=uuid.UUID(str(business_id)),
        customer_id=uuid.UUID(str(customer_id)),
        amount=float(amount),
        discount_amount=float(payload.get("discount_amount", 0.0)),
    )

    if not order:
        raise HTTPException(status_code=500, detail="Failed to record order")

    return {"success": True, "order_id": str(order.id)}


# Alias for /receive/resend for backward compatibility with tests
@router.post("/resend")
async def resend_webhook(
    request: Request,
):
    """Receive Resend webhooks (alias for /receive/resend).

    This endpoint exists for backward compatibility with tests.
    """
    return await receive_webhook(
        integration="resend",
        request=request,
        event="email.delivered",
    )
