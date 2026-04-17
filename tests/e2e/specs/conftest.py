"""Spec-level fixtures.

Uses pytest-playwright's fixture system - NO pytest-asyncio.
"""

import pytest

# Parent conftest.py provides:
# - page fixture (from pytest-playwright)
# - auth_page, campaign_page, dashboard_page fixtures
# - state_factory fixture
