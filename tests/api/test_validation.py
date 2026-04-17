"""Unit tests for API route validation and error handling.

Tests common patterns across all API routes.
"""

import pytest
from fastapi.testclient import TestClient
from httpx import AsyncClient
from unittest.mock import patch


@pytest.mark.asyncio
class TestAPIValidation:
    """Test API input validation across routes."""
    
    async def test_missing_required_fields(self, async_client):
        """Test validation of missing required fields."""
        response = await async_client.post(
            "/api/v1/campaigns/generate",
            json={}  # Empty body
        )
        
        assert response.status_code == 422
        data = response.json()
        assert "detail" in data
    
    async def test_invalid_city(self, async_client):
        """Test validation of invalid city."""
        response = await async_client.post(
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
    
    async def test_negative_budget(self, async_client):
        """Test validation of negative budget."""
        response = await async_client.post(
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
    
    async def test_zero_budget(self, async_client):
        """Test validation of zero budget."""
        response = await async_client.post(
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


@pytest.mark.asyncio
class TestAPIAuthentication:
    """Test authentication requirements."""
    
    async def test_public_endpoint_no_auth(self, async_client):
        """Test public endpoints accessible without auth."""
        response = await async_client.get("/health/ready")
        
        assert response.status_code == 200
    
    async def test_protected_endpoint_no_auth(self, async_client):
        """Test protected endpoints require auth."""
        # Remove the test token to simulate unauthenticated request
        if "x-test-token" in async_client.headers:
            del async_client.headers["x-test-token"]
            
        response = await async_client.post(
            "/api/v1/campaigns/generate", 
            json={
                "city": "jaipur",
                "business_type": "jewelry",
                "festival": "diwali_2024",
                "budget": 25000
            }
        )
        
        # Should require authentication
        assert response.status_code == 401
    
    async def test_invalid_token(self, async_client):
        """Test invalid JWT token handling."""
        # Remove the test token so only the invalid Bearer token is checked
        if "x-test-token" in async_client.headers:
            del async_client.headers["x-test-token"]
            
        response = await async_client.post(
            "/api/v1/campaigns/generate",
            json={
                "city": "jaipur",
                "business_type": "jewelry",
                "festival": "diwali_2024",
                "budget": 25000
            },
            headers={"Authorization": "Bearer invalid_token"}
        )
        
        assert response.status_code == 401


@pytest.mark.asyncio
class TestAPIErrorHandling:
    """Test API error response format."""
    
    async def test_404_error_format(self, async_client):
        """Test 404 error response structure."""
        response = await async_client.get("/api/v1/nonexistent-endpoint")
        
        assert response.status_code == 404
        data = response.json()
        # Should have consistent error format
        assert "detail" in data or "error" in data
    
    async def test_422_validation_error_format(self, async_client):
        """Test validation error response structure."""
        response = await async_client.post(
            "/api/v1/campaigns/generate",
            json={"invalid": "data"}
        )
        
        assert response.status_code == 422
        data = response.json()
        # Should have detailed validation errors
        assert "detail" in data


@pytest.mark.asyncio
class TestAPIRateLimiting:
    """Test rate limiting (if enabled)."""
    
    @pytest.mark.skip("Rate limiting test requires many requests")
    async def test_rate_limit_triggered(self, async_client):
        """Test rate limit kicks in after many requests."""
        # Make many rapid requests
        for _ in range(100):
            response = await async_client.get("/health/ready")
        
        # One of these should eventually hit rate limit
        # This is a basic test - real rate limiting may need tuning
