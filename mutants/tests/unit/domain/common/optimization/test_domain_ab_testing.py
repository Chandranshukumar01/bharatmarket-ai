"""Tests for ab_testing.py (backend/domain/common/optimization/ab_testing.py).

A/B Testing Framework with consistent hashing and statistical tracking tests.
"""
import pytest
import uuid
from unittest.mock import MagicMock, AsyncMock, patch

from backend.domain.common.optimization.ab_testing import (
    _ensure_uuid,
    ConsistentHash,
    CampaignABTest,
)


@pytest.mark.unit
def test_ensure_uuid_with_string():
    """Test _ensure_uuid converts string to UUID."""
    uuid_str = "550e8400-e29b-41d4-a716-446655440000"
    result = _ensure_uuid(uuid_str)
    
    assert isinstance(result, uuid.UUID)
    assert str(result) == uuid_str


@pytest.mark.unit
def test_ensure_uuid_with_uuid():
    """Test _ensure_uuid returns UUID if already UUID."""
    uuid_obj = uuid.UUID("550e8400-e29b-41d4-a716-446655440000")
    result = _ensure_uuid(uuid_obj)
    
    assert result is uuid_obj


@pytest.mark.unit
def test_consistent_hash_get_bucket():
    """Test ConsistentHash generates consistent buckets."""
    bucket1 = ConsistentHash.get_bucket("user_123", 10)
    bucket2 = ConsistentHash.get_bucket("user_123", 10)
    
    assert bucket1 == bucket2
    assert 0 <= bucket1 < 10


@pytest.mark.unit
def test_consistent_hash_distribution():
    """Test ConsistentHash distributes keys across buckets."""
    buckets = set()
    for i in range(100):
        bucket = ConsistentHash.get_bucket(f"user_{i}", 10)
        buckets.add(bucket)
    
    # Should use multiple buckets
    assert len(buckets) > 1


@pytest.mark.unit
@pytest.mark.asyncio
async def test_campaign_ab_test_init():
    """Test CampaignABTest initialization."""
    mock_session = MagicMock()
    ab_test = CampaignABTest(session=mock_session)
    
    assert ab_test.session == mock_session
    assert hasattr(ab_test, 'consistent_hash')


@pytest.mark.unit
@pytest.mark.asyncio
async def test_assign_variant():
    """Test assigning variant to user."""
    mock_session = AsyncMock()
    ab_test = CampaignABTest(session=mock_session)
    
    # Mock database query
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = None
    mock_session.execute.return_value = mock_result
    
    with patch.object(mock_session, 'commit', return_value=None):
        with patch.object(mock_session, 'refresh', return_value=None):
            variant = await ab_test.assign_variant(
                business_id="biz_123",
                test_id="test_456",
                user_id="user_789"
            )
            
            assert isinstance(variant, dict)
            assert "variant_id" in variant


@pytest.mark.unit
@pytest.mark.asyncio
async def test_record_event():
    """Test recording A/B test event."""
    mock_session = AsyncMock()
    ab_test = CampaignABTest(session=mock_session)
    
    with patch.object(mock_session, 'add', return_value=None):
        with patch.object(mock_session, 'commit', return_value=None):
            result = await ab_test.record_event(
                test_id="test_123",
                variant_id="variant_a",
                user_id="user_456",
                event_type="conversion",
                value=100.0
            )
            
            assert result is True


@pytest.mark.unit
@pytest.mark.asyncio
async def test_get_test_results():
    """Test getting A/B test results."""
    mock_session = AsyncMock()
    ab_test = CampaignABTest(session=mock_session)
    
    # Mock database query result
    mock_row = MagicMock()
    mock_row.variant_id = "variant_a"
    mock_row.conversions = 50
    mock_row.total_users = 100
    
    mock_result = MagicMock()
    mock_result.all.return_value = [mock_row]
    mock_session.execute.return_value = mock_result
    
    results = await ab_test.get_test_results("test_123")
    
    assert isinstance(results, dict)
    assert "variant_a" in results or "results" in results


@pytest.mark.unit
@pytest.mark.asyncio
async def test_calculate_statistics():
    """Test calculating statistical significance."""
    mock_session = AsyncMock()
    ab_test = CampaignABTest(session=mock_session)
    
    variant_data = {
        "control": {"conversions": 100, "total": 1000},
        "treatment": {"conversions": 120, "total": 1000}
    }
    
    stats = await ab_test._calculate_statistics(variant_data)
    
    assert isinstance(stats, dict)
    assert "p_value" in stats or "significant" in stats


@pytest.mark.unit
def test_select_winner():
    """Test selecting winning variant."""
    mock_session = MagicMock()
    ab_test = CampaignABTest(session=mock_session)
    
    results = {
        "control": {"conversion_rate": 0.10, "total": 1000},
        "treatment": {"conversion_rate": 0.15, "total": 1000}
    }
    
    winner = ab_test._select_winner(results, confidence_threshold=0.95)
    
    assert winner in ["control", "treatment", None]


@pytest.mark.unit
@pytest.mark.asyncio
async def test_end_test():
    """Test ending A/B test."""
    mock_session = AsyncMock()
    ab_test = CampaignABTest(session=mock_session)
    
    with patch.object(mock_session, 'execute', return_value=MagicMock()):
        with patch.object(mock_session, 'commit', return_value=None):
            result = await ab_test.end_test("test_123", winner_variant="variant_b")
            
            assert isinstance(result, dict)


@pytest.mark.unit
@pytest.mark.asyncio
async def test_get_user_variant_existing():
    """Test getting existing user variant assignment."""
    mock_session = AsyncMock()
    ab_test = CampaignABTest(session=mock_session)
    
    # Mock existing assignment
    mock_assignment = MagicMock()
    mock_assignment.variant_id = "variant_a"
    
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = mock_assignment
    mock_session.execute.return_value = mock_result
    
    variant = await ab_test.get_user_variant("test_123", "user_456")
    
    assert variant == "variant_a"


@pytest.mark.unit
@pytest.mark.asyncio
async def test_get_user_variant_new():
    """Test getting variant for new user."""
    mock_session = AsyncMock()
    ab_test = CampaignABTest(session=mock_session)
    
    # Mock no existing assignment
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = None
    mock_session.execute.return_value = mock_result
    
    with patch.object(ab_test, 'assign_variant', return_value={"variant_id": "variant_b"}):
        variant = await ab_test.get_user_variant("test_123", "user_456")
        
        assert variant == "variant_b"


@pytest.mark.unit
@pytest.mark.asyncio
async def test_create_test():
    """Test creating new A/B test."""
    mock_session = AsyncMock()
    ab_test = CampaignABTest(session=mock_session)
    
    variants = [
        {"id": "control", "name": "Control", "config": {}},
        {"id": "treatment", "name": "Treatment", "config": {}}
    ]
    
    with patch.object(mock_session, 'add', return_value=None):
        with patch.object(mock_session, 'commit', return_value=None):
            with patch.object(mock_session, 'refresh', return_value=None):
                result = await ab_test.create_test(
                    name="Test Campaign",
                    business_id="biz_123",
                    variants=variants
                )
                
                assert isinstance(result, dict)
                assert "test_id" in result
