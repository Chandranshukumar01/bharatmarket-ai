"""
TEST 7: Campaign Lifecycle (Edit/Delete)

Transitions:
- T11: (S5, "edit_campaign") → S6
- T12: (S6, "save_changes") → S5
- T13: (S5, "delete_campaign") → S2

Unique Assertions (Registry-Enforced):
- EDIT_MODE_ACTIVATED
- EDIT_PERSISTED
- CAMPAIGN_DELETED
"""

import re
import pytest
from playwright.sync_api import Page, expect

from ..fixtures.state_manager import StateManager, SystemState
from ..pages.campaign_page import CampaignPage
from ..pages.dashboard_page import DashboardPage
from ..utils.state_factory import StateFactory
from ..utils.assertion_registry import AssertionRegistry, BusinessIntents


@pytest.mark.e2e
@pytest.mark.lifecycle
class TestCampaignLifecycle:
    """Campaign modification and deletion validation."""
    
    def test_lifecycle_s5_s6_s5_s2(
        self,
        page: Page,
        campaign_page: CampaignPage,
        dashboard_page: DashboardPage,
        state_factory: StateFactory
    ) -> None:
        """
        T11 → T12 → T13: S5 → S6 → S5 → S2 (edit → save → delete)
        
        Purpose: Validate full campaign lifecycle.
        
        UNIQUE: Only test touching S6 (editing state).
        UNIQUE ASSERTIONS: EDIT_MODE_ACTIVATED, EDIT_PERSISTED, CAMPAIGN_DELETED
        """
        state_mgr = StateManager()
        registry = AssertionRegistry(test_name="test_lifecycle")
        
        # Setup: Create user and campaign via API (ZERO UI duplication)
        user = state_factory.create_user()
        campaign = state_factory.create_campaign(user)
        
        # Navigate to campaign detail
        page.goto(state_factory.get_authenticated_url(
            user, f"/campaign/{campaign.id}"
        ))
        
        # Start at S5 (campaign exists)
        state_mgr.transition("navigate_campaign", SystemState.CAMPAIGN_CREATED)
        state_mgr.assert_state(SystemState.CAMPAIGN_CREATED)
        
        # T11: Edit → S6
        campaign_page.click_edit()
        state_mgr.transition("edit_campaign", SystemState.CAMPAIGN_EDITING)
        state_mgr.assert_state(SystemState.CAMPAIGN_EDITING)
        
        # UNIQUE ASSERTION: EDIT_MODE_ACTIVATED
        # Web-first assertion
        edit_form_locator = page.locator("[data-testid='edit-form'], form")
        expect(edit_form_locator).to_be_visible(timeout=5000)
        registry.assert_unique(BusinessIntents.EDIT_MODE_ACTIVATED)
        
        # Modify budget
        campaign_page.edit_budget(60000)
        
        # T12: Save → S5
        campaign_page.save_edit()
        state_mgr.transition("save_changes", SystemState.CAMPAIGN_CREATED)
        state_mgr.assert_state(SystemState.CAMPAIGN_CREATED)
        
        # UNIQUE ASSERTION: EDIT_PERSISTED
        # Web-first assertion
        success_locator = page.locator(".success-message, .toast-success")
        expect(success_locator).to_be_visible(timeout=5000)
        registry.assert_unique(BusinessIntents.EDIT_PERSISTED)
        
        # T13: Delete → S2
        campaign_page.click_delete()
        campaign_page.confirm_delete()
        
        state_mgr.transition("delete_campaign", SystemState.DASHBOARD_LOADED)
        state_mgr.assert_state(SystemState.DASHBOARD_LOADED)
        
        # UNIQUE ASSERTION: CAMPAIGN_DELETED
        # Web-first assertion - redirect to dashboard
        expect(page).to_have_url(re.compile(r".*dashboard.*"), timeout=10000)
        registry.assert_unique(BusinessIntents.CAMPAIGN_DELETED)
