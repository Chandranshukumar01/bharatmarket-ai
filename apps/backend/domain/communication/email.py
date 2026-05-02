"""Email Notification Service
Sends transactional emails for campaign events
Uses Resend API (free tier: 3000 emails/month).
"""

import logging
from typing import Optional
from backend.domain.analytics.budget_manager import get_budget_manager

try:
    import resend  # type: ignore
except ImportError:
    resend = None  # type: ignore

from backend.core.config.settings import get_settings

logger = logging.getLogger(__name__)


class EmailService:
    """Email notification service for BharatMarket AI."""

    def __init__(self):
        self.settings = get_settings()
        self.enabled = self.settings.enable_email_notifications
        self.api_key = self.settings.resend_api_key or ""
        self.from_email = "noreply@bharatmarket.ai"

    async def send_campaign_generated(
        self, to_email: str, user_name: str, campaign_data: dict
    ) -> bool:
        """Send campaign generation confirmation email."""
        if not self.enabled or not self.api_key:
            logger.info("Email notifications disabled or no API key")
            return False

        # Budget Check
        if not get_budget_manager().check_and_increment("resend_emails"):
            logger.warning("Resend email limit reached. Skipping notification.")
            return False

        try:
            if resend is None:
                raise ImportError("resend package not installed")
            resend.api_key = self.api_key

            city = campaign_data.get("city", "").title()
            festival = campaign_data.get("festival", "").replace("_", " ").title()
            business = campaign_data.get("business_type", "").title()

            html_content = f"""
            <div style="font-family: system-ui, sans-serif; max-width: 600px; margin: 0 auto;">
                <h2 style="color: #6366f1;">Campaign Generated Successfully! 🎉</h2>
                <p>Hi {user_name},</p>
                <p>Your marketing campaign has been generated for:</p>
                <ul>
                    <li><strong>City:</strong> {city}</li>
                    <li><strong>Festival:</strong> {festival}</li>
                    <li><strong>Business:</strong> {business}</li>
                </ul>
                <p>View your campaign in the dashboard:
                   <a href="https://bharatmarket-ai.vercel.app/dashboard/history">
                       BharatMarket AI Dashboard
                   </a>
                </p>
                <hr style="border: none; border-top: 1px solid #e5e7eb; margin: 24px 0;">
                <p style="font-size: 12px; color: #6b7280;">
                    This is an automated message from BharatMarket AI.
                </p>
            </div>
            """

            result = resend.Emails.send(
                {
                    "from": self.from_email,
                    "to": to_email,
                    "subject": f"Campaign Ready: {festival} {business} in {city}",
                    "html": html_content,
                }
            )

            logger.info(f"Email sent successfully: {result}")
            return True

        except Exception as e:
            logger.error(f"Failed to send email: {e}")
            return False

    async def send_weekly_report(
        self, to_email: str, user_name: str, stats: dict
    ) -> bool:
        """Send weekly campaign performance report."""
        if not self.enabled or not self.api_key:
            return False

        try:
            if resend is None:
                raise ImportError("resend package not installed")
            resend.api_key = self.api_key

            campaigns_count = stats.get("total_campaigns", 0)
            avg_roi = stats.get("avg_roi", 0)

            html_content = f"""
            <div style="font-family: system-ui, sans-serif; max-width: 600px; margin: 0 auto;">
                <h2 style="color: #6366f1;">Weekly Campaign Report 📊</h2>
                <p>Hi {user_name},</p>
                <p>Here's your campaign performance summary:</p>
                <div style="background: #f3f4f6; padding: 16px; border-radius: 8px; "
                     "margin: 16px 0;">
                    <p><strong>Total Campaigns:</strong> {campaigns_count}</p>
                    <p><strong>Average ROI:</strong> {avg_roi:.2f}x</p>
                </div>
                <p>View detailed analytics:
                   <a href="https://bharatmarket-ai.vercel.app/dashboard/insights">
                       Dashboard
                   </a>
                </p>
            </div>
            """

            result = resend.Emails.send(
                {
                    "from": self.from_email,
                    "to": to_email,
                    "subject": "Your Weekly BharatMarket AI Report",
                    "html": html_content,
                }
            )

            logger.info(f"Weekly report email sent: {result}")
            return True

        except Exception as e:
            logger.error(f"Failed to send weekly report: {e}")
            return False


# Singleton instance
_email_service: Optional[EmailService] = None


def get_email_service() -> EmailService:
    """Get email service instance."""
    global _email_service
    if _email_service is None:
        _email_service = EmailService()
    return _email_service
