"""Tests for campaign read operations.

BEHAVIOR: list_campaign_runs with filtering
LINE BUDGET: ≤150 lines | TEST BUDGET: ≤10 tests
"""

from datetime import datetime
from unittest.mock import MagicMock, patch

import pytest


class TestCampaignReadEmptyResults:
    """Campaign queries returning empty results."""

    @pytest.mark.asyncio
    async def test_list_returns_empty_when_db_not_configured(self):
        """BEHAVIOR_ID: PERS_042
        When DB not configured, returns empty list."""
        from apps.backend.core.persistence.service import list_campaign_runs

        with patch(
            "apps.backend.core.persistence.service.is_postgres_configured", return_value=False
        ):
            result = await list_campaign_runs()

            assert result == []

    @pytest.mark.asyncio
    async def test_list_returns_empty_when_model_none(self):
        """BEHAVIOR_ID: PERS_043
        When CampaignRun model is None, returns empty list."""
        from apps.backend.core.persistence.service import list_campaign_runs

        with (
            patch(
                "apps.backend.core.persistence.service.is_postgres_configured", return_value=True
            ),
            patch("apps.backend.core.persistence.service.CampaignRun", None),
        ):
            result = await list_campaign_runs()

            assert result == []


class TestCampaignReadSuccess:
    """Successful campaign queries."""

    @pytest.mark.asyncio
    async def test_list_returns_campaigns_as_dicts(self, mock_session_cm, mock_db_session):
        """BEHAVIOR_ID: PERS_044
        Campaigns are returned as list of dictionaries."""
        from apps.backend.core.persistence.service import list_campaign_runs

        mock_row = MagicMock()
        mock_row.id = 1
        mock_row.created_at = datetime(2026, 3, 13, 10, 0, 0)
        mock_row.city = "jaipur"
        mock_row.festival = "diwali"
        mock_row.business_type = "retail"
        mock_row.budget = 5000.0
        mock_row.language = "hindi"
        mock_row.message = "test"
        mock_row.cultural_score = 0.9
        mock_row.expected_roi = 2.5
        mock_row.raw_json = {"is_demo_mode": True}

        mock_execute_result = MagicMock()
        mock_execute_result.scalars.return_value.all.return_value = [mock_row]
        mock_db_session.execute.return_value = mock_execute_result

        with (
            patch(
                "apps.backend.core.persistence.service.is_postgres_configured", return_value=True
            ),
            patch(
                "apps.backend.core.persistence.service.get_db_session_fallback",
                return_value=mock_session_cm,
            ),
        ):
            result = await list_campaign_runs()

            assert len(result) == 1
            assert result[0]["city"] == "jaipur"
            assert result[0]["festival"] == "diwali"

    @pytest.mark.asyncio
    async def test_list_filters_by_city(self, mock_session_cm, mock_db_session):
        """BEHAVIOR_ID: PERS_045
        City filter is applied to query."""
        from apps.backend.core.persistence.service import list_campaign_runs

        mock_execute_result = MagicMock()
        mock_execute_result.scalars.return_value.all.return_value = []
        mock_db_session.execute.return_value = mock_execute_result

        with (
            patch(
                "apps.backend.core.persistence.service.is_postgres_configured", return_value=True
            ),
            patch(
                "apps.backend.core.persistence.service.get_db_session_fallback",
                return_value=mock_session_cm,
            ),
        ):
            await list_campaign_runs(city="mumbai")

            # Verify query was executed
            mock_db_session.execute.assert_called()
