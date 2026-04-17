"""Unit tests for API route validation and error handling.

Tests common patterns across all API routes.
"""

import pytest
from fastapi.testclient import TestClient
from httpx import AsyncClient


class TestAPIValidation:
    """Test API input validation across routes."""
    
    async def test_missing_required_fields(self, client):
        """Test validation of missing required fields."""
        response = await client.post(
            "/api/v1/campaigns/generate",
            json={}  # Empty body
        )
        
        assert response.status_code == 422
        data = response.json()
        assert "detail" in data
    
    async def test_invalid_city(self, client):
        """Test validation of invalid city."""
        response = await client.post(
            "/api/v1/campaigns/generate",
            json={
                "city": "invalid_city_xyz",
                "business_type": "jewelry",
                "festival": "diwali_2024",
                "budget": 25000,
            }
        )
        
        # Should either fail validation or succeed with warning
        assert response.status_code in [200, 422]
    
    async def test_negative_budget(self, client):
        """Test validation of negative budget."""
        response = await client.post(
            "/api/v1/campaigns/generate",
            json={
                "city": "jaipur",
                "business_type": "jewelry",
                "festival": "diwali_2024",
                "budget": -1000,  # Negative
            }
        )
        
        # Should fail validation
        assert response.status_code == 422
    
    async def test_zero_budget(self, client):
        """Test validation of zero budget."""
        response = await client.post(
            "/api/v1/campaigns/generate",
            json={
                "city": "jaipur",
                "business_type": "jewelry",
                "festival": "diwali_2024",
                "budget": 0,
            }
        )
        
        # Should either fail or accept with warning
        assert response.status_code in [200, 422]


class TestAPIAuthentication:
    """Test authentication requirements."""
    
    async def test_public_endpoint_no_auth(self, client):
        """Test public endpoints accessible without auth."""
        response = await client.get("/health/ready")
        
        assert response.status_code == 200
    
    async def test_protected_endpoint_no_auth(self, client):
        """Test protected endpoints require auth."""
        response = await client.get("/api/v1/campaigns/")
        
        # Should require authentication
        assert response.status_code == 401
    
    async def test_invalid_token(self, client):
        """Test invalid JWT token handling."""
        response = await client.get(
            "/api/v1/campaigns/",
            headers={"Authorization": "Bearer invalid_token"}
        )
        
        assert response.status_code == 401


class TestAPIErrorHandling:
    """Test API error response format."""
    
    async def test_404_error_format(self, client):
        """Test 404 error response structure."""
        response = await client.get("/api/v1/nonexistent-endpoint")
        
        assert response.status_code == 404
        data = response.json()
        # Should have consistent error format
        assert "detail" in data or "error" in data
    
    async def test_422_validation_error_format(self, client):
        """Test validation error response structure."""
        response = await client.post(
            "/api/v1/campaigns/generate",
            json={"invalid": "data"}
        )
        
        assert response.status_code == 422
        data = response.json()
        # Should have detailed validation errors
        assert "detail" in data


class TestAPIRateLimiting:
    """Test rate limiting (if enabled)."""
    
    @pytest.mark.skip("Rate limiting test requires many requests")
    async def test_rate_limit_triggered(self, client):
        """Test rate limit kicks in after many requests."""
        # Make many rapid requests
        for _ in range(100):
            response = await client.get("/health/ready")
        
        # One of these should eventually hit rate limit
        # This is a basic test - real rate limiting may need tuning
