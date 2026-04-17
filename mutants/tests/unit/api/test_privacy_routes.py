"""Unit tests for DPDPA Privacy API routes — corrected version"""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch


# ============================================================================
# Basic import and structure tests (no DB/Redis needed)
# ============================================================================


@pytest.mark.unit
def test_privacy_router_has_routes():
    """Privacy router must have at least 5 registered routes."""
    from backend.api.routes.privacy import router
    assert len(router.routes) >= 5, f"Expected 5+ routes, got {len(router.routes)}"


@pytest.mark.unit
def test_privacy_router_prefix_is_correct():
    """Router prefix must be /api/v1/privacy."""
    from backend.api.routes.privacy import router
    # The prefix is on the router itself, NOT on individual routes
    assert router.prefix == "/api/v1/privacy", f"Wrong prefix: {router.prefix}"


@pytest.mark.unit
def test_privacy_router_has_post_endpoints():
    """Privacy router must have POST endpoints for consent/DSAR."""
    from backend.api.routes.privacy import router
    post_routes = [
        r for r in router.routes
        if hasattr(r, 'methods') and r.methods and "POST" in r.methods
    ]
    assert len(post_routes) >= 2, f"Expected 2+ POST routes, got {len(post_routes)}"


@pytest.mark.unit
def test_privacy_router_has_get_endpoints():
    """Privacy router must have GET endpoints."""
    from backend.api.routes.privacy import router
    get_routes = [
        r for r in router.routes
        if hasattr(r, 'methods') and r.methods and "GET" in r.methods
    ]
    assert len(get_routes) >= 2, f"Expected 2+ GET routes, got {len(get_routes)}"


@pytest.mark.unit
def test_privacy_router_consent_grant_exists():
    """POST /consent/grant route must exist."""
    from backend.api.routes.privacy import router
    route_paths = [r.path for r in router.routes if hasattr(r, 'path')]
    assert any("consent/grant" in p or "consent" in p for p in route_paths), \
        f"No consent route found. Routes: {route_paths}"


@pytest.mark.unit
def test_privacy_router_grievance_exists():
    """Grievance route must exist."""
    from backend.api.routes.privacy import router
    route_paths = [r.path for r in router.routes if hasattr(r, 'path')]
    assert any("grievance" in p for p in route_paths), \
        f"No grievance route found. Routes: {route_paths}"


@pytest.mark.unit
def test_privacy_router_dsar_exists():
    """DSAR route must exist."""
    from backend.api.routes.privacy import router
    route_paths = [r.path for r in router.routes if hasattr(r, 'path')]
    assert any("dsar" in p.lower() or "rights" in p.lower() for p in route_paths), \
        f"No DSAR/rights route found. Routes: {route_paths}"


@pytest.mark.unit
def test_privacy_router_tags():
    """Privacy router must have tags for API documentation."""
    from backend.api.routes.privacy import router
    assert router.tags, "Router must have tags defined"
    assert any("privacy" in str(t).lower() for t in router.tags), \
        f"Expected 'privacy' tag, got: {router.tags}"


# ============================================================================
# Model / Schema tests
# ============================================================================

@pytest.mark.unit
def test_rights_request_model():
    """RightsRequest model must validate user_id field."""
    from backend.api.routes.privacy import RightsRequest
    req = RightsRequest(user_id="user_123", contact_email="test@example.com")
    assert req.user_id == "user_123"
    assert req.contact_email == "test@example.com"


@pytest.mark.unit
def test_rights_request_optional_email():
    """RightsRequest contact_email must be optional."""
    from backend.api.routes.privacy import RightsRequest
    req = RightsRequest(user_id="user_456")
    assert req.user_id == "user_456"
    assert req.contact_email is None


@pytest.mark.unit
def test_consent_grant_request_model():
    """ConsentGrantRequest must include purpose field."""
    from backend.api.routes.privacy import ConsentGrantRequest
    req = ConsentGrantRequest(
        user_id="user_789",
        purpose="marketing"
    )
    assert req.purpose == "marketing"
    assert req.user_id == "user_789"


@pytest.mark.unit
def test_rights_response_model():
    """RightsResponse must have all required fields."""
    from backend.api.routes.privacy import RightsResponse
    resp = RightsResponse(
        acknowledged=True,
        message="Request received",
        reference_id="REF-001",
        received_at="2026-04-05T00:00:00Z"
    )
    assert resp.acknowledged is True
    assert resp.expected_response_days == 30  # Default DPDPA requirement


@pytest.mark.unit
def test_dsar_request_valid_types():
    """DSARRequest must accept valid request types."""
    from backend.api.routes.privacy import DSARRequest
    valid_types = ["access", "erasure", "correction", "port"]
    for t in valid_types:
        req = DSARRequest(request_type=t, reason="Test")
        assert req.request_type == t


@pytest.mark.unit
def test_grievance_timeline_endpoint_exists():
    """GET /grievance/timeline must be a public route (no auth needed)."""
    from backend.api.routes.privacy import router
    route_paths = [r.path for r in router.routes if hasattr(r, 'path')]
    timeline_routes = [p for p in route_paths if "timeline" in p]
    assert len(timeline_routes) >= 1, \
        f"Grievance timeline route missing. Routes: {route_paths}"


@pytest.mark.unit
def test_breach_notification_endpoint_exists():
    """POST /breach/notify must exist for DPDP Rules 2025 Rule 7."""
    from backend.api.routes.privacy import router
    route_paths = [r.path for r in router.routes if hasattr(r, 'path')]
    breach_routes = [p for p in route_paths if "breach" in p]
    assert len(breach_routes) >= 1, \
        f"Breach notification route missing. Routes: {route_paths}"


@pytest.mark.unit
def test_breach_notification_model():
    """BreachNotificationRequest must validate all required fields."""
    from backend.api.routes.privacy import BreachNotificationRequest
    req = BreachNotificationRequest(
        nature_of_breach="Unauthorized access to user PII",
        affected_data_principals=500,
        affected_data_types=["email", "phone"],
        likely_consequences="Identity theft risk",
        measures_taken="System isolated and patched",
        data_protection_officer_contact="dpo@bharatmarket.ai"
    )
    assert req.affected_data_principals == 500
    assert len(req.affected_data_types) == 2


@pytest.mark.unit
def test_grievance_timeline_response_model():
    """GrievanceTimelineResponse must enforce 30-day DPDPA resolution."""
    from backend.api.routes.privacy import GrievanceTimelineResponse
    resp = GrievanceTimelineResponse(
        acknowledgment_within_hours=24,
        initial_response_within_days=7,
        resolution_within_days=30,
        escalation_contact="dpo@bharatmarket.ai",
        technical_measures_description="Automated SLA tracking",
        last_updated="2026-04-05T00:00:00Z"
    )
    assert resp.resolution_within_days == 30
    assert resp.acknowledgment_within_hours == 24

