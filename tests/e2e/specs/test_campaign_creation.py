"""
TEST 3: Campaign Creation (API Setup, UI Validation)

Transitions:
- T5: (S2, "open_campaign_form") → S3
- T6: (S3, "submit_form_valid") → S4
- T7a: (S4, "process_success") → S5

Unique Assertions (Registry-Enforced):
- CAMPAIGN_RESULTS_VISIBLE
"""

import pytest
from playwright.sync_api import Page, expect

from ..fixtures.state_manager import StateManager, SystemState
from ..pages.campaign_page import CampaignPage
from ..utils.state_factory import StateFactory
from ..utils.assertion_registry import AssertionRegistry, BusinessIntents


@pytest.mark.e2e
@pytest.mark.campaign
class TestCampaignCreation:
    """Campaign creation state machine validation."""
    
    def test_campaign_creation_s2_s5(
        self,
        page: Page,
        campaign_page: CampaignPage,
        state_factory: StateFactory
    ) -> None:
        """
        T5→T6→T7a: S2 → S3 → S4 → S5 (campaign creation via success_response)
        
        Purpose: Validate complete campaign creation flow.
        
        SETUP: Uses StateFactory (API) for auth to avoid UI duplication.
        VALIDATION: UI flow for T5-T7a.
        
        UNIQUE: Only test validating S2→S5 via UI with API setup.
        UNIQUE: T7a uses "process_success" cause (different from T7b retry_success).
        """
        state_mgr = StateManager()
        registry = AssertionRegistry(test_name="test_campaign_creation")
        
        # Setup: Create authenticated user via API (ZERO UI duplication)
        user = state_factory.create_user()
        
        # Navigate directly to dashboard with auth (skip UI login)
        page.goto(state_factory.get_authenticated_url(user, "/dashboard"))
        
        # S2: Dashboard loaded
        state_mgr.transition("navigate_dashboard", SystemState.DASHBOARD_LOADED)
        state_mgr.assert_state(SystemState.DASHBOARD_LOADED)
        
        # T5: S2 → S3 (open campaign form)
        campaign_page.goto_generate()
        state_mgr.transition("open_campaign_form", SystemState.CAMPAIGN_FORM_OPEN)
        state_mgr.assert_state(SystemState.CAMPAIGN_FORM_OPEN)
        
        # T6: S3 → S4 (submit form)
        campaign_page.create_campaign(
            city="jaipur",
            festival="diwali",
            business_type="jewelry",
            budget=50000
        )
        state_mgr.transition("submit_form_valid", SystemState.CAMPAIGN_SUBMITTED)
        state_mgr.assert_state(SystemState.CAMPAIGN_SUBMITTED)
        
        # T7a: S4 → S5 (process_success) - UNIQUE cause-based identity
        campaign_page.wait_for_results()
        state_mgr.transition("process_success", SystemState.CAMPAIGN_CREATED)
        state_mgr.assert_state(SystemState.CAMPAIGN_CREATED)
        
        # UNIQUE ASSERTION: CAMPAIGN_RESULTS_VISIBLE (semantic deduplication enforced)
        # Web-first assertion with auto-wait
        results_locator = page.locator(".campaign-results")
        expect(results_locator).to_be_visible(timeout=30000)
        registry.assert_unique(BusinessIntents.CAMPAIGN_RESULTS_VISIBLE)
