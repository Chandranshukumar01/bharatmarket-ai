"""Extended API Routes Tests for improving coverage."""

import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock, AsyncMock

try:
    from backend.api.main import app
    HAS_APP = True
except ImportError as e:
    print(f"Warning: Cannot import app: {e}")
    app = None
    HAS_APP = False


@pytest.mark.skipif(not HAS_APP, reason="FastAPI app not available")
class TestCampaignRoutesExtended:
    """Extended tests for campaign API routes."""

    def test_generate_campaign_validation_error(self):
        """Test campaign generation with invalid data returns 422."""
        client = TestClient(app)
        response = client.post(
            "/api/v1/campaigns",
            json={
                "business_id": "invalid-uuid",
                "city": "Mumbai",
                "festival": "Diwali"
            }
        )
        assert response.status_code == 422

    def test_generate_campaign_missing_required_fields(self):
        """Test campaign generation with missing required fields."""
        client = TestClient(app)
        response = client.post(
            "/api/v1/campaigns",
            json={
                "business_id": "550e8400-e29b-41d4-a716-446655440000"
            }
        )
        assert response.status_code == 422

    def test_get_campaign_not_found(self):
        """Test getting non-existent campaign returns 404."""
        client = TestClient(app)
        response = client.get("/api/v1/campaigns/550e8400-e29b-41d4-a716-446655440000")
        assert response.status_code in [404, 401]  # Depends on auth


@pytest.mark.skipif(not HAS_APP, reason="FastAPI app not available")
class TestSearchRoutesExtended:
    """Extended tests for search API routes."""

    @patch("backend.services.vector_store.embeddings.get_container")
    def test_search_health_check(self, mock_container):
        """Test search service health endpoint."""
        mock_c = MagicMock()
        mock_c.get.return_value = MagicMock(is_available=True)
        mock_container.return_value = mock_c
        
        client = TestClient(app)
        response = client.get("/api/v1/search/health")
        assert response.status_code in [200, 503]  # 503 if ChromaDB not available

    def test_semantic_search_empty_query(self):
        """Test semantic search with empty query."""
        client = TestClient(app)
        response = client.post(
            "/api/v1/search/semantic",
            json={"query": "", "city": "Mumbai"}
        )
        assert response.status_code == 422

    def test_semantic_search_missing_query(self):
        """Test semantic search without query field."""
        client = TestClient(app)
        response = client.post(
            "/api/v1/search/semantic",
            json={"city": "Mumbai"}
        )
        assert response.status_code == 422


@pytest.mark.skipif(not HAS_APP, reason="FastAPI app not available")
class TestWebhookRoutesExtended:
    """Extended tests for webhook API routes."""

    @pytest.mark.timeout(5)
    @patch("asyncio.sleep", new_callable=AsyncMock)
    @patch("time.sleep", return_value=None)
    def test_webhook_missing_signature(self, mock_time, mock_async):
        """Test webhook without signature header."""
        client = TestClient(app)
        response = client.post(
            "/api/v1/webhooks/resend",
            json={"event": "email.delivered"},
            headers={"svix-id": "test-123"}  # Missing svix-signature
        )
        # Should process but log warning
        assert response.status_code == 200

    def test_webhook_invalid_payload(self):
        """Test webhook with malformed JSON."""
        client = TestClient(app)
        response = client.post(
            "/api/v1/webhooks/resend",
            data="not valid json",
            headers={"Content-Type": "application/json"}
        )
        assert response.status_code == 422


@pytest.mark.skipif(not HAS_APP, reason="FastAPI app not available")
class TestCampaignStreamExtended:
    """Extended tests for campaign streaming endpoints."""

    def test_campaign_status_stream_invalid_id(self):
        """Test campaign status stream with invalid ID."""
        client = TestClient(app)
        response = client.get(
            "/api/v1/campaigns/invalid-uuid/status",
            headers={"Accept": "text/event-stream"}
        )
        assert response.status_code in [404, 422, 401]


@pytest.mark.skipif(not HAS_APP, reason="FastAPI app not available")
class TestHealthRoutesExtended:
    """Extended tests for health check endpoints."""

    def test_health_detailed_response(self):
        """Test health check returns detailed status."""
        client = TestClient(app)
        response = client.get("/health")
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

    def test_campaigns_preflight(self):
        """Test OPTIONS request for campaigns endpoint."""
        client = TestClient(app)
        response = client.options("/api/v1/campaigns")
        assert response.status_code == 200
        assert "access-control-allow-methods" in response.headers
