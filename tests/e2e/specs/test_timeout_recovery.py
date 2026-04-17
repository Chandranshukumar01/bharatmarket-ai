"""
TEST 5: Timeout Error and Retry

Transitions:
- T8: (S4, "timeout_occurs") → S8
- T14: (S8, "retry_request") → S4
- T7b: (S4, "retry_then_success") → S5

Unique Assertions (Registry-Enforced):
- TIMEOUT_DETECTED
- TIMEOUT_RECOVERED
- SLA_MET
"""

import pytest
import time
from playwright.sync_api import Page, Route, expect

from ..fixtures.state_manager import StateManager, SystemState
from ..pages.campaign_page import CampaignPage
from ..utils.state_factory import StateFactory
from ..utils.assertion_registry import AssertionRegistry, BusinessIntents


@pytest.mark.e2e
@pytest.mark.timeout(60)
@pytest.mark.slow
class TestTimeoutRecovery:
    """Service timeout and recovery validation."""
    
    def test_timeout_recovery_s4_s8_s5(
        self,
        page: Page,
        campaign_page: CampaignPage,
        state_factory: StateFactory
    ) -> None:
        """
        T8 → T14 → T7b: S4 → S8 → S4 → S5 (timeout → retry → success)
        
        Purpose: Validate graceful degradation on service timeout.
        
        UNIQUE: Only test touching S8 (timeout error state).
        UNIQUE: T7b uses "retry_then_success" cause (different from T7a).
        """
        state_mgr = StateManager()
        registry = AssertionRegistry(test_name="test_timeout_recovery")
        
        # Setup: Authenticated via API
        user = state_factory.create_user()
        page.goto(state_factory.get_authenticated_url(user, "/dashboard"))
        state_mgr.transition("navigate_dashboard", SystemState.DASHBOARD_LOADED)
        
        # Open form and submit
        campaign_page.goto_generate()
        state_mgr.transition("open_campaign_form", SystemState.CAMPAIGN_FORM_OPEN)
        
        campaign_page.fill_form(
            city="jaipur",
            festival="diwali",
            business_type="jewelry",
            budget=50000
        )
        
        # Intercept and abort to simulate timeout
        def handle_route(route: Route):
            route.abort("timedout")
        
        page.route("**/api/v1/campaigns/generate", handle_route)
        
        campaign_page.submit_form()
        state_mgr.transition("submit_form_valid", SystemState.CAMPAIGN_SUBMITTED)
        
        # T8: Timeout occurs → S8
        start_time = time.time()
        campaign_page.wait_for_results()
        elapsed = time.time() - start_time
        
        state_mgr.transition("timeout_occurs", SystemState.ERROR_TIMEOUT)
        state_mgr.assert_state(SystemState.ERROR_TIMEOUT)
        
        # UNIQUE ASSERTION: TIMEOUT_DETECTED
        # Web-first assertion with auto-wait
        timeout_locator = page.locator(".timeout-message, .error-message")
        expect(timeout_locator).to_be_visible(timeout=5000)
        registry.assert_unique(BusinessIntents.TIMEOUT_DETECTED)
        
        # UNIQUE ASSERTION: SLA_MET (performance)
        assert elapsed < 35, f"Exceeded 35s SLA. Took {elapsed:.1f}s"
        registry.assert_unique(BusinessIntents.SLA_MET)
        
        # Remove route override for retry
        page.unroute("**/api/v1/campaigns/generate")
        
        # T14: Retry → S4
        campaign_page.click_retry()
        state_mgr.transition("retry_request", SystemState.CAMPAIGN_SUBMITTED)
        
        # T7b: Success via retry (different cause from T7a)
        campaign_page.wait_for_results()
        state_mgr.transition("retry_then_success", SystemState.CAMPAIGN_CREATED)
        
        # UNIQUE ASSERTION: TIMEOUT_RECOVERED
        results_locator = page.locator(".campaign-results")
        expect(results_locator).to_be_visible(timeout=30000)
        registry.assert_unique(BusinessIntents.TIMEOUT_RECOVERED)
