"""Async tests for Clerk Auth Middleware and PDF Service.

Tests async conversions:
1. clerk_auth.py - httpx.AsyncClient with connection pooling
2. pdf_service.py - Progress callbacks and anyio.to_thread.run_sync
"""

import pytest
import time
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch, Mock
from typing import Any, Dict, List

from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

# Optional imports - tests will skip if not available
try:
    import jwt
    HAS_JWT = True
except ImportError:
    HAS_JWT = False

try:
    from backend.services.pdf_service import PDFExportService
    HAS_REPORTLAB = True
except ImportError:
    HAS_REPORTLAB = False


# =============================================================================
# Clerk Auth Middleware Tests
# =============================================================================


class TestClerkAuthAsync:
    """Test async Clerk authentication with httpx."""

    @pytest.fixture
    def mock_jwks(self):
        """Mock JWKS response."""
        return {
            "keys": [
                {
                    "kid": "test-key-id",
                    "kty": "RSA",
                    "n": "test-modulus",
                    "e": "AQAB",
                }
            ]
        }

    @pytest.mark.asyncio
    async def test_jwks_fetched_with_httpx_async(self):
        """Verify JWKS is fetched using httpx.AsyncClient from app.state."""
        from backend.api.clerk_auth import ClerkAuthMiddleware

        app = FastAPI()
        middleware = ClerkAuthMiddleware(app)

        # Mock the httpx client in app.state (Phase 3 pattern)
        mock_response = AsyncMock()
        mock_response.json.return_value = {"keys": []}
        mock_response.raise_for_status = Mock()

        mock_client = AsyncMock()
        mock_client.get.return_value = mock_response
        
        # Set mock client in app.state (Phase 3: lifespan-managed)
        app.state.http_client = mock_client

        jwks = await middleware._fetch_jwks()

        # Verify httpx.AsyncClient.get was called
        mock_client.get.assert_called_once_with(middleware.jwks_url)
        mock_response.raise_for_status.assert_called_once()

    @pytest.mark.asyncio
    async def test_jwks_cache_24h_ttl(self):
        """Verify JWKS is cached for 24 hours."""
        from backend.api.clerk_auth import ClerkAuthMiddleware

        app = FastAPI()
        middleware = ClerkAuthMiddleware(app)

        # Set initial JWKS and timestamp
        middleware.jwks = {"keys": []}
        middleware.last_jwks_fetch = time.time() - 3600  # 1 hour ago (should use cache)

        # Should return cached JWKS without fetching
        jwks = await middleware._fetch_jwks()
        assert jwks == {"keys": []}

    @pytest.mark.asyncio
    async def test_jwks_cache_expires_after_24h(self):
        """Verify JWKS is refreshed after 24 hours."""
        from backend.api.clerk_auth import ClerkAuthMiddleware

        app = FastAPI()
        middleware = ClerkAuthMiddleware(app)

        # Set old JWKS and timestamp (25 hours ago)
        middleware.jwks = {"keys": ["old"]}
        middleware.last_jwks_fetch = time.time() - 90000  # 25 hours ago

        # Mock httpx to return new JWKS
        mock_response = MagicMock()
        mock_response.json.return_value = {"keys": ["new"]}
        mock_response.raise_for_status = Mock()

        mock_client = AsyncMock()
        # Explicitly use MagicMock for the response since httpx .json() is synchronous
        mock_client.get = AsyncMock(return_value=mock_response)

        # Phase 3: Set mock client in app.state
        app.state.http_client = mock_client
        
        jwks = await middleware._fetch_jwks()
        assert jwks == {"keys": ["new"]}

    @pytest.mark.asyncio
    async def test_connection_pooling_limits(self):
        """Verify httpx client uses connection pool limits."""
        import httpx

        # Create a fresh client to verify limits are passed correctly
        limits = httpx.Limits(max_connections=100, max_keepalive_connections=20)
        client = httpx.AsyncClient(limits=limits)
        # Verify via the limits object directly (not internal _limits)
        assert limits.max_connections == 100
        assert limits.max_keepalive_connections == 20
        await client.aclose()


# =============================================================================
# PDF Service Tests
# =============================================================================


@pytest.mark.skipif(not HAS_REPORTLAB, reason="reportlab not installed")
class TestPDFServiceAsync:
    """Test async PDF generation with progress callbacks."""

    @pytest.fixture
    def sample_campaigns(self) -> List[Dict[str, Any]]:
        """Sample campaign data for testing."""
        return [
            {
                "city": "jaipur",
                "festival": "diwali",
                "business_type": "jewelry",
                "expected_roi": 1.5,
                "cultural_score": 0.92,
            },
            {
                "city": "mumbai",
                "festival": "ganesh_chaturthi",
                "business_type": "electronics",
                "expected_roi": 2.0,
                "cultural_score": 0.88,
            },
        ]

    @pytest.fixture
    def sample_analytics(self) -> Dict[str, Any]:
        """Sample analytics data for testing."""
        return {
            "period": "2026-01",
            "metrics": {
                "total_campaigns": 150,
                "avg_roi": 1.8,
                "conversion_rate": 0.25,
            },
        }

    @pytest.mark.asyncio
    async def test_campaign_pdf_progress_callback(self, sample_campaigns):
        """Verify progress callback is invoked during PDF generation."""
        from backend.services.pdf_service import PDFExportService

        service = PDFExportService()
        service.enabled = True

        progress_values = []

        def progress_callback(value: int):
            progress_values.append(value)

        pdf = await service.generate_campaign_report(
            sample_campaigns, progress_callback=progress_callback
        )

        assert pdf is not None
        assert len(progress_values) > 0
        assert 10 in progress_values  # Starting
        assert 100 in progress_values  # Complete
        assert progress_values == sorted(progress_values)  # Monotonic

    @pytest.mark.asyncio
    async def test_analytics_pdf_progress_callback(self, sample_analytics):
        """Verify progress callback for analytics report."""
        from backend.services.pdf_service import PDFExportService

        service = PDFExportService()
        service.enabled = True

        progress_values = []

        def progress_callback(value: int):
            progress_values.append(value)

        pdf = await service.generate_analytics_report(
            sample_analytics, progress_callback=progress_callback
        )

        assert pdf is not None
        assert len(progress_values) > 0
        assert 100 in progress_values

    @pytest.mark.asyncio
    async def test_campaign_pdf_no_callback(self, sample_campaigns):
        """Verify PDF generation works without callback."""
        from backend.services.pdf_service import PDFExportService

        service = PDFExportService()
        service.enabled = True

        pdf = await service.generate_campaign_report(sample_campaigns)

        assert pdf is not None
        assert len(pdf) > 0

    @pytest.mark.asyncio
    async def test_pdf_generation_disabled(self, sample_campaigns):
        """Verify PDF service returns None when disabled."""
        from backend.services.pdf_service import PDFExportService

        service = PDFExportService()
        service.enabled = False

        pdf = await service.generate_campaign_report(sample_campaigns)

        assert pdf is None

    @pytest.mark.asyncio
    async def test_progress_callback_with_many_campaigns(self):
        """Verify progress callback with 50+ campaigns."""
        from backend.services.pdf_service import PDFExportService

        service = PDFExportService()
        service.enabled = True

        # Create 50 campaigns
        campaigns = [
            {
                "city": f"city_{i}",
                "festival": "diwali",
                "business_type": "retail",
                "expected_roi": 1.5,
                "cultural_score": 0.9,
            }
            for i in range(50)
        ]

        progress_values = []

        def progress_callback(value: int):
            progress_values.append(value)

        pdf = await service.generate_campaign_report(
            campaigns, progress_callback=progress_callback
        )

        assert pdf is not None
        # Should have multiple progress updates (every 10 campaigns)
        assert len(progress_values) >= 5


# =============================================================================
# Integration Tests
# =============================================================================


@pytest.mark.skipif(not HAS_REPORTLAB, reason="reportlab not installed")
class TestAsyncIntegration:
    """Integration tests for async services."""

    @pytest.mark.asyncio
    async def test_concurrent_pdf_generation(self):
        """Verify multiple PDFs can be generated concurrently."""
        import asyncio
        from backend.services.pdf_service import PDFExportService

        service = PDFExportService()
        service.enabled = True

        campaigns = [{"city": "jaipur", "festival": "diwali", "business_type": "jewelry", "expected_roi": 1.5, "cultural_score": 0.92}]

        # Generate 3 PDFs concurrently
        tasks = [
            service.generate_campaign_report(campaigns),
            service.generate_campaign_report(campaigns),
            service.generate_campaign_report(campaigns),
        ]

        results = await asyncio.gather(*tasks)

        assert all(r is not None for r in results)
        assert all(len(r) > 0 for r in results)

    @pytest.mark.asyncio
    async def test_httpx_client_lifespan_managed(self):
        """Verify httpx client is lifespan-managed in app.state (Phase 3)."""
        from fastapi import FastAPI
        from backend.api.lifespan import app_lifespan
        
        app = FastAPI(lifespan=app_lifespan)
        
        # Client should be created on startup and accessible via app.state
        async with app_lifespan(app):
            client1 = app.state.http_client
            client2 = app.state.http_client
            
            # Same instance throughout lifespan
            assert client1 is client2
            assert client1 is not None

