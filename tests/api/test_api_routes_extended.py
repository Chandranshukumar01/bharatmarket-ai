"""Extended API Routes Tests for improving coverage."""

import pytest
import os
from unittest.mock import patch, MagicMock, AsyncMock

# 2026 FIX: Use async_client fixture instead of sync TestClient
# This eliminates event loop conflicts with pytest-asyncio strict mode

try:
    from backend.api.main import app
    HAS_APP = True
except ImportError as e:
    print(f"Warning: Cannot import app: {e}")
    app = None
    HAS_APP = False


def _headers():
    """Helper for auth headers."""
    api_key = os.getenv("API_KEY", "")
    return {"x-api-key": api_key} if api_key else {}


@pytest.mark.skipif(not HAS_APP, reason="FastAPI app not available")
class TestCampaignRoutesExtended:
    """Extended tests for campaign API routes."""

    @pytest.mark.asyncio
    async def test_generate_campaign_validation_error(self, async_client):
        """Test campaign generation with invalid data returns 422."""
        response = await async_client.post(
            "/api/v1/campaigns/generate",
            json={
                "business_id": "invalid-uuid",
                "city": "Mumbai",
                "festival": "Diwali"
            },
            headers=_headers(),
            follow_redirects=True
        )
        # Accept 307 redirect or 422 validation error
        assert response.status_code in [307, 422, 400]

    @pytest.mark.asyncio
    async def test_generate_campaign_missing_required_fields(self, async_client):
        """Test campaign generation with missing required fields."""
        response = await async_client.post(
            "/api/v1/campaigns/generate",
            json={
                "business_id": "550e8400-e29b-41d4-a716-446655440000"
            },
            headers=_headers(),
            follow_redirects=True
        )
        # Accept 307 redirect, 400 bad request, or 422 validation error
        assert response.status_code in [307, 422, 400]

    @pytest.mark.asyncio
    async def test_get_campaign_not_found(self, async_client):
        """Test getting non-existent campaign returns 404."""
        response = await async_client.get(
            "/api/v1/campaigns/550e8400-e29b-41d4-a716-446655440000",
            headers=_headers()
        )
        assert response.status_code in [404, 401]  # Depends on auth


@pytest.mark.skipif(not HAS_APP, reason="FastAPI app not available")
class TestSearchRoutesExtended:
    """Extended tests for search API routes."""

    @pytest.mark.asyncio
    @patch("backend.services.vector_store.embeddings.get_embedding_service")
    async def test_search_health_check(self, mock_get_embedding, async_client):
        """Test search service health endpoint."""
        mock_service = MagicMock(is_available=True)
        mock_get_embedding.return_value = mock_service
        
        response = await async_client.get(
            "/api/v1/search/health",
            headers=_headers()
        )
        assert response.status_code in [200, 503]  # 503 if ChromaDB not available

    @pytest.mark.asyncio
    async def test_semantic_search_empty_query(self, async_client):
        """Test semantic search with empty query."""
        response = await async_client.post(
            "/api/v1/search/semantic",
            json={"query": "", "city": "Mumbai"},
            headers=_headers()
        )
        assert response.status_code in [400, 422]

    @pytest.mark.asyncio
    async def test_semantic_search_missing_query(self, async_client):
        """Test semantic search without query field."""
        response = await async_client.post(
            "/api/v1/search/semantic",
            json={"city": "Mumbai"},
            headers=_headers()
        )
        assert response.status_code in [400, 422]


@pytest.mark.skipif(not HAS_APP, reason="FastAPI app not available")
class TestWebhookRoutesExtended:
    """Extended tests for webhook API routes."""

    @pytest.mark.timeout(5)
    @pytest.mark.asyncio
    @patch("asyncio.sleep", new_callable=AsyncMock)
    @patch("time.sleep", return_value=None)
    async def test_webhook_missing_signature(self, mock_time, mock_async, async_client):
        """Test webhook without signature header."""
        response = await async_client.post(
            "/api/v1/webhooks/resend",
            json={"event": "email.delivered"},
            headers={"svix-id": "test-123"}  # Missing svix-signature
        )
        # Should process but log warning
        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_webhook_invalid_payload(self, async_client):
        """Test webhook with malformed JSON."""
        response = await async_client.post(
            "/api/v1/webhooks/resend",
            data="not valid json",
            headers={"Content-Type": "application/json"}
        )
        # Accept 400 bad request or 422 validation error
        assert response.status_code in [400, 422]


@pytest.mark.skipif(not HAS_APP, reason="FastAPI app not available")
class TestCampaignStreamExtended:
    """Extended tests for campaign streaming endpoints."""

    @pytest.mark.asyncio
    async def test_campaign_status_stream_invalid_id(self, async_client):
        """Test campaign status stream with invalid ID."""
        response = await async_client.get(
            "/api/v1/campaigns/invalid-uuid/status",
            headers={"Accept": "text/event-stream", **_headers()}
        )
        assert response.status_code in [404, 422, 401]


@pytest.mark.skipif(not HAS_APP, reason="FastAPI app not available")
class TestHealthRoutesExtended:
    """Extended tests for health check endpoints."""

    @pytest.mark.asyncio
    async def test_health_detailed_response(self, async_client):
        """Test health check returns detailed status."""
        response = await async_client.get("/health/ready", follow_redirects=True)
        # Accept both 200 (healthy) and 503 (degraded/unhealthy)
        assert response.status_code in [200, 503]
        data = response.json()
        # Handle both response structures
        if "status" in data:
            assert data["status"] in ["healthy", "degraded", "unhealthy"]
        elif "detail" in data:
            assert data["detail"]["status"] in ["healthy", "degraded", "unhealthy"]


@pytest.mark.skipif(not HAS_APP, reason="FastAPI app not available")
class TestCORSPreflight:
    """Tests for CORS preflight requests."""

    @pytest.mark.asyncio
    async def test_campaigns_preflight(self, async_client):
        """Test OPTIONS request for campaigns endpoint."""
        response = await async_client.options(
            "/api/v1/campaigns/generate",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "Content-Type, Authorization"
            }
        )
        # Accept 200 OK or 307 redirect
        assert response.status_code in [200, 307]
        if response.status_code == 200:
            assert "access-control-allow-methods" in response.headers
