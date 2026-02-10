"""
Webhook Integration Service
Manages outgoing webhooks for campaign events
"""

import logging
import hashlib
import hmac
import json
from typing import List, Dict, Any, Optional
from datetime import datetime

import httpx
from config.settings import get_settings

logger = logging.getLogger(__name__)


class WebhookService:
    """Webhook service for BharatMarket AI"""
    
    def __init__(self):
        self.settings = get_settings()
        self.enabled = self.settings.enable_webhooks
        self.secret = self.settings.webhook_secret or ""
    
    def _generate_signature(self, payload: str) -> str:
        """Generate HMAC signature for webhook payload"""
        if not self.secret:
            return ""
        return hmac.new(
            self.secret.encode(),
            payload.encode(),
            hashlib.sha256
        ).hexdigest()
    
    async def send_webhook(
        self,
        url: str,
        event: str,
        payload: Dict[str, Any]
    ) -> bool:
        """Send webhook to external URL"""
        if not self.enabled:
            return False
            
        try:
            payload_str = json.dumps(payload, default=str)
            signature = self._generate_signature(payload_str)
            
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    url,
                    json=payload,
                    headers={
                        "X-Webhook-Event": event,
                        "X-Webhook-Signature": f"sha256={signature}",
                        "Content-Type": "application/json",
                        "User-Agent": "BharatMarketAI-Webhook/1.0"
                    }
                )
                
            if response.status_code in [200, 201, 202, 204]:
                logger.info(f"Webhook sent successfully to {url}")
                return True
            else:
                logger.warning(f"Webhook failed: {response.status_code}")
                return False
                
        except Exception as e:
            logger.error(f"Webhook error: {e}")
            return False
    
    async def notify_campaign_created(
        self,
        webhook_urls: List[str],
        campaign_data: Dict[str, Any]
    ) -> List[bool]:
        """Notify all registered webhooks about new campaign"""
        if not self.enabled or not webhook_urls:
            return []
            
        payload = {
            "event": "campaign.created",
            "timestamp": datetime.utcnow().isoformat(),
            "data": {
                "city": campaign_data.get("city"),
                "festival": campaign_data.get("festival"),
                "business_type": campaign_data.get("business_type"),
                "language": campaign_data.get("language"),
                "expected_roi": campaign_data.get("expected_roi"),
                "cultural_score": campaign_data.get("cultural_score")
            }
        }
        
        results = []
        for url in webhook_urls:
            result = await self.send_webhook(url, "campaign.created", payload)
            results.append(result)
            
        return results
    
    async def notify_prediction_complete(
        self,
        webhook_urls: List[str],
        prediction_data: Dict[str, Any]
    ) -> List[bool]:
        """Notify webhooks about completed prediction"""
        if not self.enabled or not webhook_urls:
            return []
            
        payload = {
            "event": "prediction.completed",
            "timestamp": datetime.utcnow().isoformat(),
            "data": prediction_data
        }
        
        results = []
        for url in webhook_urls:
            result = await self.send_webhook(url, "prediction.completed", payload)
            results.append(result)
            
        return results


_webhook_service: Optional[WebhookService] = None


def get_webhook_service() -> WebhookService:
    """Get webhook service instance"""
    global _webhook_service
    if _webhook_service is None:
        _webhook_service = WebhookService()
    return _webhook_service
