"""Unit tests for Analytics API routes"""
import pytest
from unittest.mock import AsyncMock, MagicMock


@pytest.mark.unit
def test_analytics_router_has_get_endpoints():
    """Analytics router must have GET endpoints."""
    from backend.api.routes import analytics
    get_routes = [r for r in analytics.router.routes if hasattr(r, 'methods') and "GET" in r.methods]
    assert len(get_routes) >= 1, "Analytics router has no GET endpoints"
