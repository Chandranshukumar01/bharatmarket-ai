"""
TEST 1 & 2: Authentication State Transitions

Transitions:
- T1: S0 → S1 (login_valid) - UI VALIDATED
- T2: S0 → S9 (login_invalid) - UI VALIDATED
- T15: S9 → S1 (retry_login_valid) - UI VALIDATED

Unique Assertions (Registry-Enforced):
- USER_AUTHENTICATED (T1)
- AUTH_ERROR_DISPLAYED (T2)
- AUTH_RECOVERY_SUCCESS (T15)
"""

import re
import pytest
from playwright.sync_api import Page, expect

from ..fixtures.state_manager import StateManager, SystemState
from ..pages.auth_page import AuthPage
from ..utils.assertion_registry import AssertionRegistry, BusinessIntents


@pytest.mark.e2e
@pytest.mark.auth
class TestAuthTransitions:
    """Authentication state machine validation."""
    
    def test_auth_success_transition_s0_s1(
        self,
        page: Page,
        auth_page: AuthPage
    ) -> None:
        """
        T1: (S0, "login_valid") → S1 (unauthenticated → authenticated)
        
        Purpose: Validate successful login transition.
        
        UNIQUE: Only test that validates S0→S1 via UI.
        UNIQUE ASSERTION: USER_AUTHENTICATED (registered)
        """
        state_mgr = StateManager()
        registry = AssertionRegistry(test_name="test_auth_success")
        
        # S0: Start unauthenticated
        state_mgr.assert_state(SystemState.UNAUTHENTICATED)
        
        # Action: login(valid)
        auth_page.login("test@example.com", "testpass")
        
        # S1: Should reach authenticated
        state_mgr.transition("login_valid", SystemState.AUTHENTICATED)
        state_mgr.assert_state(SystemState.AUTHENTICATED)
        
        # UNIQUE ASSERTION: USER_AUTHENTICATED (semantic deduplication enforced)
        # Web-first assertion with timeout (flakiness guard)
        expect(page).to_have_url(re.compile(r".*dashboard.*"), timeout=10000)
        registry.assert_unique(BusinessIntents.USER_AUTHENTICATED)
    
    def test_auth_failure_recovery_s0_s9_s1(
        self,
        page: Page,
        auth_page: AuthPage
    ) -> None:
        """
        T2 → T15: (S0, "login_invalid") → S9 → (S9, "retry_login_valid") → S1
        
        Purpose: Validate auth error state and recovery.
        
        UNIQUE: Only test that touches S9 (error_auth).
        UNIQUE ASSERTIONS: AUTH_ERROR_DISPLAYED, AUTH_RECOVERY_SUCCESS
        """
        state_mgr = StateManager()
        registry = AssertionRegistry(test_name="test_auth_failure")
        
        # S0: Start unauthenticated
        state_mgr.assert_state(SystemState.UNAUTHENTICATED)
        
        # T2: login(invalid) → S9
        auth_page.login("wrong@example.com", "wrongpass")
        
        state_mgr.transition("login_invalid", SystemState.ERROR_AUTH)
        state_mgr.assert_state(SystemState.ERROR_AUTH)
        
        # UNIQUE ASSERTION: AUTH_ERROR_DISPLAYED
        # Web-first assertion with auto-wait
        error_locator = page.locator(".error-message")
        expect(error_locator).to_be_visible(timeout=5000)
        registry.assert_unique(BusinessIntents.AUTH_ERROR_DISPLAYED)
        
        # T15: retry_login(valid) → S1
        auth_page.login("test@example.com", "testpass")
        
        state_mgr.transition("retry_login_valid", SystemState.AUTHENTICATED)
        state_mgr.assert_state(SystemState.AUTHENTICATED)
        
        # UNIQUE ASSERTION: AUTH_RECOVERY_SUCCESS
        expect(page).to_have_url(re.compile(r".*dashboard.*"), timeout=10000)
        registry.assert_unique(BusinessIntents.AUTH_RECOVERY_SUCCESS)
