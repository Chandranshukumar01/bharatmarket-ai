"""Tests for persistence.py (backend/domain/common/persistence.py).

Fixed persistence layer - Pure async, no ThreadPoolExecutor.
"""
import pytest
from datetime import datetime, timezone
from unittest.mock import MagicMock, AsyncMock, patch
import uuid

from backend.domain.common import persistence as persistence_module


@pytest.mark.unit
def test_persistence_has_required_functions():
    """Test persistence module has key functions."""
    # Check key exports exist
    assert hasattr(persistence_module, '_run_in_thread')
    assert hasattr(persistence_module, '_to_iso')
    assert hasattr(persistence_module, '_to_uuid_or_none')


@pytest.mark.unit
def test_to_iso_with_datetime():
    """Test _to_iso converts datetime to ISO format."""
    dt = datetime(2024, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
    result = persistence_module._to_iso(dt)
    
    assert result == "2024-01-01T12:00:00+00:00"


@pytest.mark.unit
def test_to_iso_with_none():
    """Test _to_iso returns None for None input."""
    result = persistence_module._to_iso(None)
    
    assert result is None


@pytest.mark.unit
def test_to_uuid_or_none_with_valid_uuid():
    """Test _to_uuid_or_none converts valid UUID string."""
    uuid_str = "550e8400-e29b-41d4-a716-446655440000"
    result = persistence_module._to_uuid_or_none(uuid_str)
    
    assert isinstance(result, uuid.UUID)
    assert str(result) == uuid_str


@pytest.mark.unit
def test_to_uuid_or_none_with_none():
    """Test _to_uuid_or_none returns None for None input."""
    result = persistence_module._to_uuid_or_none(None)
    
    assert result is None


@pytest.mark.unit
def test_db_timeout_constant():
    """Test DB_TIMEOUT constant is set."""
    assert hasattr(persistence_module, 'DB_TIMEOUT')
    assert persistence_module.DB_TIMEOUT > 0


@pytest.mark.unit
def test_to_uuid_or_none_with_uuid_object():
    """Test _to_uuid_or_none returns UUID if already UUID."""
    uuid_obj = uuid.UUID("550e8400-e29b-41d4-a716-446655440000")
    result = persistence_module._to_uuid_or_none(uuid_obj)
    assert result is uuid_obj


@pytest.mark.unit
@pytest.mark.asyncio
@patch.object(persistence_module, 'is_postgres_configured', return_value=False)
async def test_save_campaign_run_no_db(mock_is_configured):
    """Test save_campaign_run when DB not configured."""
    result = await persistence_module.save_campaign_run(
        payload={"city": "mumbai", "festival": "diwali"},
        result={"message": "Test campaign"}
    )
    assert result is None


@pytest.mark.unit
@pytest.mark.asyncio
@patch.object(persistence_module, 'is_postgres_configured', return_value=False)
async def test_save_prediction_run_no_db(mock_is_configured):
    """Test save_prediction_run when DB not configured."""
    result = await persistence_module.save_prediction_run(
        payload={"city": "mumbai"},
        result={"prediction": {"uplift": 1.5}}
    )
    assert result is None


@pytest.mark.unit
@pytest.mark.asyncio
@patch.object(persistence_module, 'is_postgres_configured', return_value=False)
async def test_list_campaign_runs_no_db(mock_is_configured):
    """Test list_campaign_runs when DB not configured."""
    result = await persistence_module.list_campaign_runs()
    assert result == []


@pytest.mark.unit
@pytest.mark.asyncio
@patch.object(persistence_module, 'is_postgres_configured', return_value=False)
async def test_list_prediction_runs_no_db(mock_is_configured):
    """Test list_prediction_runs when DB not configured."""
    result = await persistence_module.list_prediction_runs()
    assert result == []


@pytest.mark.unit
@pytest.mark.asyncio
@patch.object(persistence_module, 'is_postgres_configured', return_value=False)
async def test_get_user_data_summary_no_db(mock_is_configured):
    """Test get_user_data_summary when DB not configured."""
    result = await persistence_module.get_user_data_summary("user_123")
    assert result["campaigns_count"] == 0
    assert result["latest_activity"] is None


@pytest.mark.unit
@pytest.mark.asyncio
@patch.object(persistence_module, 'is_postgres_configured', return_value=False)
async def test_delete_user_data_no_db(mock_is_configured):
    """Test delete_user_data when DB not configured."""
    result = await persistence_module.delete_user_data("user_123")
    assert result is False


@pytest.mark.unit
@pytest.mark.asyncio
@patch.object(persistence_module, 'is_postgres_configured', return_value=False)
async def test_save_optimization_action_no_db(mock_is_configured):
    """Test save_optimization_action when DB not configured."""
    result = await persistence_module.save_optimization_action(
        campaign_id=1, attribute="budget", old_val=100, new_val=200, reason="test"
    )
    assert result is False


@pytest.mark.unit
@pytest.mark.asyncio
@patch.object(persistence_module, 'is_postgres_configured', return_value=False)
async def test_save_consent_audit_no_db(mock_is_configured):
    """Test save_consent_audit when DB not configured."""
    result = await persistence_module.save_consent_audit(
        user_id="user_123", purpose="analytics", status="granted", audit_hash="abc123"
    )
    assert result is False


@pytest.mark.unit
@pytest.mark.asyncio
@patch.object(persistence_module, 'is_postgres_configured', return_value=False)
async def test_save_grievance_ticket_no_db(mock_is_configured):
    """Test save_grievance_ticket when DB not configured."""
    result = await persistence_module.save_grievance_ticket(
        ticket_id="TICKET-001", user_id="user_123", category="data_deletion",
        status="open", sla_deadline=datetime.now(), description="Test ticket"
    )
    assert result is False


@pytest.mark.unit
@pytest.mark.asyncio
@patch.object(persistence_module, 'is_postgres_configured', return_value=False)
async def test_get_user_campaigns_no_db(mock_is_configured):
    """Test get_user_campaigns legacy wrapper when DB not configured."""
    result = await persistence_module.get_user_campaigns("user_123")
    assert result == []


@pytest.mark.unit
@pytest.mark.asyncio
@patch.object(persistence_module, 'is_postgres_configured', return_value=False)
async def test_delete_user_campaigns_no_db(mock_is_configured):
    """Test delete_user_campaigns legacy wrapper when DB not configured."""
    result = await persistence_module.delete_user_campaigns("user_123")
    assert result is False
