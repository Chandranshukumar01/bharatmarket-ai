"""Webhook Integration Service
Manages outgoing webhooks for campaign events.
"""

import hashlib
import hmac
import json
import logging
import socket
import asyncio
import ipaddress
from urllib.parse import urlparse
from datetime import datetime, UTC
from typing import Any, Dict, List, Optional

import httpx

from backend.core.config.settings import get_settings

logger = logging.getLogger(__name__)


class WebhookService:
    """Webhook service for BharatMarket AI."""

    def __init__(self):
        self.settings = get_settings()
        self.enabled = self.settings.enable_webhooks
        self.secret = self.settings.webhook_secret or ""
        self.max_retries = 3
        self.base_backoff_seconds = 0.5
        self._failure_count = 0
        self._circuit_open_until: Optional[datetime] = None
        self._failure_threshold = 5
        self._circuit_open_seconds = 60

    def _generate_signature(self, payload: str) -> str:
        """Generate HMAC signature for webhook payload."""
        if not self.secret:
            return ""
        return hmac.new(
            self.secret.encode(), payload.encode(), hashlib.sha256
        ).hexdigest()

    def verify_webhook_signature(self, payload: str, signature_header: str) -> bool:
        """Verify incoming webhook signature using constant-time compare.

        Expected header format: 'sha256=<hex_digest>'
        """
        if not self.secret or not signature_header:
            return False
        if not signature_header.startswith("sha256="):
            return False
        received = signature_header.split("=", 1)[1].strip()
        expected = self._generate_signature(payload)
        return hmac.compare_digest(received, expected)

    def _validate_webhook_url(self, url: str) -> None:
        """Validate webhook URL to prevent SSRF (OWASP 2026 A10)."""
        parsed = urlparse(url)
        if parsed.scheme != "https" and self.settings.app_env == "production":
            raise ValueError(
                f"Only HTTPS webhook URLs allowed in production, got: {parsed.scheme}"
            )

        hostname = parsed.hostname
        if not hostname:
            raise ValueError("Invalid URL: no hostname")
        try:
            resolved_ip = ipaddress.ip_address(socket.gethostbyname(hostname))
        except (socket.gaierror, ValueError):
            raise ValueError(f"Cannot resolve hostname: {hostname}")

        BLOCKED_NETWORKS = [
            ipaddress.ip_network("10.0.0.0/8"),
            ipaddress.ip_network("172.16.0.0/12"),
            ipaddress.ip_network("192.168.0.0/16"),
            ipaddress.ip_network("127.0.0.0/8"),
            ipaddress.ip_network("169.254.0.0/16"),  # Cloud metadata
        ]
        for network in BLOCKED_NETWORKS:
            if resolved_ip in network:
                raise ValueError(f"Webhook URL resolves to blocked network: {network}")

    async def send_webhook(self, url: str, event: str, payload: Dict[str, Any]) -> bool:
        """Send webhook to external URL."""
        if not self.enabled:
            return False
        if self._is_circuit_open():
            logger.warning("Webhook circuit open; skipping outbound delivery")
            return False

        try:
            self._validate_webhook_url(url)

            payload_str = json.dumps(payload, default=str)
            signature = self._generate_signature(payload_str)

            for attempt in range(1, self.max_retries + 1):
                try:
                    # Security: follow_redirects=False prevents redirect-based SSRF bypass
                    async with httpx.AsyncClient(
                        timeout=30.0, follow_redirects=False
                    ) as client:
                        response = await client.post(
                            url,
                            json=payload,
                            headers={
                                "X-Webhook-Event": event,
                                "X-Webhook-Signature": f"sha256={signature}",
                                "Content-Type": "application/json",
                                "User-Agent": "BharatMarketAI-Webhook/1.0",
                            },
                        )

                    if response.status_code in [200, 201, 202, 204]:
                        self._record_success()
                        logger.info(f"Webhook sent successfully to {url}")
                        return True

                    # Retry on transient status codes only.
                    if (
                        response.status_code in (408, 425, 429, 500, 502, 503, 504)
                        and attempt < self.max_retries
                    ):
                        await asyncio.sleep(
                            self.base_backoff_seconds * (2 ** (attempt - 1))
                        )
                        continue

                    logger.warning(f"Webhook failed: {response.status_code}")
                    self._record_failure()
                    return False
                except (httpx.TimeoutException, httpx.TransportError) as exc:
                    if attempt < self.max_retries:
                        await asyncio.sleep(
                            self.base_backoff_seconds * (2 ** (attempt - 1))
                        )
                        continue
                    logger.error(f"Webhook transport error: {exc}")
                    self._record_failure()
                    return False

        except Exception as e:
            logger.error(f"Webhook error: {e}")
            self._record_failure()
            return False

    def _is_circuit_open(self) -> bool:
        if self._circuit_open_until is None:
            return False
        if datetime.now(UTC) >= self._circuit_open_until:
            self._circuit_open_until = None
            self._failure_count = 0
            return False
        return True

    def _record_success(self) -> None:
        self._failure_count = 0
        self._circuit_open_until = None

    def _record_failure(self) -> None:
        self._failure_count += 1
        if self._failure_count >= self._failure_threshold:
            from datetime import timedelta

            self._circuit_open_until = datetime.now(UTC) + timedelta(
                seconds=self._circuit_open_seconds
            )

    async def notify_campaign_created(
        self, webhook_urls: List[str], campaign_data: Dict[str, Any]
    ) -> List[bool]:
        """Notify all registered webhooks about new campaign."""
        if not self.enabled or not webhook_urls:
            return []

        payload = {
            "event": "campaign.created",
            "timestamp": datetime.now(UTC).isoformat(),
            "data": {
                "city": campaign_data.get("city"),
                "festival": campaign_data.get("festival"),
                "business_type": campaign_data.get("business_type"),
                "language": campaign_data.get("language"),
                "expected_roi": campaign_data.get("expected_roi"),
                "cultural_score": campaign_data.get("cultural_score"),
            },
        }

        results = []
        for url in webhook_urls:
            result = await self.send_webhook(url, "campaign.created", payload)
            results.append(result)

        return results

    async def notify_prediction_complete(
        self, webhook_urls: List[str], prediction_data: Dict[str, Any]
    ) -> List[bool]:
        """Notify webhooks about completed prediction."""
        if not self.enabled or not webhook_urls:
            return []

        payload = {
            "event": "prediction.completed",
            "timestamp": datetime.now(UTC).isoformat(),
            "data": prediction_data,
        }

        results = []
        for url in webhook_urls:
            result = await self.send_webhook(url, "prediction.completed", payload)
            results.append(result)

        return results


_webhook_service: Optional[WebhookService] = None


def get_webhook_service() -> WebhookService:
    """Get webhook service instance."""
    global _webhook_service
    if _webhook_service is None:
        _webhook_service = WebhookService()
    return _webhook_service
