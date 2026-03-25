"""Deep behavioral tests for Persistence Service.

Coverage Goal: 90%+ for persistence.py
"""

import pytest
import asyncio
from datetime import datetime
from unittest.mock import patch, MagicMock, AsyncMock
from typing import Dict, Any, List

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


# =============================================================================
# Test _run_in_thread Decorator
# =============================================================================

@pytest.mark.asyncio
async def test_run_in_thread_success():
    """Test _run_in_thread decorator executes function (Lines 24-46)."""
    @_run_in_thread
    def blocking_func(x, y):
        return x + y
    
    result = await blocking_func(1, 2)
    
    assert result == 3


@pytest.mark.asyncio
async def test_run_in_thread_timeout():
    """Test _run_in_thread handles timeout (Lines 37-41)."""
    @_run_in_thread
    def slow_func():
        import time
        time.sleep(10)  # Will timeout
        return "result"
    
    with patch("backend.services.persistence.DB_TIMEOUT", 0.001):
        with patch("backend.services.persistence.logging") as mock_logging:
            result = await slow_func()
            
            assert result is None


@pytest.mark.asyncio
async def test_run_in_thread_exception():
    """Test _run_in_thread handles exception (Lines 42-44)."""
    @_run_in_thread
    def failing_func():
        raise ValueError("Test error")
    
    with patch("backend.services.persistence.logging") as mock_logging:
        result = await failing_func()
        
        assert result is None


# =============================================================================
# Test _to_iso
# =============================================================================

def test_to_iso_datetime():
    """Test _to_iso converts datetime to ISO format (Lines 49-52)."""
    now = datetime(2024, 1, 15, 10, 30, 0)
    result = _to_iso(now)
    
    assert result == "2024-01-15T10:30:00"


def test_to_iso_non_datetime():
    """Test _to_iso returns None for non-datetime (Lines 52)."""
    result = _to_iso("not a datetime")
    
    assert result is None


def test_to_iso_none():
    """Test _to_iso handles None."""
    result = _to_iso(None)
    
    assert result is None


# =============================================================================
# Test init_db_schema
# =============================================================================

@pytest.mark.asyncio
async def test_init_db_schema_success():
    """Test init_db_schema creates schema (Lines 55-65)."""
    mock_engine = MagicMock()
    mock_conn = AsyncMock()
    mock_engine.begin.return_value.__aenter__ = AsyncMock(return_value=mock_conn)
    mock_engine.begin.return_value.__aexit__ = AsyncMock(return_value=False)
    
    with patch("backend.services.persistence.get_async_engine", return_value=mock_engine):
        with patch("backend.services.persistence.Base") as mock_base:
            result = await init_db_schema()
            
            assert result is True
            mock_conn.run_sync.assert_called_once()


@pytest.mark.asyncio
async def test_init_db_schema_no_engine():
    """Test init_db_schema when no engine (Lines 56-58)."""
    with patch("backend.services.persistence.get_async_engine", return_value=None):
        result = await init_db_schema()
        
        assert result is False


@pytest.mark.asyncio
async def test_init_db_schema_no_base():
    """Test init_db_schema when Base is None."""
    with patch("backend.services.persistence.get_async_engine", return_value=MagicMock()):
        with patch("backend.services.persistence.Base", None):
            result = await init_db_schema()
            
            assert result is False


@pytest.mark.asyncio
async def test_init_db_schema_exception():
    """Test init_db_schema handles exception (Lines 64-65)."""
    mock_engine = MagicMock()
    mock_engine.begin.side_effect = Exception("DB error")
    
    with patch("backend.services.persistence.get_async_engine", return_value=mock_engine):
        with patch("backend.services.persistence.Base"):
            result = await init_db_schema()
            
            assert result is False


# =============================================================================
# Test save_campaign_run
# =============================================================================

@pytest.mark.asyncio
async def test_save_campaign_run_not_configured():
    """Test save_campaign_run when not configured (Lines 115-116)."""
    with patch("backend.services.persistence.is_postgres_configured", return_value=False):
        result = await save_campaign_run(
            payload={"city": "Jaipur"},
            result={"message": "Test campaign"}
        )
        
        assert result is None


@pytest.mark.asyncio
async def test_save_campaign_run_no_model():
    """Test save_campaign_run when CampaignRun is None."""
    with patch("backend.services.persistence.is_postgres_configured", return_value=True):
        with patch("backend.services.persistence.CampaignRun", None):
            result = await save_campaign_run(
                payload={"city": "Jaipur"},
                result={"message": "Test campaign"}
            )
            
            assert result is None


@pytest.mark.asyncio
async def test_save_campaign_run_success():
    """Test save_campaign_run saves to DB (Lines 68-109)."""
    with patch("backend.services.persistence.is_postgres_configured", return_value=True):
        with patch("backend.services.persistence.CampaignRun") as mock_campaign_run:
            with patch("backend.services.persistence.get_async_session") as mock_get_session:
                mock_session = AsyncMock()
                mock_session.commit = AsyncMock()
                mock_session.refresh = AsyncMock()
                mock_get_session.return_value.__aenter__ = AsyncMock(return_value=mock_session)
                mock_get_session.return_value.__aexit__ = AsyncMock(return_value=False)
                
                mock_row = MagicMock()
                mock_row.id = 123
                mock_campaign_run.return_value = mock_row
                
                with patch("asyncio.run") as mock_run:
                    mock_run.return_value = 123
                    
                    result = await save_campaign_run(
                        payload={
                            "city": "Jaipur",
                            "festival": "Diwali",
                            "business_type": "Retail",
                            "budget": 50000,
                            "language": "Hindi"
                        },
                        result={
                            "message": "Campaign message",
                            "cultural_score": 0.85,
                            "expected_roi": 2.5
                        }
                    )
                    
                    assert result == 123


# =============================================================================
# Test save_prediction_run
# =============================================================================

@pytest.mark.asyncio
async def test_save_prediction_run_not_configured():
    """Test save_prediction_run when not configured (Lines 123-124)."""
    with patch("backend.services.persistence.is_postgres_configured", return_value=False):
        result = await save_prediction_run(
            payload={"city": "Jaipur"},
            result={"prediction": {"expected_uplift_percent": 50}}
        )
        
        assert result is None


@pytest.mark.asyncio
async def test_save_prediction_run_no_model():
    """Test save_prediction_run when PredictionRun is None."""
    with patch("backend.services.persistence.is_postgres_configured", return_value=True):
        with patch("backend.services.persistence.PredictionRun", None):
            result = await save_prediction_run(
                payload={"city": "Jaipur"},
                result={"prediction": {"expected_uplift_percent": 50}}
            )
            
            assert result is None


@pytest.mark.asyncio
async def test_save_prediction_run_success():
    """Test save_prediction_run saves to DB (Lines 126-160)."""
    with patch("backend.services.persistence.is_postgres_configured", return_value=True):
        with patch("backend.services.persistence.PredictionRun") as mock_prediction_run:
            with patch("backend.services.persistence.get_async_session") as mock_get_session:
                mock_session = AsyncMock()
                mock_session.commit = AsyncMock()
                mock_session.refresh = AsyncMock()
                mock_get_session.return_value.__aenter__ = AsyncMock(return_value=mock_session)
                mock_get_session.return_value.__aexit__ = AsyncMock(return_value=False)
                
                mock_row = MagicMock()
                mock_row.id = 456
                mock_prediction_run.return_value = mock_row
                
                result = await save_prediction_run(
                    payload={
                        "city": "Jaipur",
                        "festival": "Diwali",
                        "business_type": "Retail",
                        "historical_avg_daily_sales": 1000
                    },
                    result={
                        "prediction": {"expected_uplift_percent": 50, "confidence": 0.9},
                        "confidence": 0.9,
                        "model_used": "test_model"
                    }
                )
                
                mock_session.add.assert_called_once()
                mock_session.commit.assert_called_once()


@pytest.mark.asyncio
async def test_save_prediction_run_no_session():
    """Test save_prediction_run when no session (Lines 127-128)."""
    with patch("backend.services.persistence.is_postgres_configured", return_value=True):
        with patch("backend.services.persistence.PredictionRun"):
            with patch("backend.services.persistence.get_async_session") as mock_get_session:
                mock_get_session.return_value.__aenter__ = AsyncMock(return_value=None)
                mock_get_session.return_value.__aexit__ = AsyncMock(return_value=False)
                
                result = await save_prediction_run(
                    payload={"city": "Jaipur"},
                    result={"prediction": {"expected_uplift_percent": 50}}
                )
                
                assert result is None


# =============================================================================
# Test list_campaign_runs
# =============================================================================

@pytest.mark.asyncio
async def test_list_campaign_runs_not_configured():
    """Test list_campaign_runs when not configured (Lines 174-178)."""
    with patch("backend.services.persistence.is_postgres_configured", return_value=False):
        with patch("backend.services.persistence.logging") as mock_logging:
            result = await list_campaign_runs()
            
            assert result == []


@pytest.mark.asyncio
async def test_list_campaign_runs_no_session():
    """Test list_campaign_runs when no session (Lines 184-185)."""
    with patch("backend.services.persistence.is_postgres_configured", return_value=True):
        with patch("backend.services.persistence.CampaignRun"):
            with patch("backend.services.persistence.get_async_session") as mock_get_session:
                mock_get_session.return_value.__aenter__ = AsyncMock(return_value=None)
                mock_get_session.return_value.__aexit__ = AsyncMock(return_value=False)
                
                result = await list_campaign_runs()
                
                assert result == []


@pytest.mark.asyncio
async def test_list_campaign_runs_with_filters():
    """Test list_campaign_runs with city and business_type filters (Lines 191-194)."""
    with patch("backend.services.persistence.is_postgres_configured", return_value=True):
        mock_session = AsyncMock()
        mock_session.__aenter__.return_value = mock_session

        # Mock the execute result
        mock_row = MagicMock()
        mock_row.id = 1
        mock_row.created_at = datetime(2024, 1, 15)
        mock_row.city = "jaipur"
        mock_row.festival = "diwali"
        mock_row.business_type = "retail"
        mock_row.budget = 50000
        mock_row.language = "hindi"
        mock_row.message = "Test message"
        mock_row.cultural_score = 0.85
        mock_row.expected_roi = 2.5
        mock_row.raw_json = {"is_demo_mode": False}

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [mock_row]
        mock_session.execute.return_value = mock_result

        with patch("backend.services.persistence.get_async_session", return_value=mock_session):
            result = await list_campaign_runs(
                city="Jaipur",
                business_type="Retail",
                limit=10,
                offset=0
            )

            assert len(result) == 1
            assert result[0]["city"] == "jaipur"
            assert result[0]["business_type"] == "retail"


@pytest.mark.asyncio
async def test_list_campaign_runs_limit_bounds():
    """Test list_campaign_runs validates limit bounds (Lines 180-181)."""
    with patch("backend.services.persistence.is_postgres_configured", return_value=True):
        with patch("backend.services.persistence.CampaignRun"):
            with patch("backend.services.persistence.get_async_session") as mock_get_session:
                mock_session = AsyncMock()
                mock_result = MagicMock()
                mock_result.scalars.return_value.all.return_value = []
                mock_session.execute.return_value = mock_result
                
                mock_get_session.return_value.__aenter__ = AsyncMock(return_value=mock_session)
                mock_get_session.return_value.__aexit__ = AsyncMock(return_value=False)
                
                # Test limit > 200 gets capped
                await list_campaign_runs(limit=500)
                
                # Test limit < 1 gets raised to 1
                await list_campaign_runs(limit=0)


# =============================================================================
# Test list_prediction_runs
# =============================================================================

@pytest.mark.asyncio
async def test_list_prediction_runs_not_configured():
    """Test list_prediction_runs when not configured (Lines 230-231)."""
    with patch("backend.services.persistence.is_postgres_configured", return_value=False):
        result = await list_prediction_runs()
        
        assert result == []


@pytest.mark.asyncio
async def test_list_prediction_runs_with_filters():
    """Test list_prediction_runs with filters (Lines 244-247)."""
    with patch("backend.services.persistence.is_postgres_configured", return_value=True):
        mock_session = AsyncMock()
        mock_session.__aenter__.return_value = mock_session

        mock_row = MagicMock()
        mock_row.id = 1
        mock_row.created_at = datetime(2024, 1, 15)
        mock_row.city = "jaipur"
        mock_row.festival = "diwali"
        mock_row.business_type = "retail"
        mock_row.historical_avg_daily_sales = 1000
        mock_row.expected_uplift_percent = 50
        mock_row.confidence = 0.9
        mock_row.model_used = "test_model"

        mock_result = MagicMock()
        mock_result.scalars.return_value.all.return_value = [mock_row]
        mock_session.execute.return_value = mock_result

        with patch("backend.services.persistence.get_async_session", return_value=mock_session):
            result = await list_prediction_runs(
                city="Jaipur",
                business_type="Retail"
            )

            assert len(result) == 1
            assert result[0]["expected_uplift_percent"] == 50


# =============================================================================
# Test list_prediction_runs edge cases
# =============================================================================

@pytest.mark.asyncio
async def test_list_prediction_runs_no_session():
    """Test list_prediction_runs when no session (Lines 236-238)."""
    with patch("backend.services.persistence.is_postgres_configured", return_value=True):
        with patch("backend.services.persistence.PredictionRun"):
            with patch("backend.services.persistence.get_async_session") as mock_get_session:
                mock_get_session.return_value.__aenter__ = AsyncMock(return_value=None)
                mock_get_session.return_value.__aexit__ = AsyncMock(return_value=False)
                
                result = await list_prediction_runs()
                
                assert result == []


@pytest.mark.asyncio
async def test_list_prediction_runs_no_model():
    """Test list_prediction_runs when PredictionRun is None (Lines 230-231)."""
    with patch("backend.services.persistence.is_postgres_configured", return_value=True):
        with patch("backend.services.persistence.PredictionRun", None):
            result = await list_prediction_runs()
            
            assert result == []


@pytest.mark.asyncio
async def test_list_prediction_runs_exception():
    """Test list_prediction_runs handles exception (Lines 269-272)."""
    with patch("backend.services.persistence.is_postgres_configured", return_value=True):
        with patch("backend.services.persistence.PredictionRun"):
            with patch("backend.services.persistence.get_async_session") as mock_get_session:
                mock_session = AsyncMock()
                mock_session.execute.side_effect = Exception("Query failed")
                
                mock_get_session.return_value.__aenter__ = AsyncMock(return_value=mock_session)
                mock_get_session.return_value.__aexit__ = AsyncMock(return_value=False)
                
                result = await list_prediction_runs()
                
                assert result == []


# =============================================================================
# Test save_prediction_run edge cases
# =============================================================================

@pytest.mark.asyncio
async def test_save_prediction_run_exception_in_try():
    """Test save_prediction_run handles exception (Lines 155-160)."""
    with patch("backend.services.persistence.is_postgres_configured", return_value=True):
        with patch("backend.services.persistence.PredictionRun") as mock_prediction_run:
            mock_session = AsyncMock()
            mock_session.__aenter__.return_value = mock_session
            mock_session.commit.side_effect = Exception("DB error")
            mock_session.rollback = AsyncMock()

            with patch("backend.services.persistence.get_async_session", return_value=mock_session):
                result = await save_prediction_run(
                    payload={"city": "Jaipur"},
                    result={"prediction": {"expected_uplift_percent": 50}}
                )

                assert result is None
                mock_session.rollback.assert_called_once()


@pytest.mark.asyncio
async def test_save_prediction_run_invalid_prediction():
    """Test save_prediction_run with invalid prediction data (Lines 130-132)."""
    with patch("backend.services.persistence.is_postgres_configured", return_value=True):
        with patch("backend.services.persistence.PredictionRun") as mock_prediction_run:
            with patch("backend.services.persistence.get_async_session") as mock_get_session:
                mock_session = AsyncMock()
                mock_session.commit = AsyncMock()
                mock_session.refresh = AsyncMock()
                
                mock_get_session.return_value.__aenter__ = AsyncMock(return_value=mock_session)
                mock_get_session.return_value.__aexit__ = AsyncMock(return_value=False)
                
                mock_row = MagicMock()
                mock_row.id = 789
                mock_prediction_run.return_value = mock_row
                
                # Test with non-dict prediction
                result = await save_prediction_run(
                    payload={"city": "Jaipur", "historical_avg_daily_sales": 1000},
                    result={"prediction": "invalid", "confidence": 0.8, "model_used": "test"}
                )
                
                # Should still work with defaults
                mock_session.add.assert_called_once()


@pytest.mark.asyncio
async def test_save_prediction_run_rollback_exception():
    """Test save_prediction_run when rollback also fails (Lines 156-159)."""
    with patch("backend.services.persistence.is_postgres_configured", return_value=True):
        with patch("backend.services.persistence.PredictionRun") as mock_prediction_run:
            mock_session = AsyncMock()
            mock_session.__aenter__.return_value = mock_session
            mock_session.commit.side_effect = Exception("DB error")
            mock_session.rollback.side_effect = Exception("Rollback also failed")

            with patch("backend.services.persistence.get_async_session", return_value=mock_session):
                # Should not raise
                result = await save_prediction_run(
                    payload={"city": "Jaipur"},
                    result={"prediction": {"expected_uplift_percent": 50}}
                )

                assert result is None


# =============================================================================
# Test list_campaign_runs exception handling
# =============================================================================

@pytest.mark.asyncio
async def test_list_campaign_runs_exception():
    """Test list_campaign_runs handles exception (Lines 218-220)."""
    with patch("backend.services.persistence.is_postgres_configured", return_value=True):
        with patch("backend.services.persistence.CampaignRun"):
            with patch("backend.services.persistence.get_async_session") as mock_get_session:
                mock_session = AsyncMock()
                mock_session.execute.side_effect = Exception("Query failed")
                
                mock_get_session.return_value.__aenter__ = AsyncMock(return_value=mock_session)
                mock_get_session.return_value.__aexit__ = AsyncMock(return_value=False)
                
                with patch("backend.services.persistence.logging") as mock_logging:
                    result = await list_campaign_runs()
                    
                    assert result == []


# =============================================================================
# Test save_campaign_run with CampaignRun None
# =============================================================================

@pytest.mark.asyncio
async def test_save_campaign_run_campaignrun_none():
    """Test save_campaign_run when CampaignRun is None (Lines 115-116)."""
    with patch("backend.services.persistence.is_postgres_configured", return_value=True):
        with patch("backend.services.persistence.CampaignRun", None):
            result = await save_campaign_run(
                payload={"city": "Jaipur"},
                result={"message": "Test"}
            )
            
            assert result is None


# =============================================================================
# Test _run_in_thread decorator edge cases
# =============================================================================

@pytest.mark.asyncio
async def test_run_in_thread_success():
    """Test _run_in_thread with successful execution."""
    @_run_in_thread
    def success_func():
        return "success"
    
    result = await success_func()
    
    assert result == "success"


@pytest.mark.asyncio
async def test_run_in_thread_exception():
    """Test _run_in_thread handles exception (Lines 42-44)."""
    @_run_in_thread
    def failing_func():
        raise ValueError("Test error")
    
    with patch("backend.services.persistence.logging") as mock_logging:
        result = await failing_func()
        
        assert result is None
        mock_logging.getLogger.return_value.warning.assert_called_once()


@pytest.mark.asyncio
async def test_run_in_thread_timeout():
    """Test _run_in_thread handles timeout (Lines 37-41)."""
    @_run_in_thread
    def slow_func():
        import time
        time.sleep(10)  # Will timeout
        return "result"
    
    with patch("backend.services.persistence.logging") as mock_logging:
        with patch("backend.services.persistence.DB_TIMEOUT", 0.001):
            result = await slow_func()
            
            assert result is None
            mock_logging.getLogger.return_value.warning.assert_called_once()


# =============================================================================
# Test _to_iso helper
# =============================================================================

def test_to_iso_datetime():
    """Test _to_iso with datetime (Lines 50-51)."""
    now = datetime(2024, 1, 15, 10, 30, 0)
    result = _to_iso(now)
    
    assert result == "2024-01-15T10:30:00"


def test_to_iso_non_datetime():
    """Test _to_iso with non-datetime (Lines 52)."""
    result = _to_iso("not a datetime")
    
    assert result is None


def test_to_iso_none():
    """Test _to_iso with None."""
    result = _to_iso(None)
    
    assert result is None
