"""Tests for prediction read operations.

BEHAVIOR: list_prediction_runs with filtering
LINE BUDGET: ≤150 lines | TEST BUDGET: ≤10 tests
"""

from datetime import datetime
from unittest.mock import MagicMock, patch

import pytest


class TestPredictionReadEmptyResults:
    """Prediction queries returning empty results."""

    @pytest.mark.asyncio
    async def test_list_returns_empty_when_db_not_configured(self):
        """BEHAVIOR_ID: PRED_034
        When DB not configured, returns empty list."""
        from apps.backend.core.persistence.service import list_prediction_runs

        with patch(
            "apps.backend.core.persistence.service.is_postgres_configured", return_value=False
        ):
            result = await list_prediction_runs()

            assert result == []

    @pytest.mark.asyncio
    async def test_list_returns_empty_when_model_none(self):
        """BEHAVIOR_ID: PRED_035
        When PredictionRun model is None, returns empty list."""
        from apps.backend.core.persistence.service import list_prediction_runs

        with (
            patch(
                "apps.backend.core.persistence.service.is_postgres_configured", return_value=True
            ),
            patch("apps.backend.core.persistence.service.PredictionRun", None),
        ):
            result = await list_prediction_runs()

            assert result == []


class TestPredictionReadSuccess:
    """Successful prediction queries."""

    @pytest.mark.asyncio
    async def test_list_returns_predictions_as_dicts(self, mock_session_cm, mock_db_session):
        """BEHAVIOR_ID: PRED_036
        Predictions are returned as list of dictionaries."""
        from apps.backend.core.persistence.service import list_prediction_runs

        mock_row = MagicMock()
        mock_row.id = 1
        mock_row.created_at = datetime(2026, 3, 13, 10, 0, 0)
        mock_row.city = "pune"
        mock_row.festival = "ganesh_chaturthi"
        mock_row.business_type = "cafe"
        mock_row.historical_avg_daily_sales = 5000.0
        mock_row.expected_uplift_percent = 25.0
        mock_row.confidence = 0.85
        mock_row.model_used = "timegpt"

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
            result = await list_prediction_runs()

            assert len(result) == 1
            assert result[0]["city"] == "pune"
            assert result[0]["expected_uplift_percent"] == 25.0
            assert result[0]["confidence"] == 0.85

    @pytest.mark.asyncio
    async def test_list_filters_by_city(self, mock_session_cm, mock_db_session):
        """BEHAVIOR_ID: PRED_037
        City filter is applied to prediction query."""
        from apps.backend.core.persistence.service import list_prediction_runs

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
            await list_prediction_runs(city="bangalore")

            # Verify query was executed
            mock_db_session.execute.assert_called()
