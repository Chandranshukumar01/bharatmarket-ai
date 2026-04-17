import pytest
from unittest.mock import AsyncMock, patch, MagicMock

from backend.services.drift_monitor import DriftMonitor
from backend.services.self_healing import SelfHealingManager
from backend.services.db_models import DriftRecord, HealIncident

@pytest.fixture
def mock_session():
    session = AsyncMock()
    return session

@patch("backend.services.drift_monitor.get_async_session")
@pytest.mark.asyncio
async def test_persist_feedback(mock_get_session, mock_session):
    """Verify dual-layer drift monitoring: updates in-memory history and persists to DB."""
    # Setup async generator mock
    async def mock_gen():
        yield mock_session
    mock_get_session.return_value = mock_gen()
    
    monitor = DriftMonitor(window_size=50)
    
    # Verify in-memory state before
    assert len(monitor.history) == 0
    
    # Action
    await monitor.persist_feedback(0.8, 0.9)
    
    # Verify in-memory state after
    assert len(monitor.history) == 1
    assert monitor.history[0].predicted == 0.8
    assert monitor.history[0].actual == 0.9
    
    # Verify DB persistence
    mock_session.add.assert_called_once()
    added_record = mock_session.add.call_args[0][0]
    assert isinstance(added_record, DriftRecord)
    assert added_record.predicted == 0.8
    assert added_record.actual == 0.9
    assert added_record.window_size == 50
    mock_session.commit.assert_called_once()

@patch("backend.services.db.get_async_session")
@pytest.mark.asyncio
async def test_persist_incident(mock_get_session, mock_session):
    """Verify self-healing incidents are correctly stored in the database."""
    # Setup async context manager mock
    mock_get_session.return_value.__aenter__ = AsyncMock(return_value=mock_session)
    mock_get_session.return_value.__aexit__ = AsyncMock(return_value=False)
    
    manager = SelfHealingManager()
    
    # Action
    await manager._persist_incident(
        service_name="database",
        action_taken="heal",
        success=True,
        error_message=None,
        fallback_level=None
    )
    
    # Verify DB persistence
    mock_session.add.assert_called_once()
    added_incident = mock_session.add.call_args[0][0]
    assert isinstance(added_incident, HealIncident)
    assert added_incident.service_name == "database"
    assert added_incident.action_taken == "heal"
    assert added_incident.success == True
    assert added_incident.error_message == None
    assert added_incident.fallback_level == None
    mock_session.commit.assert_called_once()
