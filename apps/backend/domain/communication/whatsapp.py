"""WhatsApp Integration Service
Simulates sending WhatsApp messages via Meta Cloud API.
Includes template support and cultural localization.
"""

import asyncio
import logging
import random  # nosec B311 - Used only for demo simulation, not cryptography
from typing import Any, Dict, List, Optional
from datetime import datetime

from backend.core.config.settings import get_settings

logger = logging.getLogger(__name__)


class WhatsAppService:
    """WhatsApp integration service for BharatMarket AI."""

    def __init__(self):
        self.settings = get_settings()
        self.api_key = self.settings.whatsapp_api_key
        self.phone_number_id = self.settings.whatsapp_phone_number_id

        if self.settings.app_env == "production" and (
            not self.api_key or not self.phone_number_id
        ):
            raise ValueError(
                "WhatsApp API credentials missing in production environment"
            )

        self.enabled = bool(self.api_key)

    async def send_template_message(
        self,
        to_phone: str,
        template_name: str,
        language_code: str,
        components: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Simulate sending a WhatsApp template message."""
        logger.info(
            f"WhatsApp: Sending template '{template_name}' to {to_phone} ({language_code})"
        )

        # In a real app, this would call:
        # https://graph.facebook.com/v17.0/{phone_number_id}/messages

        # payload = {
        #     "messaging_product": "whatsapp",
        #     "to": to_phone,
        #     "type": "template",
        #     "template": {
        #         "name": template_name,
        #         "language": {"code": language_code},
        #         "components": components
        #     }
        # }

        # Simulate network latency
        await asyncio.sleep(0.5)

        return {
            "status": "sent",
            "message_id": f"wa_msg_{datetime.now().timestamp()}",
            "recipient": to_phone,
            "timestamp": datetime.utcnow().isoformat(),
        }

    async def send_campaign_broadcast(
        self, recipients: List[str], message_text: str, city: str
    ) -> Dict[str, Any]:
        """Simulate a bulk broadcast with local city context."""
        logger.info(f"WhatsApp: Broadcasting to {len(recipients)} users in {city}")

        success_count = 0
        results = []

        for phone in recipients:
            # Randomly simulate delivery success
            success = random.random() > 0.05  # nosec B311
            if success:
                success_count += 1

            results.append(
                {
                    "phone": phone,
                    "status": "delivered" if success else "failed",
                    "error": None if success else "Rate limit exceeded",
                }
            )

        return {
            "broadcast_id": f"bc_{datetime.now().timestamp()}",
            "total_sent": len(recipients),
            "delivered": success_count,
            "city_context": city,
            "results": results,
        }


_whatsapp_service: Optional[WhatsAppService] = None


def get_whatsapp_service() -> WhatsAppService:
    """Get WhatsApp service instance."""
    global _whatsapp_service
    if _whatsapp_service is None:
        _whatsapp_service = WhatsAppService()
    return _whatsapp_service
