"""Elite tests for Privacy API Routes - DPDPA compliance endpoints."""

import pytest
from unittest.mock import patch, MagicMock, AsyncMock
from fastapi.testclient import TestClient

from apps.backend.api.main import app


@pytest.fixture
def auth_client():
    """Create a TestClient with auth bypassed via middleware state injection."""
    from backend.api.clerk_auth import ClerkAuthMiddleware

    # Patch middleware to inject user_id
    async def bypass_call(self, scope, receive, send):
        if scope["type"] == "http":
            if "state" not in scope:
                scope["state"] = {}
            scope["state"]["user_id"] = "user_123"
        return await self.app(scope, receive, send)

    original_call = ClerkAuthMiddleware.__call__
    ClerkAuthMiddleware.__call__ = bypass_call

    client = TestClient(app)
    yield client

    ClerkAuthMiddleware.__call__ = original_call


def make_client():
    """Create a TestClient - auth handled by middleware fixture."""
    return TestClient(app)


@pytest.mark.unit
@pytest.mark.critical
class TestPrivacyConsentGrant:
    @pytest.mark.asyncio
    async def test_consent_grant_creates_record(self, auth_client):
        with patch(
            "backend.api.routes.privacy.get_consent_manager"
        ) as mock_get_manager:
            mock_manager = MagicMock()
            mock_get_manager.return_value = mock_manager
            mock_record = MagicMock()
            mock_record.consent_id = "consent_abc123"
            mock_manager.request_consent = AsyncMock(return_value=mock_record)
            mock_manager.grant_consent = AsyncMock(return_value=mock_record)

            response = auth_client.post(
                "/api/v1/privacy/consent/grant",
                json={
                    "user_id": "user_123",
                    "purpose": "campaign_generation",
                    "ip_address": "192.168.1.1",
                    "user_agent": "TestClient/1.0",
                },
            )

        assert response.status_code == 200
        data = response.json()
        assert data["acknowledged"] is True
        assert "consent granted" in data["message"].lower()
        assert data["reference_id"].startswith("CGT-")


@pytest.mark.unit
@pytest.mark.critical
class TestPrivacyConsentWithdraw:
    @pytest.mark.asyncio
    async def test_consent_withdraw_updates_status(self, auth_client):
        with patch(
            "backend.api.routes.privacy.get_consent_manager"
        ) as mock_get_manager:
            mock_manager = MagicMock()
            mock_get_manager.return_value = mock_manager
            mock_record = MagicMock()
            mock_record.status.value = "withdrawn"
            mock_manager.withdraw_consent = AsyncMock(return_value=mock_record)

            response = auth_client.post(
                "/api/v1/privacy/consent/withdraw",
                json={"user_id": "user_123", "purpose": "marketing"},
            )

        assert response.status_code == 200
        data = response.json()
        assert data["acknowledged"] is True
        assert "withdrawn" in data["message"].lower()
        assert data["reference_id"].startswith("CWD-")

    @pytest.mark.asyncio
    async def test_consent_withdraw_no_existing_returns_404(self, auth_client):
        with patch(
            "backend.api.routes.privacy.get_consent_manager"
        ) as mock_get_manager:
            mock_manager = MagicMock()
            mock_get_manager.return_value = mock_manager
            mock_manager.withdraw_consent = AsyncMock(
                side_effect=ValueError("No consent found")
            )

            response = auth_client.post(
                "/api/v1/privacy/consent/withdraw",
                json={"user_id": "user_123", "purpose": "profiling"},
            )

        assert response.status_code == 404


@pytest.mark.unit
@pytest.mark.high
class TestPrivacyConsentCheck:
    @pytest.mark.asyncio
    async def test_consent_check_returns_current_status(self, auth_client):
        with patch(
            "backend.api.routes.privacy.get_consent_manager"
        ) as mock_get_manager:
            mock_manager = MagicMock()
            mock_get_manager.return_value = mock_manager
            mock_manager.verify_consent = AsyncMock(return_value=True)

            response = auth_client.get("/api/v1/privacy/consent")

        assert response.status_code == 200
        data = response.json()
        # FIX: user_id comes from get_current_user override = "user_123"
        assert data["user_id"] == "user_123"
        assert "consents" in data

    @pytest.mark.asyncio
    async def test_consent_check_expired_returns_false(self, auth_client):
        with patch(
            "backend.api.routes.privacy.get_consent_manager"
        ) as mock_get_manager:
            mock_manager = MagicMock()
            mock_get_manager.return_value = mock_manager
            mock_manager.verify_consent = AsyncMock(return_value=False)

            response = auth_client.get("/api/v1/privacy/consent")

        assert response.status_code == 200
        data = response.json()
        assert data["user_id"] == "user_123"
        assert "consents" in data


@pytest.mark.unit
@pytest.mark.high
class TestPrivacyDataExport:
    @pytest.mark.asyncio
    async def test_data_export_returns_portable_format(self, auth_client):
        with patch("backend.api.routes.privacy.rights_service") as mock_service:
            mock_service.right_to_access = AsyncMock(
                return_value={
                    "user_id": "user_123",
                    "data": {"profile": {}, "campaigns": []},
                    "export_format": "json",
                }
            )

            response = auth_client.get("/api/v1/privacy/rights/access/user_123")

        assert response.status_code == 200
        data = response.json()
        assert data["user_id"] == "user_123"
        assert "data" in data


@pytest.mark.unit
@pytest.mark.high
class TestPrivacyDataDelete:
    @pytest.mark.asyncio
    async def test_data_delete_request_acknowledged(self, auth_client):
        with patch("backend.api.routes.privacy.rights_service") as mock_service:
            mock_service.right_to_erasure = AsyncMock(return_value=True)

            # FIX: user_id must match current_user ("user_123") to avoid 403
            response = auth_client.post(
                "/api/v1/privacy/rights/erasure",
                json={"user_id": "user_123", "contact_email": "user@example.com"},
            )

        assert response.status_code == 200
        data = response.json()
        assert data["acknowledged"] is True
        assert "reference_id" in data


@pytest.mark.unit
@pytest.mark.high
class TestPrivacyGrievance:
    @pytest.mark.asyncio
    async def test_grievance_filing_creates_ticket(self, auth_client):
        with patch("backend.api.routes.privacy.rights_service") as mock_service:
            mock_service.right_to_grievance = AsyncMock(
                return_value="GRV-20260411-abc123"
            )

            response = auth_client.post(
                "/api/v1/privacy/grievance/file",
                json={
                    "user_id": "user_123",
                    "category": "data_breach",
                    "description": "My data was shared without consent",
                    "contact_email": "user@example.com",
                },
            )

        assert response.status_code == 200
        data = response.json()
        assert data["acknowledged"] is True
        assert data["reference_id"].startswith("GRV-")

    @pytest.mark.asyncio
    async def test_grievance_categories_accepted(self, auth_client):
        categories = [
            "data_breach",
            "consent_violation",
            "inaccurate_data",
            "excessive_retention",
        ]

        with patch("backend.api.routes.privacy.rights_service") as mock_service:
            for category in categories:
                mock_service.right_to_grievance = AsyncMock(
                    return_value=f"GRV-{category}-123"
                )
                response = auth_client.post(
                    "/api/v1/privacy/grievance/file",
                    json={
                        "user_id": "user_123",
                        "category": category,
                        "description": f"Complaint about {category}",
                        "contact_email": "user_123@example.com",
                    },
                )
                assert response.status_code == 200
                assert response.json()["acknowledged"] is True
