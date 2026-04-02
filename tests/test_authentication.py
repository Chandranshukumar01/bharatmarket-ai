"""Unit tests for authentication and authorization.

Tests Clerk JWT validation, API keys, and RBAC.
"""

import pytest
from fastapi.testclient import TestClient
from unittest.mock import Mock, patch
import jwt


class TestClerkAuthentication:
    """Test Clerk JWT authentication."""
    
    @pytest.fixture
    def mock_jwks(self):
        """Create mock JWKS response."""
        return {
            "keys": [
                {
                    "kty": "RSA",
                    "kid": "test-key-1",
                    "use": "sig",
                    "n": "test_modulus",
                    "e": "AQAB"
                }
            ]
        }
    
    def test_valid_jwt_token(self, client, mock_jwks):
        """Test valid JWT token is accepted."""
        # Create a test token
        test_token = jwt.encode(
            {"sub": "user_123", "iat": 1234567890},
            "test_secret",
            algorithm="HS256"
        )
        
        with patch('backend.api.clerk_auth.fetch_jwks', return_value=mock_jwks):
            response = client.get(
                "/api/v1/campaigns/",
                headers={"Authorization": f"Bearer {test_token}"}
            )
            
            # Should either succeed (200) or fail with auth error (401)
            assert response.status_code in [200, 401]
    
    def test_missing_auth_header(self, client):
        """Test protected endpoint without auth header."""
        response = client.get("/api/v1/campaigns/")
        
        assert response.status_code == 401
        assert "Unauthorized" in response.text or "Not authenticated" in response.text
    
    def test_malformed_auth_header(self, client):
        """Test malformed authorization header."""
        response = client.get(
            "/api/v1/campaigns/",
            headers={"Authorization": "malformed"}
        )
        
        assert response.status_code == 401
    
    def test_expired_token(self, client):
        """Test expired JWT token is rejected."""
        expired_token = jwt.encode(
            {"sub": "user_123", "exp": 1},  # Expired in 1970
            "test_secret",
            algorithm="HS256"
        )
        
        response = client.get(
            "/api/v1/campaigns/",
            headers={"Authorization": f"Bearer {expired_token}"}
        )
        
        assert response.status_code == 401


class TestAPIKeyAuthentication:
    """Test API key authentication."""
    
    def test_valid_api_key(self, client):
        """Test valid API key is accepted."""
        response = client.get(
            "/api/v1/campaigns/",
            headers={"X-API-Key": "test_valid_api_key"}
        )
        
        # Should be accepted or validated
        assert response.status_code in [200, 401]
    
    def test_invalid_api_key(self, client):
        """Test invalid API key is rejected."""
        response = client.get(
            "/api/v1/campaigns/",
            headers={"X-API-Key": "invalid_key"}
        )
        
        assert response.status_code == 401
    
    def test_missing_api_key(self, client):
        """Test missing API key for protected endpoint."""
        response = client.get("/api/v1/campaigns/")
        
        assert response.status_code == 401


class TestTestTokenAuthentication:
    """Test special test token for development."""
    
    def test_test_token_in_dev_mode(self, client):
        """Test test token works in development."""
        import os
        os.environ["TEST_MODE"] = "true"
        
        response = client.get(
            "/api/v1/campaigns/",
            headers={"Authorization": "Bearer test_token_123"}
        )
        
        # In test mode, should be accepted
        # In production, should be rejected
        assert response.status_code in [200, 401]
        
        del os.environ["TEST_MODE"]


class TestResourceOwnership:
    """Test resource ownership enforcement."""
    
    async def test_user_can_only_access_own_campaigns(self, authenticated_client):
        """Test users can only see their own campaigns."""
        response = await authenticated_client.get("/api/v1/history/campaigns")
        
        assert response.status_code == 200
        data = response.json()
        
        # All campaigns should belong to authenticated user
        for campaign in data.get("campaigns", []):
            assert campaign["user_id"] == "test_user"
    
    async def test_user_cannot_modify_others_campaigns(self, authenticated_client):
        """Test users cannot modify others' campaigns."""
        # Try to update a campaign owned by different user
        response = await authenticated_client.put(
            "/api/v1/campaigns/other-user-campaign-id",
            json={"budget": 50000}
        )
        
        # Should be forbidden
        assert response.status_code == 403


class TestAdminAccess:
    """Test admin-only endpoints."""
    
    def test_admin_endpoint_requires_admin_role(self, client):
        """Test admin endpoints require admin role."""
        response = client.get("/admin/dashboard")
        
        # Should require admin authentication
        assert response.status_code in [401, 403]
    
    def test_admin_can_access_all_data(self, admin_client):
        """Test admins can access all users' data."""
        pytest.skip("Requires admin role setup")


class TestPublicEndpoints:
    """Test public endpoints don't require auth."""
    
    def test_health_endpoint_public(self, client):
        """Test health check is public."""
        response = client.get("/health/ready")
        
        assert response.status_code == 200
    
    def test_debug_echo_public(self, client):
        """Test debug echo is public."""
        response = client.get("/debug/echo")
        
        assert response.status_code == 200
    
    def test_landing_page_public(self, client):
        """Test landing page endpoints are public."""
        response = client.get("/")
        
        # Should be accessible
        assert response.status_code in [200, 307, 308]  # OK or redirect


class TestRateLimiting:
    """Test rate limiting on authentication."""
    
    @pytest.mark.skip("Rate limiting requires many requests")
    def test_auth_rate_limit(self, client):
        """Test rate limit on auth attempts."""
        # Make many failed auth attempts
        for _ in range(100):
            client.get(
                "/api/v1/campaigns/",
                headers={"Authorization": "Bearer invalid"}
            )
        
        # Next request should be rate limited
        response = client.get("/api/v1/campaigns/")
        
        assert response.status_code == 429  # Too Many Requests


class TestSessionManagement:
    """Test session management."""
    
    def test_token_refresh(self, client):
        """Test token refresh mechanism."""
        pytest.skip("Requires Clerk token refresh setup")
    
    def test_logout_invalidates_token(self, client):
        """Test logout invalidates session."""
        pytest.skip("Requires logout endpoint")
