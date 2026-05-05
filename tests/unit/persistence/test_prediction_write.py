"""Tests for prediction write operations.

BEHAVIOR: save_prediction_run success and failure paths
LINE BUDGET: ≤150 lines | TEST BUDGET: ≤10 tests
"""

from unittest.mock import MagicMock, patch

import pytest


class TestPredictionWriteSuccess:
    """Successful prediction persistence."""

    @pytest.mark.asyncio
    async def test_prediction_save_success(self, mock_session_cm, mock_db_session):
        """BEHAVIOR_ID: PRED_038
        Successful save returns the row ID."""
        from apps.backend.core.persistence.service import save_prediction_run

        mock_row = MagicMock()
        mock_row.id = 789

        payload = {"city": "Pune", "festival": "Ganesh Chaturthi", "business_type": "cafe"}
        result_data = {"predicted_sales": 1000, "confidence": 0.85}

        with (
            patch(
                "apps.backend.core.persistence.service.is_postgres_configured", return_value=True
            ),
            patch(
                "apps.backend.core.persistence.service.get_db_session_fallback",
                return_value=mock_session_cm,
            ),
            patch("apps.backend.core.persistence.service.PredictionRun", return_value=mock_row),
        ):
            result = await save_prediction_run(payload=payload, result=result_data)

            assert result == 789


class TestPredictionWriteFailures:
    """Prediction write failure handling."""

    @pytest.mark.asyncio
    async def test_save_returns_none_when_db_not_configured(self):
        """BEHAVIOR_ID: PRED_039
        When DB not configured, returns None."""
        from apps.backend.core.persistence.service import save_prediction_run

        with patch(
            "apps.backend.core.persistence.service.is_postgres_configured", return_value=False
        ):
            result = await save_prediction_run(payload={}, result={})

            assert result is None

    @pytest.mark.asyncio
    async def test_save_returns_none_when_model_none(self):
        """BEHAVIOR_ID: PRED_040
        When PredictionRun model is None, returns None."""
        from apps.backend.core.persistence.service import save_prediction_run

        with (
            patch(
                "apps.backend.core.persistence.service.is_postgres_configured", return_value=True
            ),
            patch("apps.backend.core.persistence.service.PredictionRun", None),
        ):
            result = await save_prediction_run(payload={}, result={})

            assert result is None

    @pytest.mark.asyncio
    async def test_rollback_on_commit_failure(self, mock_session_cm, mock_db_session):
        """BEHAVIOR_ID: PRED_041
        On commit failure, rollback is called."""
        from apps.backend.core.persistence.service import save_prediction_run

        mock_db_session.commit.side_effect = Exception("Commit failed")

        with (
            patch(
                "apps.backend.core.persistence.service.is_postgres_configured", return_value=True
            ),
            patch(
                "apps.backend.core.persistence.service.get_db_session_fallback",
                return_value=mock_session_cm,
            ),
            patch("apps.backend.core.persistence.service.PredictionRun", return_value=MagicMock()),
        ):
            result = await save_prediction_run(payload={"city": "test"}, result={})

            assert result is None
            mock_db_session.rollback.assert_called_once()
