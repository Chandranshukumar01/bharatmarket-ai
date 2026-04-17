"""
TEST 4: Validation Error State

Transitions:
- T9: (S3, "submit_form_invalid") → S7
- T10: (S7, "correct_input") → S4

Unique Assertions (Registry-Enforced):
- VALIDATION_ERROR_SHOWN
- VALIDATION_CORRECTED
"""

import pytest
from playwright.sync_api import Page, expect

from ..fixtures.state_manager import StateManager, SystemState
from ..pages.campaign_page import CampaignPage
from ..pages.dashboard_page import DashboardPage
from ..utils.state_factory import StateFactory
from ..utils.assertion_registry import AssertionRegistry, BusinessIntents


@pytest.mark.e2e
@pytest.mark.validation
class TestValidationErrors:
    """Form validation state machine validation."""
    
    def test_validation_error_s3_s7_s4(
        self,
        page: Page,
        campaign_page: CampaignPage,
        dashboard_page: DashboardPage,
        state_factory: StateFactory
    ) -> None:
        """
        T9 → T10: (S3, "submit_form_invalid") → S7 → (S7, "correct_input") → S4
        
        Purpose: Validate form error handling and correction.
        
        UNIQUE: Only test touching S7 (validation error state).
        UNIQUE ASSERTIONS: VALIDATION_ERROR_SHOWN, VALIDATION_CORRECTED
        """
        state_mgr = StateManager()
        registry = AssertionRegistry(test_name="test_validation_error")
        
        # Setup: Authenticated via API
        user = state_factory.create_user()
        page.goto(state_factory.get_authenticated_url(user, "/dashboard"))
        state_mgr.transition("navigate_dashboard", SystemState.DASHBOARD_LOADED)
        
        # Open form
        campaign_page.goto_generate()
        state_mgr.transition("open_campaign_form", SystemState.CAMPAIGN_FORM_OPEN)
        
        # T9: Submit with invalid data → S7
        campaign_page.fill_form(
            city="invalid_city_xyz",  # Invalid
            festival="diwali",
            business_type="",  # Missing required
            budget=-1000  # Invalid negative
        )
        campaign_page.submit_form()
        
        state_mgr.transition("submit_form_invalid", SystemState.ERROR_VALIDATION)
        state_mgr.assert_state(SystemState.ERROR_VALIDATION)
        
        # UNIQUE ASSERTION: VALIDATION_ERROR_SHOWN
        # Web-first assertion with auto-wait
        error_locator = page.locator(".error-message")
        expect(error_locator).to_be_visible(timeout=5000)
        registry.assert_unique(BusinessIntents.VALIDATION_ERROR_SHOWN)
        
        # T10: Correct input → S4
        campaign_page.fill_form(
            city="jaipur",
            festival="diwali",
            business_type="jewelry",
            budget=50000
        )
        campaign_page.submit_form()
        
        state_mgr.transition("correct_input", SystemState.CAMPAIGN_SUBMITTED)
        state_mgr.assert_state(SystemState.CAMPAIGN_SUBMITTED)
        
        # UNIQUE ASSERTION: VALIDATION_CORRECTED
        # Web-first assertion - results appear after correction
        results_locator = page.locator(".campaign-results")
        expect(results_locator).to_be_visible(timeout=30000)
        state_mgr.transition("process_success", SystemState.CAMPAIGN_CREATED)
        registry.assert_unique(BusinessIntents.VALIDATION_CORRECTED)
