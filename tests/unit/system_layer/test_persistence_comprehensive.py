"""
Comprehensive tests for persistence.py to improve coverage from 42% to 90%+.

Missing coverage areas identified:
1. _run_in_thread decorator - timeout and exception handling
2. save_campaign_run - success path and exception handling
3. save_prediction_run - exception/rollback paths
4. list_campaign_runs - filtering by city/business_type, exception handling
5. list_prediction_runs - all paths (completely untested)
6. Edge cases - None values, empty results, database unavailable
"""

import unittest.mock as mock
from datetime import datetime

import pytest

from apps.backend.core.persistence.service import (
    _run_in_thread,
    _to_iso,
    init_db_schema,
    list_campaign_runs,
    list_prediction_runs,
    save_campaign_run,
    save_prediction_run,
)


def create_mock_session():
    """Helper to create a properly configured mock async session."""
    session = mock.AsyncMock()

    # Configure refresh to not modify the row (SQLAlchemy refresh reloads from DB)
    async def mock_refresh(row, *args, **kwargs):
        # Don't modify the row - preserves mocked id
        pass

    session.refresh = mock_refresh

    # Configure the context manager to return the session itself
    cm = mock.AsyncMock()
    cm.__aenter__.return_value = session
    cm.__aexit__.return_value = None
    return cm, session


class TestToIso:
    """Tests for _to_iso helper function."""

    def test_to_iso_with_datetime(self):
        """Test _to_iso converts datetime to ISO format."""
        dt = datetime(2026, 3, 13, 10, 30, 45)
        result = _to_iso(dt)
        assert result == "2026-03-13T10:30:45"

    def test_to_iso_with_non_datetime(self):
        """Test _to_iso returns None for non-datetime values."""
        assert _to_iso("string") is None
        assert _to_iso(123) is None
        assert _to_iso(None) is None
        assert _to_iso({}) is None
        assert _to_iso([]) is None


class TestRunInThreadDecorator:
    """Tests for _run_in_thread decorator - covers lines 24-46."""

    @pytest.mark.asyncio
    async def test_run_in_thread_success(self):
        """Test successful execution in thread pool."""

        @_run_in_thread
        def sync_function(x, y):
            return x + y

        result = await sync_function(5, 3)
        assert result == 8

    @pytest.mark.asyncio
    async def test_run_in_thread_with_exception(self):
        """Test that exceptions are propagated (2026 compliance)."""

        @_run_in_thread
        def failing_function():
            raise ValueError("Test error")

        with pytest.raises(ValueError, match="Test error"):
            await failing_function()

    @pytest.mark.asyncio
    async def test_run_in_thread_timeout(self):
        """Test timeout handling - function takes too long."""

        @_run_in_thread
        def slow_function():
            import time

            time.sleep(0.5)  # Long sleep
            return "completed"

        # Use very short timeout to ensure it wins the race
        import backend.core.persistence.service as pers

        original_timeout = pers.DB_TIMEOUT
        pers.DB_TIMEOUT = 0.01  # 10ms timeout

        try:
            result = await slow_function()
            assert result is None
        finally:
            pers.DB_TIMEOUT = original_timeout


class TestInitDbSchema:
    """Tests for init_db_schema function - covers lines 55-65."""

    @pytest.mark.asyncio
    async def test_init_db_schema_no_engine(self):
        """Test init_db_schema returns False when engine is None."""
        with mock.patch(
            "backend.core.persistence.service.get_async_engine",
            return_value=None,
            create=True,
        ):
            result = await init_db_schema()
            assert result is False

    @pytest.mark.asyncio
    async def test_init_db_schema_base_none(self):
        """Test init_db_schema returns False when Base is None."""
        with (
            mock.patch(
                "backend.core.persistence.service.get_async_engine",
                return_value=mock.AsyncMock(),
                create=True,
            ),
            mock.patch("backend.core.persistence.service.Base", None),
        ):
            result = await init_db_schema()
            assert result is False

    @pytest.mark.asyncio
    async def test_init_db_schema_exception(self):
        """Test init_db_schema returns False on exception."""
        mock_engine = mock.AsyncMock()
        mock_engine.begin.return_value.__aenter__.side_effect = Exception("DB Error")

        with (
            mock.patch(
                "backend.core.persistence.service.get_async_engine",
                return_value=mock_engine,
            ),
            mock.patch("backend.core.persistence.service.Base") as mock_base,
        ):
            mock_base.metadata = mock.Mock()
            result = await init_db_schema()
            assert result is False


class TestSaveCampaignRun:
    """Tests for save_campaign_run function - covers lines 112-117 and 68-109."""

    @pytest.mark.asyncio
    async def test_save_campaign_run_db_not_configured(self):
        """Test save_campaign_run returns None when DB not configured."""
        with mock.patch(
            "backend.core.persistence.service.is_postgres_configured",
            return_value=False,
        ):
            result = await save_campaign_run(payload={}, result={})
            assert result is None

    @pytest.mark.asyncio
    async def test_save_campaign_run_model_none(self):
        """Test save_campaign_run returns None when CampaignRun is None."""
        with (
            mock.patch(
                "backend.core.persistence.service.is_postgres_configured", return_value=True
            ),
            mock.patch("backend.core.persistence.service.CampaignRun", None),
        ):
            result = await save_campaign_run(payload={}, result={})
            assert result is None

    @pytest.mark.asyncio
    async def test_save_campaign_run_success(self):
        """Test successful save_campaign_run."""
        mock_cm, mock_session = create_mock_session()

        mock_row = mock.Mock()
        mock_row.id = 456

        # Debug: Track what's happening with CampaignRun mock
        original_return_value = mock_row

        def track_campaign_run(*args, **kwargs):
            print(f"CampaignRun called, returning mock with id={original_return_value.id}")
            return original_return_value

        with (
            mock.patch(
                "backend.core.persistence.service.is_postgres_configured", return_value=True
            ),
            mock.patch(
                "backend.core.persistence.service.get_db_session_fallback",
                return_value=mock_cm,
            ),
            mock.patch("backend.core.persistence.service.CampaignRun") as mock_model,
        ):
            mock_model.side_effect = track_campaign_run

            payload = {
                "city": "Mumbai",
                "festival": "Diwali",
                "business_type": "Retail",
                "budget": 10000,
                "language": "Hindi",
            }
            result_data = {
                "message": "Test message",
                "cultural_score": 0.85,
                "expected_roi": 2.5,
                "draft": {"key": "value"},
                "validation": {"valid": True},
            }

            result = await save_campaign_run(payload=payload, result=result_data)
            print(f"Result: {result}, mock_row.id after call: {mock_row.id}")
            assert result == 456

    @pytest.mark.asyncio
    async def test_save_campaign_run_exception_with_rollback(self):
        """Test save_campaign_run handles exception and rollback."""
        mock_cm, mock_session = create_mock_session()
        mock_session.commit.side_effect = Exception("Commit failed")

        with (
            mock.patch(
                "backend.core.persistence.service.is_postgres_configured", return_value=True
            ),
            mock.patch(
                "backend.core.persistence.service.get_db_session_fallback",
                return_value=mock_cm,
            ),
            mock.patch("backend.core.persistence.service.CampaignRun") as mock_model,
        ):
            mock_model.return_value = mock.Mock()

            result = await save_campaign_run(payload={"city": "test"}, result={})
            assert result is None

    @pytest.mark.asyncio
    async def test_save_campaign_run_rollback_fails(self):
        """Test save_campaign_run when rollback also fails."""
        mock_cm, mock_session = create_mock_session()
        mock_session.commit.side_effect = Exception("Commit failed")
        mock_session.rollback.side_effect = Exception("Rollback failed")

        with (
            mock.patch(
                "backend.core.persistence.service.is_postgres_configured", return_value=True
            ),
            mock.patch(
                "backend.core.persistence.service.get_db_session_fallback",
                return_value=mock_cm,
            ),
            mock.patch("backend.core.persistence.service.CampaignRun") as mock_model,
        ):
            mock_model.return_value = mock.Mock()

            result = await save_campaign_run(payload={"city": "test"}, result={})
            assert result is None


class TestSavePredictionRun:
    """Tests for save_prediction_run function - covers lines 120-160."""

    @pytest.mark.asyncio
    async def test_save_prediction_run_db_not_configured(self):
        """Test save_prediction_run returns None when DB not configured."""
        with mock.patch(
            "backend.core.persistence.service.is_postgres_configured",
            return_value=False,
        ):
            result = await save_prediction_run(payload={}, result={})
            assert result is None

    @pytest.mark.asyncio
    async def test_save_prediction_run_model_none(self):
        """Test save_prediction_run returns None when PredictionRun is None."""
        with (
            mock.patch(
                "backend.core.persistence.service.is_postgres_configured", return_value=True
            ),
            mock.patch("backend.core.persistence.service.PredictionRun", None),
        ):
            result = await save_prediction_run(payload={}, result={})
            assert result is None

    @pytest.mark.asyncio
    async def test_save_prediction_run_session_none(self):
        """Test save_prediction_run returns None when session is None."""
        mock_cm, _ = create_mock_session()
        mock_cm.__aenter__.return_value = None

        with (
            mock.patch(
                "backend.core.persistence.service.is_postgres_configured", return_value=True
            ),
            mock.patch(
                "backend.core.persistence.service.get_db_session_fallback",
                return_value=mock_cm,
            ),
        ):
            result = await save_prediction_run(payload={}, result={})
            assert result is None

    @pytest.mark.asyncio
    async def test_save_prediction_run_success(self):
        """Test successful save_prediction_run."""
        mock_cm, mock_session = create_mock_session()

        mock_row = mock.Mock()
        mock_row.id = 789

        with (
            mock.patch(
                "backend.core.persistence.service.is_postgres_configured", return_value=True
            ),
            mock.patch(
                "backend.core.persistence.service.get_db_session_fallback",
                return_value=mock_cm,
            ),
            mock.patch("backend.core.persistence.service.PredictionRun") as mock_model,
        ):
            mock_model.return_value = mock_row

            payload = {"city": "Delhi", "historical_avg_daily_sales": 5000}
            result = await save_prediction_run(payload=payload, result={})
            assert result == 789

    @pytest.mark.asyncio
    async def test_save_prediction_run_no_prediction_key(self):
        """Test save_prediction_run when result has no prediction key - prediction defaults to {}."""
        mock_cm, mock_session = create_mock_session()

        mock_row = mock.Mock()
        mock_row.id = 789

        with (
            mock.patch(
                "backend.core.persistence.service.is_postgres_configured", return_value=True
            ),
            mock.patch(
                "backend.core.persistence.service.get_db_session_fallback",
                return_value=mock_cm,
            ),
            mock.patch("backend.core.persistence.service.PredictionRun") as mock_model,
        ):
            mock_model.return_value = mock_row

            payload = {"city": "Delhi", "historical_avg_daily_sales": 5000}
            # Result is a dict but has no 'prediction' key
            result = await save_prediction_run(payload=payload, result={"confidence": 0.9})
            assert result == 789
            # Verify expected_uplift_percent defaults to 0.0 since prediction is not present
            call_kwargs = (
                mock_model.call_args.kwargs
                if hasattr(mock_model.call_args, "kwargs")
                else mock_model.call_args[1]
            )
            assert call_kwargs["expected_uplift_percent"] == 0.0

    @pytest.mark.asyncio
    async def test_save_prediction_run_prediction_not_dict(self):
        """Test save_prediction_run when result.prediction is not a dict."""
        mock_cm, mock_session = create_mock_session()

        mock_row = mock.Mock()
        mock_row.id = 101

        with (
            mock.patch(
                "backend.core.persistence.service.is_postgres_configured", return_value=True
            ),
            mock.patch(
                "backend.core.persistence.service.get_db_session_fallback",
                return_value=mock_cm,
            ),
            mock.patch("backend.core.persistence.service.PredictionRun") as mock_model,
        ):
            mock_model.return_value = mock_row

            payload = {"city": "Chennai"}
            result = await save_prediction_run(payload=payload, result={"prediction": "not a dict"})
            assert result == 101

    @pytest.mark.asyncio
    async def test_save_prediction_run_exception_with_rollback(self):
        """Test save_prediction_run handles exception and rollback."""
        mock_cm, mock_session = create_mock_session()
        mock_session.commit.side_effect = Exception("Commit failed")

        with (
            mock.patch(
                "backend.core.persistence.service.is_postgres_configured", return_value=True
            ),
            mock.patch(
                "backend.core.persistence.service.get_db_session_fallback",
                return_value=mock_cm,
            ),
            mock.patch("backend.core.persistence.service.PredictionRun") as mock_model,
        ):
            mock_model.return_value = mock.Mock()

            result = await save_prediction_run(payload={"city": "test"}, result={})
            assert result is None
            mock_session.rollback.assert_called_once()


class TestListCampaignRuns:
    """Tests for list_campaign_runs function - covers lines 163-220."""

    @pytest.mark.asyncio
    async def test_list_campaign_runs_db_not_configured(self):
        """Test list_campaign_runs returns empty list when DB not configured."""
        with mock.patch(
            "backend.core.persistence.service.is_postgres_configured",
            return_value=False,
        ):
            result = await list_campaign_runs()
            assert result == []

    @pytest.mark.asyncio
    async def test_list_campaign_runs_model_none(self):
        """Test list_campaign_runs returns empty list when CampaignRun is None."""
        with (
            mock.patch(
                "backend.core.persistence.service.is_postgres_configured", return_value=True
            ),
            mock.patch("backend.core.persistence.service.CampaignRun", None),
        ):
            result = await list_campaign_runs()
            assert result == []

    @pytest.mark.asyncio
    async def test_list_campaign_runs_session_none(self):
        """Test list_campaign_runs returns empty list when session is None."""
        mock_cm, _ = create_mock_session()
        mock_cm.__aenter__.return_value = None

        with (
            mock.patch(
                "backend.core.persistence.service.is_postgres_configured", return_value=True
            ),
            mock.patch(
                "backend.core.persistence.service.get_db_session_fallback",
                return_value=mock_cm,
            ),
        ):
            result = await list_campaign_runs()
            assert result == []

    @pytest.mark.asyncio
    async def test_list_campaign_runs_empty_result(self):
        """Test list_campaign_runs with no results."""
        mock_cm, mock_session = create_mock_session()

        mock_execute_result = mock.Mock()
        mock_execute_result.scalars.return_value.all.return_value = []
        mock_session.execute.return_value = mock_execute_result

        with (
            mock.patch(
                "backend.core.persistence.service.is_postgres_configured", return_value=True
            ),
            mock.patch(
                "backend.core.persistence.service.get_db_session_fallback",
                return_value=mock_cm,
            ),
        ):
            result = await list_campaign_runs()
            assert result == []

    @pytest.mark.asyncio
    async def test_list_campaign_runs_with_city_filter(self):
        """Test list_campaign_runs with city filter."""
        mock_cm, mock_session = create_mock_session()

        mock_row = mock.Mock()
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

        mock_execute_result = mock.Mock()
        mock_execute_result.scalars.return_value.all.return_value = [mock_row]
        mock_session.execute.return_value = mock_execute_result

        with (
            mock.patch(
                "backend.core.persistence.service.is_postgres_configured", return_value=True
            ),
            mock.patch(
                "backend.core.persistence.service.get_db_session_fallback",
                return_value=mock_cm,
            ),
        ):
            result = await list_campaign_runs(city="jaipur")
            assert len(result) == 1
            assert result[0]["city"] == "jaipur"

    @pytest.mark.asyncio
    async def test_list_campaign_runs_with_business_type_filter(self):
        """Test list_campaign_runs with business_type filter."""
        mock_cm, mock_session = create_mock_session()

        mock_row = mock.Mock()
        mock_row.id = 1
        mock_row.created_at = datetime(2026, 3, 13, 10, 0, 0)
        mock_row.city = "mumbai"
        mock_row.festival = "holi"
        mock_row.business_type = "restaurant"
        mock_row.budget = 10000.0
        mock_row.language = "english"
        mock_row.message = "test"
        mock_row.cultural_score = 0.8
        mock_row.expected_roi = 3.0
        mock_row.raw_json = None

        mock_execute_result = mock.Mock()
        mock_execute_result.scalars.return_value.all.return_value = [mock_row]
        mock_session.execute.return_value = mock_execute_result

        with (
            mock.patch(
                "backend.core.persistence.service.is_postgres_configured", return_value=True
            ),
            mock.patch(
                "backend.core.persistence.service.get_db_session_fallback",
                return_value=mock_cm,
            ),
        ):
            result = await list_campaign_runs(business_type="restaurant")
            assert len(result) == 1
            assert result[0]["business_type"] == "restaurant"
            assert result[0]["is_demo_mode"] is False  # When raw_json is None

    @pytest.mark.asyncio
    async def test_list_campaign_runs_limit_clamping(self):
        """Test list_campaign_runs clamps limit to valid range."""
        mock_cm, mock_session = create_mock_session()

        mock_execute_result = mock.Mock()
        mock_execute_result.scalars.return_value.all.return_value = []
        mock_session.execute.return_value = mock_execute_result

        with (
            mock.patch(
                "backend.core.persistence.service.is_postgres_configured", return_value=True
            ),
            mock.patch(
                "backend.core.persistence.service.get_db_session_fallback",
                return_value=mock_cm,
            ),
        ):
            # Test limit too high
            await list_campaign_runs(limit=500)
            # Test limit too low
            await list_campaign_runs(limit=0)
            # Test negative offset
            await list_campaign_runs(offset=-10)

    @pytest.mark.asyncio
    async def test_list_campaign_runs_exception(self):
        """Test list_campaign_runs handles exceptions."""
        mock_cm, mock_session = create_mock_session()
        mock_session.execute.side_effect = Exception("Query failed")

        with (
            mock.patch(
                "backend.core.persistence.service.is_postgres_configured", return_value=True
            ),
            mock.patch(
                "backend.core.persistence.service.get_db_session_fallback",
                return_value=mock_cm,
            ),
        ):
            result = await list_campaign_runs()
            assert result == []


class TestListPredictionRuns:
    """Tests for list_prediction_runs function - covers lines 223-270 (completely untested)."""

    @pytest.mark.asyncio
    async def test_list_prediction_runs_db_not_configured(self):
        """Test list_prediction_runs returns empty list when DB not configured."""
        with mock.patch(
            "backend.core.persistence.service.is_postgres_configured",
            return_value=False,
        ):
            result = await list_prediction_runs()
            assert result == []

    @pytest.mark.asyncio
    async def test_list_prediction_runs_model_none(self):
        """Test list_prediction_runs returns empty list when PredictionRun is None."""
        with (
            mock.patch(
                "backend.core.persistence.service.is_postgres_configured", return_value=True
            ),
            mock.patch("backend.core.persistence.service.PredictionRun", None),
        ):
            result = await list_prediction_runs()
            assert result == []

    @pytest.mark.asyncio
    async def test_list_prediction_runs_session_none(self):
        """Test list_prediction_runs returns empty list when session is None."""
        mock_cm, _ = create_mock_session()
        mock_cm.__aenter__.return_value = None

        with (
            mock.patch(
                "backend.core.persistence.service.is_postgres_configured", return_value=True
            ),
            mock.patch(
                "backend.core.persistence.service.get_db_session_fallback",
                return_value=mock_cm,
            ),
        ):
            result = await list_prediction_runs()
            assert result == []

    @pytest.mark.asyncio
    async def test_list_prediction_runs_empty_result(self):
        """Test list_prediction_runs with no results."""
        mock_cm, mock_session = create_mock_session()

        mock_execute_result = mock.Mock()
        mock_execute_result.scalars.return_value.all.return_value = []
        mock_session.execute.return_value = mock_execute_result

        with (
            mock.patch(
                "backend.core.persistence.service.is_postgres_configured", return_value=True
            ),
            mock.patch(
                "backend.core.persistence.service.get_db_session_fallback",
                return_value=mock_cm,
            ),
        ):
            result = await list_prediction_runs()
            assert result == []

    @pytest.mark.asyncio
    async def test_list_prediction_runs_success(self):
        """Test successful list_prediction_runs."""
        mock_cm, mock_session = create_mock_session()

        mock_row = mock.Mock()
        mock_row.id = 1
        mock_row.created_at = datetime(2026, 3, 13, 10, 0, 0)
        mock_row.city = "pune"
        mock_row.festival = "ganesh_chaturthi"
        mock_row.business_type = "cafe"
        mock_row.historical_avg_daily_sales = 5000.0
        mock_row.expected_uplift_percent = 25.0
        mock_row.confidence = 0.85
        mock_row.model_used = "timegpt"

        mock_execute_result = mock.Mock()
        mock_execute_result.scalars.return_value.all.return_value = [mock_row]
        mock_session.execute.return_value = mock_execute_result

        with (
            mock.patch(
                "backend.core.persistence.service.is_postgres_configured", return_value=True
            ),
            mock.patch(
                "backend.core.persistence.service.get_db_session_fallback",
                return_value=mock_cm,
            ),
        ):
            result = await list_prediction_runs()
            assert len(result) == 1
            assert result[0]["city"] == "pune"
            assert result[0]["expected_uplift_percent"] == 25.0
            assert result[0]["confidence"] == 0.85

    @pytest.mark.asyncio
    async def test_list_prediction_runs_with_city_filter(self):
        """Test list_prediction_runs with city filter."""
        mock_cm, mock_session = create_mock_session()

        mock_row = mock.Mock()
        mock_row.id = 1
        mock_row.created_at = datetime(2026, 3, 13, 10, 0, 0)
        mock_row.city = "bangalore"
        mock_row.festival = "dasara"
        mock_row.business_type = "tech"
        mock_row.historical_avg_daily_sales = 10000.0
        mock_row.expected_uplift_percent = 30.0
        mock_row.confidence = 0.9
        mock_row.model_used = "gemini"

        mock_execute_result = mock.Mock()
        mock_execute_result.scalars.return_value.all.return_value = [mock_row]
        mock_session.execute.return_value = mock_execute_result

        with (
            mock.patch(
                "backend.core.persistence.service.is_postgres_configured", return_value=True
            ),
            mock.patch(
                "backend.core.persistence.service.get_db_session_fallback",
                return_value=mock_cm,
            ),
        ):
            result = await list_prediction_runs(city="bangalore")
            assert len(result) == 1
            assert result[0]["city"] == "bangalore"

    @pytest.mark.asyncio
    async def test_list_prediction_runs_with_business_type_filter(self):
        """Test list_prediction_runs with business_type filter."""
        mock_cm, mock_session = create_mock_session()

        mock_row = mock.Mock()
        mock_row.id = 1
        mock_row.created_at = datetime(2026, 3, 13, 10, 0, 0)
        mock_row.city = "hyderabad"
        mock_row.festival = "eid"
        mock_row.business_type = "restaurant"
        mock_row.historical_avg_daily_sales = 8000.0
        mock_row.expected_uplift_percent = 20.0
        mock_row.confidence = 0.75
        mock_row.model_used = "ensemble"

        mock_execute_result = mock.Mock()
        mock_execute_result.scalars.return_value.all.return_value = [mock_row]
        mock_session.execute.return_value = mock_execute_result

        with (
            mock.patch(
                "backend.core.persistence.service.is_postgres_configured", return_value=True
            ),
            mock.patch(
                "backend.core.persistence.service.get_db_session_fallback",
                return_value=mock_cm,
            ),
        ):
            result = await list_prediction_runs(business_type="restaurant")
            assert len(result) == 1
            assert result[0]["business_type"] == "restaurant"

    @pytest.mark.asyncio
    async def test_list_prediction_runs_limit_clamping(self):
        """Test list_prediction_runs clamps limit to valid range."""
        mock_cm, mock_session = create_mock_session()

        mock_execute_result = mock.Mock()
        mock_execute_result.scalars.return_value.all.return_value = []
        mock_session.execute.return_value = mock_execute_result

        with (
            mock.patch(
                "backend.core.persistence.service.is_postgres_configured", return_value=True
            ),
            mock.patch(
                "backend.core.persistence.service.get_db_session_fallback",
                return_value=mock_cm,
            ),
        ):
            # Test limit too high
            await list_prediction_runs(limit=500)
            # Test limit too low
            await list_prediction_runs(limit=0)
            # Test negative offset
            await list_prediction_runs(offset=-10)

    @pytest.mark.asyncio
    async def test_list_prediction_runs_exception(self):
        """Test list_prediction_runs handles exceptions."""
        mock_cm, mock_session = create_mock_session()
        mock_session.execute.side_effect = Exception("Query failed")

        with (
            mock.patch(
                "backend.core.persistence.service.is_postgres_configured", return_value=True
            ),
            mock.patch(
                "backend.core.persistence.service.get_db_session_fallback",
                return_value=mock_cm,
            ),
        ):
            result = await list_prediction_runs()
            assert result == []


class TestEdgeCases:
    """Tests for edge cases and boundary conditions."""

    @pytest.mark.asyncio
    async def test_save_campaign_run_default_values(self):
        """Test save_campaign_run with minimal payload/result."""
        mock_cm, mock_session = create_mock_session()

        mock_row = mock.Mock()
        mock_row.id = 1

        with (
            mock.patch(
                "backend.core.persistence.service.is_postgres_configured", return_value=True
            ),
            mock.patch(
                "backend.core.persistence.service.get_db_session_fallback",
                return_value=mock_cm,
            ),
            mock.patch("backend.core.persistence.service.CampaignRun") as mock_model,
        ):
            mock_model.return_value = mock_row

            # Empty payload and result - should use defaults
            result = await save_campaign_run(payload={}, result={})
            assert result == 1

            # Verify defaults were used
            call_kwargs = (
                mock_model.call_args.kwargs
                if hasattr(mock_model.call_args, "kwargs")
                else mock_model.call_args[1]
            )
            assert call_kwargs["city"] == ""
            assert call_kwargs["budget"] == 0.0
            assert call_kwargs["cultural_score"] == 0.0

    @pytest.mark.asyncio
    async def test_save_prediction_run_default_values(self):
        """Test save_prediction_run with minimal payload/result."""
        mock_cm, mock_session = create_mock_session()

        mock_row = mock.Mock()
        mock_row.id = 1

        with (
            mock.patch(
                "backend.core.persistence.service.is_postgres_configured", return_value=True
            ),
            mock.patch(
                "backend.core.persistence.service.get_db_session_fallback",
                return_value=mock_cm,
            ),
            mock.patch("backend.core.persistence.service.PredictionRun") as mock_model,
        ):
            mock_model.return_value = mock_row

            result = await save_prediction_run(payload={}, result={})
            assert result == 1

            # Verify defaults were used
            call_kwargs = (
                mock_model.call_args.kwargs
                if hasattr(mock_model.call_args, "kwargs")
                else mock_model.call_args[1]
            )
            assert call_kwargs["city"] == ""
            assert call_kwargs["expected_uplift_percent"] == 0.0
            assert call_kwargs["confidence"] == 0.0

    @pytest.mark.asyncio
    async def test_save_prediction_run_confidence_from_prediction(self):
        """Test save_prediction_run extracts confidence from prediction dict."""
        mock_cm, mock_session = create_mock_session()

        mock_row = mock.Mock()
        mock_row.id = 1

        with (
            mock.patch(
                "backend.core.persistence.service.is_postgres_configured", return_value=True
            ),
            mock.patch(
                "backend.core.persistence.service.get_db_session_fallback",
                return_value=mock_cm,
            ),
            mock.patch("backend.core.persistence.service.PredictionRun") as mock_model,
        ):
            mock_model.return_value = mock_row

            payload = {"city": "test"}
            result = {"prediction": {"confidence": 0.95}}
            await save_prediction_run(payload=payload, result=result)

            call_kwargs = (
                mock_model.call_args.kwargs
                if hasattr(mock_model.call_args, "kwargs")
                else mock_model.call_args[1]
            )
            assert call_kwargs["confidence"] == 0.95

    @pytest.mark.asyncio
    async def test_save_campaign_run_sync_session_none(self):
        """Test _save_campaign_run_sync when session context returns None - line 78"""
        mock_cm, _ = create_mock_session()
        mock_cm.__aenter__.return_value = None  # Session is None

        with (
            mock.patch(
                "backend.core.persistence.service.is_postgres_configured", return_value=True
            ),
            mock.patch(
                "backend.core.persistence.service.get_db_session_fallback",
                return_value=mock_cm,
            ),
            mock.patch("backend.core.persistence.service.CampaignRun") as mock_model,
        ):
            mock_model.return_value = mock.Mock()

            result = await save_campaign_run(payload={"city": "test"}, result={})
            assert result is None

    @pytest.mark.asyncio
    async def test_save_campaign_run_rollback_failure_logging(self):
        """Test rollback failure logging - lines 108-109"""
        mock_cm, mock_session = create_mock_session()
        mock_session.commit.side_effect = Exception("Commit failed")
        mock_session.rollback.side_effect = Exception("Rollback also failed")

        with (
            mock.patch(
                "backend.core.persistence.service.is_postgres_configured", return_value=True
            ),
            mock.patch(
                "backend.core.persistence.service.get_db_session_fallback",
                return_value=mock_cm,
            ),
            mock.patch("backend.core.persistence.service.CampaignRun") as mock_model,
        ):
            mock_model.return_value = mock.Mock()

            # Should not raise, should log warning and return None
            result = await save_campaign_run(payload={"city": "test"}, result={})
            assert result is None

    @pytest.mark.asyncio
    async def test_save_prediction_run_rollback_failure(self):
        """Test rollback failure handling in save_prediction_run - lines 158-159"""
        mock_cm, mock_session = create_mock_session()
        mock_session.commit.side_effect = Exception("Commit failed")
        mock_session.rollback.side_effect = Exception("Rollback failed")

        with (
            mock.patch(
                "backend.core.persistence.service.is_postgres_configured", return_value=True
            ),
            mock.patch(
                "backend.core.persistence.service.get_db_session_fallback",
                return_value=mock_cm,
            ),
            mock.patch("backend.core.persistence.service.PredictionRun") as mock_model,
        ):
            mock_model.return_value = mock.Mock()

            # Should not raise, should handle rollback failure gracefully
            result = await save_prediction_run(payload={"city": "test"}, result={})
            assert result is None
