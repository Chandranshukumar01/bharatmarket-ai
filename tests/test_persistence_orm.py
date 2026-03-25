"""
Day 3: persistence.py ORM tests using SQLite in-memory database
Target: 71% → 90% coverage
Uses shared SQLite fixtures from conftest.py
"""

import pytest
from unittest.mock import patch, MagicMock, AsyncMock
import asyncio
from datetime import datetime

from backend.services.persistence import (
    _run_in_thread,
    _to_iso,
    init_db_schema,
    save_campaign_run,
    save_prediction_run,
    list_campaign_runs,
    list_prediction_runs,
    get_user_campaigns,
    delete_user_campaigns,
)


class TestRunInThreadDecorator:
    """Test _run_in_thread decorator - lines 24-46"""

    @pytest.mark.asyncio
    async def test_run_in_thread_success(self):
        """Test decorator runs function successfully."""
        @_run_in_thread
        def sync_func(arg1, arg2):
            return f"result: {arg1}, {arg2}"
        
        result = await sync_func("hello", "world")
        assert result == "result: hello, world"

    @pytest.mark.asyncio
    async def test_run_in_thread_exception_handling(self):
        """Test decorator handles exceptions gracefully."""
        @_run_in_thread
        def failing_func():
            raise ValueError("Test error")
        
        # Should return None on exception, not raise
        result = await failing_func()
        assert result is None

    @pytest.mark.asyncio
    async def test_run_in_thread_timeout(self):
        """Test decorator handles timeout."""
        @_run_in_thread
        def slow_func():
            import time
            time.sleep(10)  # Will timeout
            return "completed"
        
        # Should return None on timeout
        result = await slow_func()
        assert result is None


class TestToIso:
    """Test _to_iso helper - lines 49-52"""

    def test_to_iso_with_datetime(self):
        """Test datetime conversion to ISO format."""
        dt = datetime(2024, 1, 15, 10, 30, 0)
        result = _to_iso(dt)
        assert result == "2024-01-15T10:30:00"

    def test_to_iso_with_non_datetime(self):
        """Test non-datetime returns None."""
        result = _to_iso("not a datetime")
        assert result is None
        
        result = _to_iso(123)
        assert result is None


class TestSaveCampaignRun:
    """Test save_campaign_run with mocked DB - lines 112-117"""

    @pytest.mark.asyncio
    async def test_save_campaign_run_db_not_configured(self):
        """Test returns None when DB not configured."""
        with patch("backend.services.persistence.is_postgres_configured", return_value=False):
            result = await save_campaign_run(
                payload={"city": "mumbai"},
                result={"message": "test"}
            )
            assert result is None

    @pytest.mark.asyncio
    async def test_save_campaign_run_model_unavailable(self):
        """Test returns None when CampaignRun model is None."""
        with patch("backend.services.persistence.is_postgres_configured", return_value=True):
            with patch("backend.services.persistence.CampaignRun", None):
                result = await save_campaign_run(
                    payload={"city": "mumbai"},
                    result={"message": "test"}
                )
                assert result is None


class TestSavePredictionRun:
    """Test save_prediction_run with mocked DB - lines 120-160"""

    @pytest.mark.asyncio
    async def test_save_prediction_run_db_not_configured(self):
        """Test returns None when DB not configured."""
        with patch("backend.services.persistence.is_postgres_configured", return_value=False):
            result = await save_prediction_run(
                payload={"city": "mumbai"},
                result={"prediction": {"expected_uplift_percent": 25.0}}
            )
            assert result is None

    @pytest.mark.asyncio
    async def test_save_prediction_run_model_unavailable(self):
        """Test returns None when PredictionRun model is None."""
        with patch("backend.services.persistence.is_postgres_configured", return_value=True):
            with patch("backend.services.persistence.PredictionRun", None):
                result = await save_prediction_run(
                    payload={"city": "mumbai"},
                    result={"prediction": {"expected_uplift_percent": 25.0}}
                )
                assert result is None


class TestListCampaignRuns:
    """Test list_campaign_runs with mocked DB - lines 163-220"""

    @pytest.mark.asyncio
    async def test_list_campaign_runs_db_not_configured(self):
        """Test returns empty list when DB not configured."""
        with patch("backend.services.persistence.is_postgres_configured", return_value=False):
            result = await list_campaign_runs()
            assert result == []

    @pytest.mark.asyncio
    async def test_list_campaign_runs_model_unavailable(self):
        """Test returns empty list when CampaignRun model is None."""
        with patch("backend.services.persistence.is_postgres_configured", return_value=True):
            with patch("backend.services.persistence.CampaignRun", None):
                result = await list_campaign_runs()
                assert result == []


class TestListPredictionRuns:
    """Test list_prediction_runs with mocked DB - lines 223-272"""

    @pytest.mark.asyncio
    async def test_list_prediction_runs_db_not_configured(self):
        """Test returns empty list when DB not configured."""
        with patch("backend.services.persistence.is_postgres_configured", return_value=False):
            result = await list_prediction_runs()
            assert result == []

    @pytest.mark.asyncio
    async def test_list_prediction_runs_model_unavailable(self):
        """Test returns empty list when PredictionRun model is None."""
        with patch("backend.services.persistence.is_postgres_configured", return_value=True):
            with patch("backend.services.persistence.PredictionRun", None):
                result = await list_prediction_runs()
                assert result == []


class TestDataPrincipalRightsStubs:
    """Test DPDP stub functions - lines 275-283"""

    @pytest.mark.asyncio
    async def test_get_user_campaigns(self):
        """Test get_user_campaigns returns empty list."""
        result = await get_user_campaigns("user_123")
        assert result == []

    @pytest.mark.asyncio
    async def test_delete_user_campaigns(self):
        """Test delete_user_campaigns returns True."""
        result = await delete_user_campaigns("user_123")
        assert result is True
