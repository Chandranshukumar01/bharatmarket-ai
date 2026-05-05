"""Tests for campaign write operations.

BEHAVIOR: save_campaign_run success and failure paths
LINE BUDGET: ≤150 lines | TEST BUDGET: ≤10 tests
"""

from unittest.mock import MagicMock, patch

import pytest


class TestCampaignWriteSuccess:
    """Successful campaign persistence."""

    @pytest.mark.asyncio
    async def test_save_returns_row_id_on_success(
        self, mock_session_cm, mock_db_session, sample_campaign_payload, sample_campaign_result
    ):
        """BEHAVIOR_ID: PERS_046
        Successful save returns the row ID."""
        from apps.backend.core.persistence.service import save_campaign_run

        mock_row = MagicMock()
        mock_row.id = 456

        with (
            patch(
                "apps.backend.core.persistence.service.is_postgres_configured", return_value=True
            ),
            patch(
                "apps.backend.core.persistence.service.get_db_session_fallback",
                return_value=mock_session_cm,
            ),
            patch("apps.backend.core.persistence.service.CampaignRun", return_value=mock_row),
        ):
            result = await save_campaign_run(
                payload=sample_campaign_payload, result=sample_campaign_result
            )

            assert result == 456


class TestCampaignWriteFailures:
    """Campaign write failure handling."""

    @pytest.mark.asyncio
    async def test_save_returns_none_when_db_not_configured(
        self, sample_campaign_payload, sample_campaign_result
    ):
        """BEHAVIOR_ID: PERS_047
        When DB not configured, returns None."""
        from apps.backend.core.persistence.service import save_campaign_run

        with patch(
            "apps.backend.core.persistence.service.is_postgres_configured", return_value=False
        ):
            result = await save_campaign_run(
                payload=sample_campaign_payload, result=sample_campaign_result
            )

            assert result is None

    @pytest.mark.asyncio
    async def test_save_returns_none_when_model_none(
        self, sample_campaign_payload, sample_campaign_result
    ):
        """BEHAVIOR_ID: PERS_048
        When CampaignRun model is None, returns None."""
        from apps.backend.core.persistence.service import save_campaign_run

        with (
            patch(
                "apps.backend.core.persistence.service.is_postgres_configured", return_value=True
            ),
            patch("apps.backend.core.persistence.service.CampaignRun", None),
        ):
            result = await save_campaign_run(
                payload=sample_campaign_payload, result=sample_campaign_result
            )

            assert result is None

    @pytest.mark.asyncio
    async def test_returns_none_on_commit_failure(
        self, mock_session_cm, mock_db_session, sample_campaign_payload, sample_campaign_result
    ):
        """BEHAVIOR_ID: PERS_049
        On commit failure, returns None."""
        from apps.backend.core.persistence.service import save_campaign_run

        mock_db_session.commit.side_effect = Exception("Commit failed")

        with (
            patch(
                "apps.backend.core.persistence.service.is_postgres_configured", return_value=True
            ),
            patch(
                "apps.backend.core.persistence.service.get_db_session_fallback",
                return_value=mock_session_cm,
            ),
            patch("apps.backend.core.persistence.service.CampaignRun", return_value=MagicMock()),
        ):
            result = await save_campaign_run(
                payload=sample_campaign_payload, result=sample_campaign_result
            )

            assert result is None
