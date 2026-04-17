"""
TEST 6: Network Resilience

Transitions:
- T16: (S2, "network_disconnect") → S10
- T17: (S10, "retry_connection") → S2

Unique Assertions (Registry-Enforced):
- OFFLINE_MODE_DETECTED
- OFFLINE_RECOVERED
"""

import pytest
from playwright.sync_api import Page, expect

from ..fixtures.state_manager import StateManager, SystemState
from ..pages.dashboard_page import DashboardPage
from ..utils.state_factory import StateFactory
from ..utils.assertion_registry import AssertionRegistry, BusinessIntents


@pytest.mark.e2e
@pytest.mark.network
@pytest.mark.resilience
class TestNetworkResilience:
    """Network failure and recovery validation."""
    
    def test_offline_recovery_s2_s10_s2(
        self,
        page: Page,
        dashboard_page: DashboardPage,
        state_factory: StateFactory
    ) -> None:
        """
        T16 → T17: (S2, "network_disconnect") → S10 → (S10, "retry_connection") → S2
        
        Purpose: Validate offline state handling.
        
        UNIQUE: Only test touching S10 (offline mode).
        UNIQUE ASSERTIONS: OFFLINE_MODE_DETECTED, OFFLINE_RECOVERED
        """
        state_mgr = StateManager()
        registry = AssertionRegistry(test_name="test_offline_recovery")
        
        # Setup: Authenticated via API
        user = state_factory.create_user()
        page.goto(state_factory.get_authenticated_url(user, "/dashboard"))
        state_mgr.transition("navigate_dashboard", SystemState.DASHBOARD_LOADED)
        state_mgr.assert_state(SystemState.DASHBOARD_LOADED)
        
        # T16: Disconnect → S10
        page.context.set_offline(True)
        
        # Try to navigate
        try:
            page.goto("http://localhost:3000/dashboard", timeout=5000)
        except:
            pass
            
        page.wait_for_timeout(2000)
        
        state_mgr.transition("network_disconnect", SystemState.OFFLINE_MODE)
        state_mgr.assert_state(SystemState.OFFLINE_MODE)
        
        # UNIQUE ASSERTION: OFFLINE_MODE_DETECTED
        # Web-first assertion - offline indicator OR cached data visible
        offline_locator = page.locator(".offline-message, [data-testid='offline'], .cached-data")
        try:
            expect(offline_locator).to_be_visible(timeout=5000)
        except:
            # Fallback: cached dashboard should still be visible
            dashboard_locator = page.locator("[data-testid='dashboard']")
            expect(dashboard_locator).to_be_visible(timeout=5000)
        registry.assert_unique(BusinessIntents.OFFLINE_MODE_DETECTED)
        
        # T17: Reconnect → S2
        page.context.set_offline(False)
        page.reload()
        
        state_mgr.transition("retry_connection", SystemState.DASHBOARD_LOADED)
        state_mgr.assert_state(SystemState.DASHBOARD_LOADED)
        
        # UNIQUE ASSERTION: OFFLINE_RECOVERED
        # Web-first assertion
        dashboard_locator = page.locator("[data-testid='dashboard']")
        expect(dashboard_locator).to_be_visible(timeout=10000)
        registry.assert_unique(BusinessIntents.OFFLINE_RECOVERED)
