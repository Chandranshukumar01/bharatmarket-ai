import unittest.mock as mock
from datetime import datetime

import pytest

from apps.backend.core.persistence.service import (
    _to_iso,
    init_db_schema,
    list_campaign_runs,
    save_campaign_run,
    save_prediction_run,
)


@pytest.mark.asyncio
async def test_to_iso():
    dt = datetime(2026, 3, 13, 10, 0, 0)
    assert _to_iso(dt) == "2026-03-13T10:00:00"
    assert _to_iso("not a date") is None


@pytest.mark.asyncio
async def test_init_db_schema_success():
    mock_conn = mock.AsyncMock()
    mock_engine = mock.AsyncMock()

    # Correctly mock async context manager for begin()
    # engine.begin() returns an async context manager (not a coroutine)
    mock_cm = mock.AsyncMock()
    mock_cm.__aenter__ = mock.AsyncMock(return_value=mock_conn)
    mock_cm.__aexit__ = mock.AsyncMock(return_value=None)
    mock_engine.begin = mock.Mock(return_value=mock_cm)

    # Patch at the SOURCE modules where imports come from
    with (
        mock.patch("backend.core.persistence.service.get_async_engine", return_value=mock_engine),
        mock.patch("backend.core.persistence.service.Base") as mock_base,
    ):
        mock_base.metadata = mock.Mock()
        mock_base.metadata.create_all = mock.Mock()

        res = await init_db_schema()
        assert res is True


@pytest.mark.asyncio
async def test_save_campaign_run_no_db():
    with mock.patch("backend.core.persistence.service.is_postgres_configured", return_value=False):
        res = await save_campaign_run(payload={}, result={})
        assert res is None


@pytest.mark.asyncio
async def test_save_prediction_run_success():
    mock_session = mock.AsyncMock()
    mock_session.__aenter__.return_value = mock_session

    # CRITICAL: Mock refresh to prevent it from resetting row.id
    async def mock_refresh(row, *args, **kwargs):
        pass

    mock_session.refresh = mock_refresh

    payload = {"city": "jaipur", "festival": "diwali"}
    result = {"prediction": {"expected_uplift_percent": 25.0}, "confidence": 0.85}

    with (
        mock.patch("backend.core.persistence.service.is_postgres_configured", return_value=True),
        mock.patch(
            "backend.core.persistence.service.get_db_session_fallback",
            return_value=mock_session,
        ),
        mock.patch("backend.core.persistence.service.PredictionRun") as mock_model_class,
    ):
        # Mock instance
        mock_instance = mock.Mock()
        mock_instance.id = 123
        mock_model_class.return_value = mock_instance

        res = await save_prediction_run(payload=payload, result=result)

        assert res == 123
        mock_session.add.assert_called_once()
        mock_session.commit.assert_called_once()


@pytest.mark.asyncio
async def test_list_campaign_runs_success():
    mock_session = mock.AsyncMock()
    mock_session.__aenter__.return_value = mock_session

    # CRITICAL: Mock refresh to prevent it from resetting row.id
    async def mock_refresh(row, *args, **kwargs):
        pass

    mock_session.refresh = mock_refresh

    mock_row = mock.Mock()
    mock_row.id = 1
    mock_row.city = "jaipur"
    mock_row.created_at = datetime.now()
    mock_row.raw_json = {"is_demo_mode": True}
    mock_row.budget = 5000
    mock_row.cultural_score = 0.9
    mock_row.expected_roi = 2.5

    mock_execute_res = mock.Mock()
    mock_execute_res.scalars.return_value.all.return_value = [mock_row]
    mock_session.execute.return_value = mock_execute_res

    with (
        mock.patch("backend.core.persistence.service.is_postgres_configured", return_value=True),
        mock.patch(
            "backend.core.persistence.service.get_db_session_fallback",
            return_value=mock_session,
        ),
    ):
        res = await list_campaign_runs(limit=10)
        assert len(res) == 1
        assert res[0]["city"] == "jaipur"
        assert res[0]["is_demo_mode"] is True
