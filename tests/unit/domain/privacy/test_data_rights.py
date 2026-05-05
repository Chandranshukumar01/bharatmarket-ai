"""Unit Tests: Data Principal rights implementation for DPDP Act 2023.

BEHAVIORS COVERED:
- Right to Access (Section 12.1)
- Right to Correction (Section 12.2)
- Right to Erasure (Section 12.3)
- Right to Grievance (Section 12.4)
"""

from unittest.mock import AsyncMock, patch

import pytest
from pydantic import ValidationError

from apps.backend.infrastructure.privacy.data_rights import (
    DataPrincipalRightsService,
    GrievanceOfficer,
    GrievanceRequest,
)


class TestGrievanceRequest:
    """Tests for GrievanceRequest model."""

    def test_valid_grievance_request(self):
        """BEHAVIOR_ID: PRIV_152
        Valid grievance request initialization."""
        request = GrievanceRequest(
            user_id="user_123",
            category="access",
            description="Cannot access my data",
            contact_email="user@example.com",
        )
        assert request.user_id == "user_123"
        assert request.category == "access"

    def test_invalid_email_rejected(self):
        """BEHAVIOR_ID: PRIV_153
        Invalid email rejects request initialization."""
        with pytest.raises(ValidationError):
            GrievanceRequest(
                user_id="user_123",
                category="access",
                description="Test",
                contact_email="invalid-email",
            )


class TestDataPrincipalRightsService:
    """Tests for DataPrincipalRightsService."""

    @pytest.fixture
    def service(self):
        return DataPrincipalRightsService()

    @pytest.mark.asyncio
    async def test_access_returns_export_structure(self, service):
        """BEHAVIOR_ID: PRIV_154
        Access right returns valid export data structure."""
        with patch("apps.backend.core.persistence.service.get_user_data_summary") as mock_get:
            mock_get.return_value = {"campaigns_count": 5}
            result = await service.right_to_access("user_123")

            assert "user_id" in result
            assert "export_reference_id" in result
            assert result["status"] == "complete"

    @pytest.mark.asyncio
    async def test_access_handles_missing_data(self, service):
        """BEHAVIOR_ID: PRIV_155
        Access right handles missing user data gracefully."""
        with patch("apps.backend.core.persistence.service.get_user_data_summary") as mock_get:
            mock_get.return_value = None
            result = await service.right_to_access("user_123")

            assert result["status"] == "partial"
            assert result["data_summary"]["error"] == "data_unavailable"

    @pytest.mark.asyncio
    async def test_correction_updates_data(self, service):
        """BEHAVIOR_ID: PRIV_156
        Correction right triggers update in repository."""
        with patch.object(service, "_update_user_data", new_callable=AsyncMock) as mock_update:
            result = await service.right_to_correction("user_123", {"name": "New Name"})
            assert result is True
            mock_update.assert_called_once_with("user_123", "name", "New Name")

    @pytest.mark.asyncio
    async def test_erasure_cascades_properly(self, service):
        """BEHAVIOR_ID: PRIV_157
        Erasure right triggers deletion in repository."""
        with (
            patch(
                "apps.backend.core.persistence.service.delete_user_data", new_callable=AsyncMock
            ) as mock_p,
            patch(
                "apps.backend.domain.analytics.store.delete_user_analytics", new_callable=AsyncMock
            ) as mock_a,
            patch.object(service, "_withdraw_all_consents", new_callable=AsyncMock) as mock_c,
        ):
            result = await service.right_to_erasure("user_123")
            assert result is True
            mock_p.assert_called_once()
            mock_a.assert_called_once()
            mock_c.assert_called_once()

    @pytest.mark.asyncio
    async def test_grievance_returns_ticket(self, service):
        """BEHAVIOR_ID: PRIV_158
        Grievance submission returns valid ticket ID."""
        complaint = GrievanceRequest(
            user_id="user_123",
            category="access",
            description="Test",
            contact_email="test@example.com",
        )
        with patch(
            "apps.backend.core.persistence.service.save_grievance_ticket", new_callable=AsyncMock
        ) as mock_save:
            mock_save.return_value = True
            result = await service.right_to_grievance(complaint)
            assert result.startswith("GRV-")


class TestGrievanceOfficer:
    """Tests for GrievanceOfficer."""

    @pytest.fixture
    def officer(self):
        return GrievanceOfficer()

    def test_officer_info(self, officer):
        """BEHAVIOR_ID: PRIV_159
        Grievance officer contact info is correct."""
        info = officer.get_contact_info()
        assert info["email"] == "dpo@bharatmarket.ai"
        assert "30 days" in info["response_sla"]

    def test_escalation_threshold(self, officer):
        """BEHAVIOR_ID: PRIV_160
        Escalation threshold is correct."""
        assert officer.get_escalation_threshold() == 24

    def test_generate_id(self, officer):
        """BEHAVIOR_ID: PRIV_161
        Grievance ID generation format is correct."""
        id1 = officer.generate_grievance_id()
        assert id1.startswith("GRV-")
