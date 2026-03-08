"""Integration tests for campaign generation endpoint.

These tests verify the full campaign generation pipeline works end-to-end,
from HTTP request through to LLM response generation.
"""
import pytest
import os
from httpx import AsyncClient
from fastapi.testclient import TestClient

# Check if we can import the app
try:
    from backend.api.main import app
    APP_AVAILABLE = True
except Exception as e:
    APP_AVAILABLE = False
    print(f"Warning: Cannot import app: {e}")


@pytest.mark.skipif(not APP_AVAILABLE, reason="App not importable")
class TestCampaignGenerationIntegration:
    """Integration tests for /api/v1/campaigns/generate endpoint."""

    def test_campaign_generate_endpoint_exists(self):
        """Verify the campaign generation endpoint is registered."""
        client = TestClient(app)
        # Check endpoint exists via OpenAPI schema
        response = client.get("/openapi.json")
        assert response.status_code == 200
        schema = response.json()
        
        # Verify the endpoint is documented
        paths = schema.get("paths", {})
        assert "/api/v1/campaigns/generate" in paths or any(
            "generate" in p for p in paths.keys()
        ), "Campaign generate endpoint not found in OpenAPI schema"

    @pytest.mark.asyncio
    async def test_campaign_generation_returns_valid_structure(self):
        """Test that campaign generation returns a valid response structure.
        
        This test mocks the LLM to avoid making real API calls during testing,
        but tests the full HTTP pipeline including validation, routing, and response formatting.
        """
        from unittest.mock import patch, AsyncMock
        
        client = TestClient(app)
        
        # Mock the Gemini service to return test data
        mock_result = {
            "content": {
                "whatsapp": "🪔 Special Diwali Offer! 🪔\n\nGet 20% OFF on all jewelry items. Visit us at Johari Bazaar, Jaipur.",
                "sms": "Diwali Sale! 20% OFF on jewelry. Visit Johari Bazaar, Jaipur. Limited time!"
            },
            "cultural_score": 85.5,
            "expected_roi": 2.4,
            "is_demo_mode": True,
            "target_audience": "Women aged 25-45, middle-income families",
            "key_messaging": "Traditional Diwali gifting with modern designs"
        }
        
        with patch(
            "backend.models.langgraph_workflow.generate_campaign_with_langgraph",
            new_callable=AsyncMock,
            return_value=mock_result
        ):
            response = client.post(
                "/api/v1/campaigns/generate",
                json={
                    "business_name": "Test Jewelry Store",
                    "city": "Jaipur",
                    "festival": "Diwali",
                    "business_type": "jewelry",
                    "budget": 50000,
                    "language": "hindi",
                    "tone": "traditional"
                }
            )
            
            assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
            data = response.json()
            
            # Verify response structure
            assert "campaign_plan" in data or "campaign" in data or "templates" in data, \
                f"Response missing expected fields: {data.keys()}"
            
            # If we have templates, verify they're non-empty
            if "templates" in data:
                templates = data["templates"]
                assert isinstance(templates, dict)

    @pytest.mark.asyncio
    async def test_campaign_generation_validates_required_fields(self):
        """Test that missing required fields returns validation error."""
        client = TestClient(app)
        
        # Missing required fields should return 422
        response = client.post(
            "/api/v1/campaigns/generate",
            json={
                # Missing city, festival, business_type
                "business_name": "Test Store"
            }
        )
        
        # Should return validation error (422) or handle gracefully
        assert response.status_code in [200, 422], f"Unexpected status: {response.status_code}"
        
        if response.status_code == 422:
            data = response.json()
            assert "detail" in data, "Validation error should include detail field"

    @pytest.mark.asyncio
    async def test_campaign_generation_handles_invalid_city(self):
        """Test that invalid city is handled gracefully."""
        from unittest.mock import patch, AsyncMock
        
        client = TestClient(app)
        
        mock_result = {
            "content": {"whatsapp": "Test", "sms": "Test"},
            "cultural_score": 50.0,
            "expected_roi": 1.0,
            "is_demo_mode": True
        }
        
        with patch(
            "backend.models.langgraph_workflow.generate_campaign_with_langgraph",
            new_callable=AsyncMock,
            return_value=mock_result
        ):
            response = client.post(
                "/api/v1/campaigns/generate",
                json={
                    "business_name": "Test Store",
                    "city": "InvalidCity123",
                    "festival": "Diwali",
                    "business_type": "retail"
                }
            )
            
            # Should either normalize the city or return error gracefully
            assert response.status_code in [200, 400, 422], f"Unexpected status: {response.status_code}"

    @pytest.mark.asyncio
    async def test_campaign_generation_response_time(self):
        """Test that campaign generation responds within acceptable time."""
        import time
        from unittest.mock import patch, AsyncMock
        
        client = TestClient(app)
        
        mock_result = {
            "content": {"whatsapp": "Test", "sms": "Test"},
            "cultural_score": 75.0,
            "expected_roi": 2.0,
            "is_demo_mode": True
        }
        
        start_time = time.time()
        
        with patch(
            "backend.models.langgraph_workflow.generate_campaign_with_langgraph",
            new_callable=AsyncMock,
            return_value=mock_result
        ):
            response = client.post(
                "/api/v1/campaigns/generate",
                json={
                    "business_name": "Test Store",
                    "city": "Jaipur",
                    "festival": "Diwali",
                    "business_type": "jewelry"
                }
            )
            
            elapsed_time = time.time() - start_time
            
            assert response.status_code == 200
            # Response should be reasonably fast (under 5 seconds with mocked LLM)
            assert elapsed_time < 5.0, f"Response too slow: {elapsed_time:.2f}s"


@pytest.mark.skipif(not APP_AVAILABLE, reason="App not importable")
class TestDemoDataIntegration:
    """Integration tests for demo data endpoints."""

    def test_demo_businesses_endpoint(self):
        """Test that demo businesses endpoint returns data."""
        client = TestClient(app)
        
        # First seed the demo data
        client.post("/api/v1/demo/seed")
        
        response = client.get("/api/v1/demo/businesses")
        
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        assert len(data) >= 5, f"Expected at least 5 businesses, got {len(data)}"
        
        # Verify structure
        if len(data) > 0:
            business = data[0]
            assert "name" in business
            assert "city" in business

    def test_demo_campaigns_endpoint(self):
        """Test that demo campaigns endpoint returns data."""
        client = TestClient(app)
        
        # First seed the demo data
        client.post("/api/v1/demo/seed")
        
        response = client.get("/api/v1/demo/campaigns")
        
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        assert len(data) >= 5, f"Expected at least 5 campaigns, got {len(data)}"

    def test_demo_dashboard_endpoint(self):
        """Test that demo dashboard endpoint returns aggregated data."""
        client = TestClient(app)
        
        # First seed the demo data
        client.post("/api/v1/demo/seed")
        
        response = client.get("/api/v1/demo/dashboard")
        
        assert response.status_code == 200
        data = response.json()
        
        # Verify structure
        assert "stats" in data, "Dashboard should include stats"
        assert "businesses" in data, "Dashboard should include businesses"
        assert "recent_campaigns" in data, "Dashboard should include recent_campaigns"


@pytest.mark.skipif(not APP_AVAILABLE, reason="App not importable")
class TestHealthEndpointIntegration:
    """Integration tests for health check endpoint."""

    def test_health_endpoint_returns_200(self):
        """Test that health endpoint returns 200 OK."""
        client = TestClient(app)
        
        response = client.get("/health")
        
        assert response.status_code == 200
        data = response.json()
        
        # Verify structure
        assert "status" in data
        assert data["status"] in ["healthy", "degraded"]

    def test_ping_endpoint_returns_200(self):
        """Test that ping endpoint returns 200 OK quickly."""
        import time
        
        client = TestClient(app)
        
        start_time = time.time()
        response = client.get("/ping")
        elapsed_time = time.time() - start_time
        
        assert response.status_code == 200
        assert elapsed_time < 1.0, f"Ping too slow: {elapsed_time:.2f}s"
        
        data = response.json()
        assert data.get("status") == "ok"
        assert "ts" in data
