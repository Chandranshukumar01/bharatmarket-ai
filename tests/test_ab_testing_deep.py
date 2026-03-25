"""Deep behavioral tests for A/B Testing Service.

Coverage Goal: 90%+ for ab_testing.py
"""

import pytest
from datetime import datetime
from unittest.mock import MagicMock, AsyncMock, patch
from typing import Dict, Any

from backend.services.optimization.ab_testing import (
    ConsistentHash,
    CampaignABTest,
)


# =============================================================================
# Test ConsistentHash
# =============================================================================

def test_consistent_hash_get_bucket():
    """Test ConsistentHash.get_bucket (Lines 27-30)."""
    # Same key should always give same bucket
    bucket1 = ConsistentHash.get_bucket("test_key", 10)
    bucket2 = ConsistentHash.get_bucket("test_key", 10)
    
    assert bucket1 == bucket2
    assert 0 <= bucket1 < 10


def test_consistent_hash_different_keys():
    """Test ConsistentHash distributes different keys."""
    buckets = set()
    for i in range(100):
        bucket = ConsistentHash.get_bucket(f"key_{i}", 10)
        buckets.add(bucket)
    
    # Should use multiple buckets
    assert len(buckets) > 1


def test_consistent_hash_different_num_buckets():
    """Test ConsistentHash with different bucket counts."""
    key = "test_key"
    
    bucket_5 = ConsistentHash.get_bucket(key, 5)
    bucket_10 = ConsistentHash.get_bucket(key, 10)
    
    assert 0 <= bucket_5 < 5
    assert 0 <= bucket_10 < 10


# =============================================================================
# Test CampaignABTest - assign_variant
# =============================================================================

@pytest.mark.asyncio
async def test_assign_variant_no_active_test():
    """Test assign_variant when no active test (Lines 59-61)."""
    mock_session = AsyncMock()
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = None
    mock_session.execute.return_value = mock_result
    
    ab_test = CampaignABTest(mock_session)
    
    with patch("backend.services.optimization.ab_testing.logger") as mock_logger:
        result = await ab_test.assign_variant("e8b111e1-45a2-4a0b-8d59-399a5c4d0a33", "f47ac10b-58cc-4372-a567-0e02b2c3d479")
        
        assert result["variant_id"] is None
        assert result["reason"] == "no_active_test"


@pytest.mark.asyncio
async def test_assign_variant_winner_already_selected():
    """Test assign_variant when winner already selected (Lines 64-72)."""
    mock_session = AsyncMock()
    
    # Mock test with winner
    mock_test = MagicMock()
    mock_test.winner_variant_id = "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d"
    mock_test.status = "completed"
    
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = mock_test
    mock_session.execute.return_value = mock_result
    
    # Mock winner variant
    mock_winner = MagicMock()
    mock_winner.id = "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d"
    mock_winner.name = "Winning Variant"
    mock_session.get.return_value = mock_winner
    
    ab_test = CampaignABTest(mock_session)
    
    result = await ab_test.assign_variant("e8b111e1-45a2-4a0b-8d59-399a5c4d0a33", "f47ac10b-58cc-4372-a567-0e02b2c3d479")
    
    assert result["variant_id"] == "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d"
    assert result["is_winner"] is True
    assert result["variant_name"] == "Winning Variant"


@pytest.mark.asyncio
async def test_assign_variant_no_variants():
    """Test assign_variant when no variants (Lines 80-82)."""
    mock_session = AsyncMock()
    
    # Mock test without winner
    mock_test = MagicMock()
    mock_test.winner_variant_id = None
    mock_test.status = "active"
    
    # First execute returns test
    test_result = MagicMock()
    test_result.scalar_one_or_none.return_value = mock_test
    
    # Second execute returns no variants
    variants_result = MagicMock()
    variants_result.scalars.return_value.all.return_value = []
    
    mock_session.execute.side_effect = [test_result, variants_result]
    
    ab_test = CampaignABTest(mock_session)
    
    with patch("backend.services.optimization.ab_testing.logger") as mock_logger:
        result = await ab_test.assign_variant("e8b111e1-45a2-4a0b-8d59-399a5c4d0a33", "f47ac10b-58cc-4372-a567-0e02b2c3d479")
        
        assert result["variant_id"] is None
        assert result["reason"] == "no_variants"


@pytest.mark.asyncio
async def test_assign_variant_existing_assignment():
    """Test assign_variant with existing user assignment (Lines 85-99)."""
    mock_session = AsyncMock()
    
    # Mock test
    mock_test = MagicMock()
    mock_test.winner_variant_id = None
    
    # Mock existing event
    mock_event = MagicMock()
    mock_event.variant_id = "d290f1ee-6c54-4b01-90e6-d701748f0851"
    
    # Mock variant
    mock_variant = MagicMock()
    mock_variant.name = "Variant A"
    mock_session.get.return_value = mock_variant
    
    # Execute results
    test_result = MagicMock()
    test_result.scalar_one_or_none.return_value = mock_test
    
    existing_result = MagicMock()
    existing_result.scalar_one_or_none.return_value = mock_event
    
    variants_result = MagicMock()
    variants_result.scalars.return_value.all.return_value = [mock_variant]
    
    mock_session.execute.side_effect = [test_result, variants_result, existing_result]
    
    ab_test = CampaignABTest(mock_session)
    
    result = await ab_test.assign_variant("e8b111e1-45a2-4a0b-8d59-399a5c4d0a33", "f47ac10b-58cc-4372-a567-0e02b2c3d479", user_id="123e4567-e89b-12d3-a456-426614174000")
    
    assert result["variant_id"] == "d290f1ee-6c54-4b01-90e6-d701748f0851"
    assert result["is_sticky"] is True


@pytest.mark.asyncio
async def test_assign_variant_new_assignment():
    """Test assign_variant with new assignment (Lines 101-126)."""
    mock_session = AsyncMock()
    
    # Mock test
    mock_test = MagicMock()
    mock_test.winner_variant_id = None
    mock_test.id = "f47ac10b-58cc-4372-a567-0e02b2c3d479"
    
    # Mock variant
    mock_variant = MagicMock()
    mock_variant.id = "d290f1ee-6c54-4b01-90e6-d701748f0851"
    mock_variant.name = "Variant A"
    mock_variant.impressions = 0
    
    # Execute results
    test_result = MagicMock()
    test_result.scalar_one_or_none.return_value = mock_test
    
    variants_result = MagicMock()
    variants_result.scalars.return_value.all.return_value = [mock_variant]
    
    # No existing assignment
    existing_result = MagicMock()
    existing_result.scalar_one_or_none.return_value = None
    
    mock_session.execute.side_effect = [test_result, variants_result, existing_result]
    
    ab_test = CampaignABTest(mock_session)
    
    result = await ab_test.assign_variant("e8b111e1-45a2-4a0b-8d59-399a5c4d0a33", "f47ac10b-58cc-4372-a567-0e02b2c3d479", user_id="123e4567-e89b-12d3-a456-426614174000")
    
    assert result["variant_id"] == "d290f1ee-6c54-4b01-90e6-d701748f0851"
    assert result["is_sticky"] is False
    assert "bucket" in result
    
    # Verify session interactions
    mock_session.add.assert_called_once()
    mock_session.commit.assert_called_once()


# =============================================================================
# Test CampaignABTest - record_conversion
# =============================================================================

@pytest.mark.asyncio
async def test_record_conversion_success():
    """Test record_conversion success (Lines 146-168)."""
    mock_session = AsyncMock()
    
    # Mock variant
    mock_variant = MagicMock()
    mock_variant.conversions = 0
    mock_variant.total_conversion_value = 0.0
    mock_session.get.return_value = mock_variant
    
    ab_test = CampaignABTest(mock_session)
    
    with patch.object(ab_test, 'check_statistical_significance', new_callable=AsyncMock):
        result = await ab_test.record_conversion(
            "f47ac10b-58cc-4372-a567-0e02b2c3d479", "d290f1ee-6c54-4b01-90e6-d701748f0851", "123e4567-e89b-12d3-a456-426614174000", 100.0
        )
        
        assert result is True
        mock_session.add.assert_called_once()
        mock_session.commit.assert_called_once()


@pytest.mark.asyncio
async def test_record_conversion_failure():
    """Test record_conversion failure (Lines 169-172)."""
    mock_session = AsyncMock()
    mock_session.commit.side_effect = Exception("DB error")
    
    ab_test = CampaignABTest(mock_session)
    
    with patch("backend.services.optimization.ab_testing.logger") as mock_logger:
        result = await ab_test.record_conversion("f47ac10b-58cc-4372-a567-0e02b2c3d479", "d290f1ee-6c54-4b01-90e6-d701748f0851")
        
        assert result is False
        mock_session.rollback.assert_called_once()


# =============================================================================
# Test CampaignABTest - get_test_statistics
# =============================================================================

@pytest.mark.asyncio
async def test_get_test_statistics():
    """Test get_test_statistics (Lines 174-217)."""
    mock_session = AsyncMock()
    
    # Mock result rows
    mock_row = MagicMock()
    mock_row.id = "d290f1ee-6c54-4b01-90e6-d701748f0851"
    mock_row.name = "Variant A"
    mock_row.impressions = 1000
    mock_row.conversions = 100
    mock_row.total_conversion_value = 5000.0
    
    mock_result = MagicMock()
    mock_result.all.return_value = [mock_row]
    mock_session.execute.return_value = mock_result
    
    ab_test = CampaignABTest(mock_session)
    
    with patch.object(ab_test, '_calculate_chi_square', new_callable=AsyncMock) as mock_chi:
        mock_chi.return_value = {"chi2": 5.0, "p_value": 0.01}
        
        result = await ab_test.get_test_statistics("f47ac10b-58cc-4372-a567-0e02b2c3d479")
        
        assert result["test_id"] == "f47ac10b-58cc-4372-a567-0e02b2c3d479"
        assert len(result["variants"]) == 1
        assert result["variants"][0]["conversion_rate"] == 10.0  # 100/1000 * 100
        assert result["total_impressions"] == 1000
        assert result["total_conversions"] == 100


# =============================================================================
# Test CampaignABTest - _calculate_chi_square
# =============================================================================

@pytest.mark.asyncio
async def test_calculate_chi_square_less_than_two_variants():
    """Test _calculate_chi_square with less than 2 variants (Lines 230-231, 242-243)."""
    mock_session = AsyncMock()
    
    mock_result = MagicMock()
    mock_result.all.return_value = [MagicMock()]  # Only 1 row
    mock_session.execute.return_value = mock_result
    
    ab_test = CampaignABTest(mock_session)
    
    result = await ab_test._calculate_chi_square("f47ac10b-58cc-4372-a567-0e02b2c3d479")
    
    assert result is None


@pytest.mark.asyncio
async def test_calculate_chi_square_success():
    """Test _calculate_chi_square success (Lines 245-254)."""
    mock_session = AsyncMock()
    
    # Mock two variants
    row1 = MagicMock()
    row1.id = "d290f1ee-6c54-4b01-90e6-d701748f0851"
    row1.impressions = 1000
    row1.conversions = 100
    
    row2 = MagicMock()
    row2.id = "f47ac10b-58cc-4372-a567-0e02b2c3d47a"
    row2.impressions = 1000
    row2.conversions = 150
    
    mock_result = MagicMock()
    mock_result.all.return_value = [row1, row2]
    mock_session.execute.return_value = mock_result
    
    ab_test = CampaignABTest(mock_session)
    
    with patch("backend.services.optimization.ab_testing.stats.chi2_contingency") as mock_chi2:
        mock_chi2.return_value = (5.0, 0.01, 1, [[100, 900], [150, 850]])
        result = await ab_test._calculate_chi_square("f47ac10b-58cc-4372-a567-0e02b2c3d479")
    
    assert result is not None
    assert "chi2" in result
    assert "p_value" in result
    assert "is_significant" in result
    assert "degrees_of_freedom" in result


@pytest.mark.asyncio
async def test_calculate_chi_square_failure():
    """Test _calculate_chi_square failure (Lines 255-257)."""
    mock_session = AsyncMock()
    
    with patch("backend.services.optimization.ab_testing.stats.chi2_contingency", side_effect=Exception("Stats error")):
        row1 = MagicMock()
        row1.id = "d290f1ee-6c54-4b01-90e6-d701748f0851"
        row1.impressions = 100
        row1.conversions = 10
        
        row2 = MagicMock()
        row2.id = "f47ac10b-58cc-4372-a567-0e02b2c3d47a"
        row2.impressions = 100
        row2.conversions = 15
        
        mock_result = MagicMock()
        mock_result.all.return_value = [row1, row2]
        mock_session.execute.return_value = mock_result
        
        ab_test = CampaignABTest(mock_session)
        
        with patch("backend.services.optimization.ab_testing.logger") as mock_logger:
            result = await ab_test._calculate_chi_square("f47ac10b-58cc-4372-a567-0e02b2c3d479")
            
            assert result is None


# =============================================================================
# Test CampaignABTest - check_statistical_significance
# =============================================================================

@pytest.mark.asyncio
async def test_check_statistical_significance_no_chi_square():
    """Test check_statistical_significance when no chi-square (Lines 267-268)."""
    mock_session = AsyncMock()
    ab_test = CampaignABTest(mock_session)
    
    with patch.object(ab_test, 'get_test_statistics', new_callable=AsyncMock) as mock_stats:
        mock_stats.return_value = {"chi_square": None, "variants": []}
        
        result = await ab_test.check_statistical_significance("f47ac10b-58cc-4372-a567-0e02b2c3d479")
        
        assert result is None


@pytest.mark.asyncio
async def test_check_statistical_significance_not_significant():
    """Test check_statistical_significance when not significant (Lines 279-293)."""
    mock_session = AsyncMock()
    ab_test = CampaignABTest(mock_session)
    
    with patch.object(ab_test, 'get_test_statistics', new_callable=AsyncMock) as mock_stats:
        mock_stats.return_value = {
            "chi_square": {"is_significant": False, "p_value": 0.5},
            "variants": [{"conversions": 50}]
        }
        
        result = await ab_test.check_statistical_significance("f47ac10b-58cc-4372-a567-0e02b2c3d479")
        
        assert result is None


@pytest.mark.asyncio
async def test_check_statistical_significance_insufficient_data():
    """Test check_statistical_significance with insufficient data (Lines 275-277)."""
    mock_session = AsyncMock()
    ab_test = CampaignABTest(mock_session)
    
    with patch.object(ab_test, 'get_test_statistics', new_callable=AsyncMock) as mock_stats:
        mock_stats.return_value = {
            "chi_square": {"is_significant": True, "p_value": 0.01},
            "variants": [{"conversions": 50}, {"conversions": 60}]  # Less than 100 each
        }
        
        result = await ab_test.check_statistical_significance("f47ac10b-58cc-4372-a567-0e02b2c3d479")
        
        assert result is None


@pytest.mark.asyncio
async def test_check_statistical_significance_winner_selected():
    """Test check_statistical_significance auto-selects winner (Lines 279-291)."""
    mock_session = AsyncMock()
    
    # Mock test
    mock_test = MagicMock()
    mock_session.get.return_value = mock_test
    
    ab_test = CampaignABTest(mock_session)
    
    with patch.object(ab_test, 'get_test_statistics', new_callable=AsyncMock) as mock_stats:
        mock_stats.return_value = {
            "chi_square": {"is_significant": True, "p_value": 0.01},
            "variants": [
                {"variant_id": "d290f1ee-6c54-4b01-90e6-d701748f0851", "name": "Variant 1", "conversion_rate": 15.0, "conversions": 150},
                {"variant_id": "f47ac10b-58cc-4372-a567-0e02b2c3d47a", "name": "Variant 2", "conversion_rate": 10.0, "conversions": 100}
            ]
        }
        
        with patch.object(ab_test, 'select_winner', new_callable=AsyncMock) as mock_select:
            mock_select.return_value = True
            
            result = await ab_test.check_statistical_significance("f47ac10b-58cc-4372-a567-0e02b2c3d479")
            
            assert result == "d290f1ee-6c54-4b01-90e6-d701748f0851"  # Winner is v1 with higher conversion rate
            mock_select.assert_called_once_with("f47ac10b-58cc-4372-a567-0e02b2c3d479", "d290f1ee-6c54-4b01-90e6-d701748f0851")


# =============================================================================
# Test CampaignABTest - select_winner
# =============================================================================

@pytest.mark.asyncio
async def test_select_winner_success():
    """Test select_winner success (Lines 305-316)."""
    mock_session = AsyncMock()
    
    # Mock test
    mock_test = MagicMock()
    mock_test.winner_variant_id = None
    mock_test.status = "active"
    mock_session.get.return_value = mock_test
    
    ab_test = CampaignABTest(mock_session)
    
    result = await ab_test.select_winner("f47ac10b-58cc-4372-a567-0e02b2c3d479", "d290f1ee-6c54-4b01-90e6-d701748f0851")
    
    assert result is True
    assert str(mock_test.winner_variant_id) == "d290f1ee-6c54-4b01-90e6-d701748f0851"
    assert mock_test.status == "completed"
    assert mock_test.completed_at is not None
    mock_session.commit.assert_called_once()


@pytest.mark.asyncio
async def test_select_winner_test_not_found():
    """Test select_winner when test not found (Lines 307-308)."""
    mock_session = AsyncMock()
    mock_session.get.return_value = None
    
    ab_test = CampaignABTest(mock_session)
    
    result = await ab_test.select_winner("f47ac10b-58cc-4372-a567-0e02b2c3d479", "d290f1ee-6c54-4b01-90e6-d701748f0851")
    
    assert result is False


@pytest.mark.asyncio
async def test_select_winner_failure():
    """Test select_winner failure (Lines 317-320)."""
    mock_session = AsyncMock()
    mock_session.commit.side_effect = Exception("DB error")
    
    # Mock test
    mock_test = MagicMock()
    mock_session.get.return_value = mock_test
    
    ab_test = CampaignABTest(mock_session)
    
    with patch("backend.services.optimization.ab_testing.logger") as mock_logger:
        result = await ab_test.select_winner("f47ac10b-58cc-4372-a567-0e02b2c3d479", "d290f1ee-6c54-4b01-90e6-d701748f0851")
        
        assert result is False
        mock_session.rollback.assert_called_once()


# =============================================================================
# Test CampaignABTest - create_test
# =============================================================================

@pytest.mark.asyncio
async def test_create_test():
    """Test create_test (Lines 322-357)."""
    mock_session = AsyncMock()
    
    # Mock test that will be created
    mock_test = MagicMock()
    mock_test.id = "f47ac10b-58cc-4372-a567-0e02b2c3d479"
    
    # Mock the add operation to set id
    def mock_add(obj):
        if hasattr(obj, 'id'):
            obj.id = "f47ac10b-58cc-4372-a567-0e02b2c3d479"
    
    mock_session.add.side_effect = mock_add
    mock_session.flush = AsyncMock()
    
    ab_test = CampaignABTest(mock_session)
    
    variants = [
        {"name": "Variant A", "description": "Control"},
        {"name": "Variant B", "description": "Treatment", "traffic_percentage": 50}
    ]
    
    result = await ab_test.create_test("My Test", "e8b111e1-45a2-4a0b-8d59-399a5c4d0a33", variants)
    
    import uuid
    assert isinstance(result, (str, uuid.UUID))
    assert mock_session.add.call_count == 3  # 1 test + 2 variants
    mock_session.commit.assert_called_once()
