"""Page objects for E2E tests.

Actions only. NO assertions. NO test logic.
"""

from .auth_page import AuthPage
from .campaign_page import CampaignPage
from .dashboard_page import DashboardPage

__all__ = ["AuthPage", "CampaignPage", "DashboardPage"]
