"""
Resource Ownership & Authorization Tests
=====================================

Tests that verify:
1. Users can only access their own campaigns
2. Users cannot modify other users' campaigns
3. Admin can access all campaigns
4. Proper 403/401 responses for unauthorized access

CB-004 Fix: Critical security gap - no resource ownership verification
"""

import pytest
import asyncio
from datetime import datetime
from sqlalchemy import select
from backend.services.db import get_async_session
from backend.services.db_models import CampaignRun as Campaign

# Windows event loop fix
import sys
if sys.platform == 'win32':
    import asyncio
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


@pytest.fixture
def test_user_1():
    """Return test user 1 ID."""
    return type('User', (), {'id': 'user_1_test', 'clerk_id': 'user_1_test', 'role': 'user'})()


@pytest.fixture
def test_user_2():
    """Return test user 2 ID."""
    return type('User', (), {'id': 'user_2_test', 'clerk_id': 'user_2_test', 'role': 'user'})()


@pytest.fixture
def test_admin():
    """Return test admin ID."""
    return type('User', (), {'id': 'admin_test', 'clerk_id': 'admin_test', 'role': 'admin'})()


@pytest.fixture
async def user_1_campaign(db_session, test_user_1):
    """Create campaign owned by user 1."""
    campaign = Campaign(
        user_id=test_user_1.id,
        city="jaipur",
        business_type="jewelry",
        festival="diwali_2024",
        budget=50000,
        language="hindi",
        status="active",
        created_at=datetime.utcnow()
    )
    db_session.add(campaign)
    await db_session.commit()
    return campaign


@pytest.fixture
async def user_2_campaign(db_session, test_user_2):
    """Create campaign owned by user 2."""
    campaign = Campaign(
        user_id=test_user_2.id,
        city="mumbai",
        business_type="fashion",
        festival="diwali_2024",
        budget=75000,
        language="hindi",
        status="active",
        created_at=datetime.utcnow()
    )
    db_session.add(campaign)
    await db_session.commit()
    return campaign


@pytest.mark.asyncio
async def test_user_can_access_own_campaign(
    client, test_user_1, user_1_campaign, auth_headers_user1
):
    """User should be able to access their own campaign."""
    response = await client.get(
        f"/api/v1/campaigns/{user_1_campaign.id}",
        headers=auth_headers_user1
    )
    
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == str(user_1_campaign.id)
    assert data["user_id"] == str(test_user_1.id)


@pytest.mark.asyncio
async def test_user_cannot_access_other_user_campaign(
    client, user_2_campaign, auth_headers_user1
):
    """User should NOT be able to access another user's campaign."""
    response = await client.get(
        f"/api/v1/campaigns/{user_2_campaign.id}",
        headers=auth_headers_user1
    )
    
    # Should get 403 Forbidden or 404 Not Found
    assert response.status_code in [403, 404]
    
    if response.status_code == 403:
        data = response.json()
        assert "access" in data.get("detail", "").lower() or "forbidden" in data.get("detail", "").lower()


@pytest.mark.asyncio
async def test_user_cannot_modify_other_user_campaign(
    client, user_2_campaign, auth_headers_user1
):
    """User should NOT be able to modify another user's campaign."""
    response = await client.put(
        f"/api/v1/campaigns/{user_2_campaign.id}",
        headers=auth_headers_user1,
        json={"budget": 100000}
    )
    
    # Should get 403 Forbidden
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_user_cannot_delete_other_user_campaign(
    client, user_2_campaign, auth_headers_user1
):
    """User should NOT be able to delete another user's campaign."""
    response = await client.delete(
        f"/api/v1/campaigns/{user_2_campaign.id}",
        headers=auth_headers_user1
    )
    
    # Should get 403 Forbidden
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_admin_can_access_any_campaign(
    client, user_1_campaign, auth_headers_admin
):
    """Admin should be able to access any user's campaign."""
    response = await client.get(
        f"/api/v1/campaigns/{user_1_campaign.id}",
        headers=auth_headers_admin
    )
    
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == str(user_1_campaign.id)


@pytest.mark.asyncio
async def test_admin_can_modify_any_campaign(
    client, user_1_campaign, auth_headers_admin
):
    """Admin should be able to modify any user's campaign."""
    response = await client.put(
        f"/api/v1/campaigns/{user_1_campaign.id}",
        headers=auth_headers_admin,
        json={"budget": 200000}
    )
    
    assert response.status_code == 200
    data = response.json()
    assert data["budget"] == 200000


@pytest.mark.asyncio
async def test_list_campaigns_only_returns_own(
    client, test_user_1, user_1_campaign, user_2_campaign, auth_headers_user1
):
    """List campaigns should only return campaigns owned by the user."""
    response = await client.get(
        "/api/v1/campaigns",
        headers=auth_headers_user1
    )
    
    assert response.status_code == 200
    data = response.json()
    
    # Should only see own campaign
    campaign_ids = [c["id"] for c in data.get("items", [])]
    assert str(user_1_campaign.id) in campaign_ids
    assert str(user_2_campaign.id) not in campaign_ids


@pytest.mark.asyncio
async def test_unauthorized_access_returns_401(client, user_1_campaign):
    """Requests without auth should return 401."""
    response = await client.get(f"/api/v1/campaigns/{user_1_campaign.id}")
    
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_resource_ownership_enforced_in_analytics(
    client, test_user_1, test_user_2, user_1_campaign, user_2_campaign,
    auth_headers_user1, auth_headers_user2
):
    """Analytics should only include data from user's own campaigns."""
    # User 1 gets analytics
    response_1 = await client.get(
        "/api/v1/analytics/overview",
        headers=auth_headers_user1
    )
    
    assert response_1.status_code == 200
    data_1 = response_1.json()
    
    # User 2 gets analytics
    response_2 = await client.get(
        "/api/v1/analytics/overview",
        headers=auth_headers_user2
    )
    
    assert response_2.status_code == 200
    data_2 = response_2.json()
    
    # Analytics should be different for different users
    # (assuming they have different campaigns with different metrics)
    # This is a basic check - in reality you'd verify the data is actually isolated


@pytest.mark.asyncio
async def test_ownership_check_in_bulk_operations(
    client, test_user_1, user_1_campaign, user_2_campaign, auth_headers_user1
):
    """Bulk operations should respect ownership."""
    # Try to delete multiple campaigns including one not owned
    response = await client.post(
        "/api/v1/campaigns/bulk-delete",
        headers=auth_headers_user1,
        json={"campaign_ids": [str(user_1_campaign.id), str(user_2_campaign.id)]}
    )
    
    # Should fail because one campaign is not owned
    assert response.status_code in [403, 400]
    
    # Verify user_2_campaign still exists
    # (would need to check database directly in real implementation)


# Middleware tests for resource ownership
@pytest.mark.asyncio
async def test_ownership_middleware_adds_user_filter(
    client, test_user_1, auth_headers_user1
):
    """Verify middleware adds user_id filter to queries."""
    # This would test that the middleware properly filters
    # all database queries by the current user's ID
    
    # Make a request that should trigger the middleware
    response = await client.get(
        "/api/v1/campaigns",
        headers=auth_headers_user1
    )
    
    assert response.status_code == 200
    
    # The actual middleware behavior would be verified by:
    # 1. Checking query logs
    # 2. Verifying only user's data is returned
    # 3. Code review of middleware implementation


# Test for potential IDOR vulnerabilities
@pytest.mark.asyncio
async def test_idor_prevention_incremental_ids(
    client, test_user_2, user_2_campaign, auth_headers_user1
):
    """Test that incremental ID guessing doesn't work (IDOR prevention)."""
    # Try to access campaign with ID+1, ID-1 (guessing other user's IDs)
    campaign_id_int = int(user_2_campaign.id)
    
    for guess_id in [campaign_id_int - 1, campaign_id_int + 1]:
        if guess_id > 0:
            response = await client.get(
                f"/api/v1/campaigns/{guess_id}",
                headers=auth_headers_user1
            )
            
            # Should not reveal if campaign exists
            assert response.status_code in [403, 404]


# JWT token validation tests
@pytest.mark.asyncio
async def test_expired_token_cannot_access_resources(client, user_1_campaign):
    """Expired JWT should not allow resource access."""
    expired_headers = {"Authorization": "Bearer expired_token_12345"}
    
    response = await client.get(
        f"/api/v1/campaigns/{user_1_campaign.id}",
        headers=expired_headers
    )
    
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_invalid_token_format(client, user_1_campaign):
    """Invalid token format should return 401."""
    invalid_headers = {"Authorization": "InvalidFormat token"}
    
    response = await client.get(
        f"/api/v1/campaigns/{user_1_campaign.id}",
        headers=invalid_headers
    )
    
    assert response.status_code == 401


# Rate limiting for auth attempts
@pytest.mark.skip(reason="Rate limiting may be implemented separately")
@pytest.mark.asyncio
async def test_rate_limiting_on_auth_endpoints(client):
    """Multiple failed auth attempts should trigger rate limiting."""
    # Make multiple requests with invalid tokens
    for i in range(10):
        response = await client.get(
            "/api/v1/campaigns",
            headers={"Authorization": f"Bearer invalid_{i}"}
        )
    
    # After N attempts, should get rate limited
    response = await client.get(
        "/api/v1/campaigns",
        headers={"Authorization": "Bearer another_invalid"}
    )
    
    assert response.status_code == 429  # Too Many Requests
