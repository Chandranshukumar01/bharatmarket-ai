"""Targeted coverage for data_principal_rights.py (currently 24%)."""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from backend.services.data_principal_rights import DataPrincipalRightsService, GrievanceRequest


class TestDataPrincipalRightsCoverage:

    @pytest.mark.asyncio
    async def test_right_to_access_returns_structure(self):
        service = DataPrincipalRightsService()
        with patch(
            "backend.services.persistence.get_user_data_summary",
            new_callable=AsyncMock,
            return_value={
                "campaigns_count": 3,
                "latest_activity": "2026-03-01",
                "data_retention_days": 365
            }
        ):
            result = await service.right_to_access("user_001")
        assert result["user_id"] == "user_001"
        assert "data_summary" in result
        assert result["status"] == "complete"

    @pytest.mark.asyncio
    async def test_right_to_access_no_data(self):
        service = DataPrincipalRightsService()
        with patch(
            "backend.services.persistence.get_user_data_summary",
            new_callable=AsyncMock,
            return_value=None
        ):
            result = await service.right_to_access("user_no_data")
        assert result is not None
        assert result["user_id"] == "user_no_data"
        assert result["status"] == "partial"

    @pytest.mark.asyncio
    async def test_right_to_correction_success(self):
        service = DataPrincipalRightsService()
        corrections = {"name": "Sharma", "email": "sharma@example.com"}
        with patch.object(service, '_update_user_data',
                          new_callable=AsyncMock, return_value=None):
            result = await service.right_to_correction("user_001", corrections)
        assert result is True

    @pytest.mark.asyncio
    async def test_right_to_erasure_success(self):
        service = DataPrincipalRightsService()
        with patch(
            "backend.services.persistence.delete_user_data",
            new_callable=AsyncMock, return_value=True
        ), patch(
            "backend.services.analytics_store.delete_user_analytics",
            new_callable=AsyncMock, return_value=True
        ), patch(
            "backend.services.consent_manager.consent_manager.withdraw_consent",
            new_callable=AsyncMock, return_value=True
        ):
            result = await service.right_to_erasure("user_001")
        assert result is True

    @pytest.mark.asyncio
    async def test_right_to_erasure_partial_failure_continues(self):
        service = DataPrincipalRightsService()
        # Persistence fails but analytics should still be attempted
        with patch(
            "backend.services.persistence.delete_user_data",
            new_callable=AsyncMock,
            side_effect=Exception("DB error")
        ), patch(
            "backend.services.analytics_store.delete_user_analytics",
            new_callable=AsyncMock, return_value=True
        ), patch(
            "backend.services.consent_manager.consent_manager.withdraw_consent",
            new_callable=AsyncMock, return_value=True
        ):
            result = await service.right_to_erasure("user_001")
            # result is False if errors list is not empty
            assert result is False

    @pytest.mark.asyncio
    async def test_right_to_grievance_returns_id(self):
        service = DataPrincipalRightsService()
        complaint = GrievanceRequest(
            user_id="user_001",
            category="access",
            description="I cannot access my data.",
            contact_email="user@example.com"
        )
        with patch(
            "backend.services.persistence.save_grievance_ticket",
            new_callable=AsyncMock, return_value=True
        ):
            result = await service.right_to_grievance(complaint)
        assert isinstance(result, str)
        assert result.startswith("GRV-")

    @pytest.mark.asyncio
    async def test_update_user_data_covers_internal_path(self):
        service = DataPrincipalRightsService()
        with patch(
            "backend.services.db.get_async_session"
        ) as mock_s:
            mock_session = AsyncMock()
            mock_session.__aenter__ = AsyncMock(return_value=mock_session)
            mock_session.__aexit__ = AsyncMock(return_value=False)
            mock_session.execute = AsyncMock()
            mock_session.commit = AsyncMock()
            mock_s.return_value = mock_session
            
            # This should cover the UUID and non-UUID paths
            await service._update_user_data("user_001", "name", "New Name")
            import uuid
            await service._update_user_data(uuid.uuid4(), "name", "New Name")

    @pytest.mark.asyncio
    async def test_store_complaint_internal(self):
        service = DataPrincipalRightsService()
        complaint = GrievanceRequest(
            user_id="user_001",
            category="access",
            description="I cannot access my data.",
            contact_email="user@example.com"
        )
        with patch(
            "backend.services.db.get_async_session"
        ) as mock_s:
            mock_session = AsyncMock()
            mock_session.__aenter__ = AsyncMock(return_value=mock_session)
            mock_session.__aexit__ = AsyncMock(return_value=False)
            mock_s.return_value = mock_session
            
            await service._store_complaint("GRV-123", complaint)
            assert mock_session.add.called
            assert mock_session.commit.called
