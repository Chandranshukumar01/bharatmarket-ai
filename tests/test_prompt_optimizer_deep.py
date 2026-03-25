"""Deep behavioral tests for Prompt Optimizer Service.

Coverage Goal: 90%+ for prompt_optimizer.py
"""

import pytest
from datetime import datetime
from unittest.mock import patch, MagicMock, AsyncMock
from typing import Dict, Any

from backend.services.prompt_optimizer import (
    PromptVariant,
    PromptABTest,
    get_prompt_optimizer,
    _prompt_optimizer,
)


# =============================================================================
# Test PromptVariant Dataclass
# =============================================================================

def test_prompt_variant_creation():
    """Test PromptVariant dataclass creation (Lines 23-30)."""
    variant = PromptVariant(
        name="test_variant",
        version=1,
        template="Hello {name}!",
        description="Test description"
    )
    
    assert variant.name == "test_variant"
    assert variant.version == 1
    assert variant.template == "Hello {name}!"
    assert variant.description == "Test description"


def test_prompt_variant_render_success():
    """Test PromptVariant.render with valid keys (Lines 32-39)."""
    variant = PromptVariant(
        name="test",
        version=1,
        template="Hello {name}! You are {age} years old."
    )
    
    result = variant.render(name="Alice", age="30")
    
    assert result == "Hello Alice! You are 30 years old."


def test_prompt_variant_render_missing_key():
    """Test PromptVariant.render with missing key (Lines 36-39)."""
    variant = PromptVariant(
        name="test",
        version=1,
        template="Hello {name}!"
    )
    
    with patch("backend.services.prompt_optimizer.logger") as mock_logger:
        result = variant.render()  # Missing 'name'
        
        # Should return original template
        assert result == "Hello {name}!"
        mock_logger.warning.assert_called_once()


# =============================================================================
# Test PromptABTest
# =============================================================================

def test_prompt_abtest_init():
    """Test PromptABTest initialization (Lines 169-170)."""
    abtest = PromptABTest()
    
    assert abtest.active_tests == {}


def test_get_variant_for_test_success():
    """Test get_variant_for_test returns variant (Lines 172-208)."""
    abtest = PromptABTest()
    
    variant = abtest.get_variant_for_test(
        test_id="campaign_generation",
        business_type="retail"
    )
    
    assert isinstance(variant, PromptVariant)
    assert variant.name in ["basic", "cultural_deep", "competitive_urgency"]


def test_get_variant_for_test_consistent():
    """Test get_variant_for_test returns consistent variant for same input (Lines 199-208)."""
    abtest = PromptABTest()
    
    variant1 = abtest.get_variant_for_test(
        test_id="campaign_generation",
        business_type="retail"
    )
    variant2 = abtest.get_variant_for_test(
        test_id="campaign_generation",
        business_type="retail"
    )
    
    # Same business_type should get same variant
    assert variant1.name == variant2.name


def test_get_variant_for_test_force_variant():
    """Test get_variant_for_test with force_variant (Lines 191-197)."""
    abtest = PromptABTest()
    
    variant = abtest.get_variant_for_test(
        test_id="campaign_generation",
        business_type="retail",
        force_variant="basic"
    )
    
    assert variant.name == "basic"


def test_get_variant_for_test_force_variant_not_found():
    """Test get_variant_for_test with invalid force_variant (Lines 195-197)."""
    abtest = PromptABTest()
    
    with patch("backend.services.prompt_optimizer.logger") as mock_logger:
        variant = abtest.get_variant_for_test(
            test_id="campaign_generation",
            business_type="retail",
            force_variant="nonexistent"
        )
        
        # Should fallback to hash assignment
        assert variant.name in ["basic", "cultural_deep", "competitive_urgency"]
        mock_logger.warning.assert_called_once()


def test_get_variant_for_test_no_variants():
    """Test get_variant_for_test raises when no variants (Lines 187-188)."""
    abtest = PromptABTest()
    
    with pytest.raises(ValueError) as exc_info:
        abtest.get_variant_for_test(
            test_id="nonexistent_test",
            business_type="retail"
        )
    
    assert "No variants found" in str(exc_info.value)


def test_get_all_variants():
    """Test get_all_variants returns all variants (Lines 210-212)."""
    abtest = PromptABTest()
    
    variants = abtest.get_all_variants("campaign_generation")
    
    assert len(variants) == 3
    assert all(isinstance(v, PromptVariant) for v in variants)


def test_get_all_variants_empty():
    """Test get_all_variants returns empty list for unknown test."""
    abtest = PromptABTest()
    
    variants = abtest.get_all_variants("nonexistent")
    
    assert variants == []


# =============================================================================
# Test record_prompt_result
# =============================================================================

@pytest.mark.asyncio
async def test_record_prompt_result_no_model():
    """Test record_prompt_result when PromptTestResult not available (Lines 228-232)."""
    abtest = PromptABTest()
    
    with patch("backend.services.prompt_optimizer.PromptTestResult", None):
        with patch("backend.services.prompt_optimizer.logger") as mock_logger:
            result = await abtest.record_prompt_result(
                campaign_run_id=1,
                variant_name="basic",
                outcome={"revenue": 100, "spend": 50}
            )
            
            assert result is None
            mock_logger.warning.assert_called_once()


@pytest.mark.asyncio
async def test_record_prompt_result_no_session():
    """Test record_prompt_result when no session (Lines 235-237)."""
    abtest = PromptABTest()
    
    with patch("backend.services.db_models.PromptTestResult"):
        with patch("backend.services.prompt_optimizer.get_async_session") as mock_get_session:
            mock_get_session.return_value.__aenter__ = AsyncMock(return_value=None)
            mock_get_session.return_value.__aexit__ = AsyncMock(return_value=False)
            
            result = await abtest.record_prompt_result(
                campaign_run_id=1,
                variant_name="basic",
                outcome={"revenue": 100, "spend": 50}
            )
            
            assert result is None


@pytest.mark.asyncio
async def test_record_prompt_result_campaign_not_found():
    """Test record_prompt_result when campaign not found (Lines 240-243)."""
    abtest = PromptABTest()
    
    with patch("backend.services.db_models.PromptTestResult"):
        with patch("backend.services.prompt_optimizer.get_async_session") as mock_get_session:
            mock_session = AsyncMock()
            mock_session.get.return_value = None
            mock_get_session.return_value.__aenter__ = AsyncMock(return_value=mock_session)
            mock_get_session.return_value.__aexit__ = AsyncMock(return_value=False)
            
            with patch("backend.services.prompt_optimizer.logger") as mock_logger:
                result = await abtest.record_prompt_result(
                    campaign_run_id=999,
                    variant_name="basic",
                    outcome={"revenue": 100, "spend": 50}
                )
                
                assert result is None
                mock_logger.warning.assert_called_once()


@pytest.mark.asyncio
async def test_record_prompt_result_success():
    """Test record_prompt_result saves to DB (Lines 234-281)."""
    abtest = PromptABTest()

    with patch("backend.services.prompt_optimizer.PromptTestResult") as mock_prompt_result:
        with patch("backend.services.prompt_optimizer.get_async_session") as mock_get_session:
            mock_session = AsyncMock()
            
            # Mock campaign
            mock_campaign = MagicMock()
            mock_campaign.business_type = "retail"
            mock_campaign.city = "jaipur"
            mock_session.get.return_value = mock_campaign
            
            # Mock result
            mock_result = MagicMock()
            mock_result.id = 123
            mock_prompt_result.return_value = mock_result
            
            mock_get_session.return_value.__aenter__ = AsyncMock(return_value=mock_session)
            mock_get_session.return_value.__aexit__ = AsyncMock(return_value=False)
            
            with patch("backend.services.prompt_optimizer.logger") as mock_logger:
                result = await abtest.record_prompt_result(
                    campaign_run_id=1,
                    variant_name="basic",
                    outcome={
                        "revenue": 200,
                        "spend": 100,
                        "clicks": 50,
                        "conversions": 10,
                        "impressions": 1000
                    }
                )
                
                assert result == 123
                mock_session.add.assert_called_once()
                mock_session.commit.assert_called_once()
                mock_logger.info.assert_called_once()


@pytest.mark.asyncio
async def test_record_prompt_result_exception():
    """Test record_prompt_result handles exception (Lines 279-281)."""
    abtest = PromptABTest()
    
    with patch("backend.services.db_models.PromptTestResult"):
        with patch("backend.services.prompt_optimizer.get_async_session") as mock_get_session:
            mock_get_session.side_effect = Exception("DB error")
            
            with patch("backend.services.prompt_optimizer.logger") as mock_logger:
                result = await abtest.record_prompt_result(
                    campaign_run_id=1,
                    variant_name="basic",
                    outcome={"revenue": 100}
                )
                
                assert result is None
                mock_logger.error.assert_called_once()


# =============================================================================
# Test get_variant_performance
# =============================================================================

@pytest.mark.asyncio
async def test_get_variant_performance_no_model():
    """Test get_variant_performance when PromptTestResult not available (Lines 292-295)."""
    abtest = PromptABTest()
    
    with patch("backend.services.db_models.PromptTestResult", None):
        result = await abtest.get_variant_performance("campaign_generation")
        
        assert "error" in result


@pytest.mark.asyncio
async def test_get_variant_performance_no_session():
    """Test get_variant_performance when no session (Lines 298-300)."""
    abtest = PromptABTest()
    
    with patch("backend.services.db_models.PromptTestResult"):
        with patch("backend.services.prompt_optimizer.get_async_session") as mock_get_session:
            mock_get_session.return_value.__aenter__ = AsyncMock(return_value=None)
            mock_get_session.return_value.__aexit__ = AsyncMock(return_value=False)
            
            result = await abtest.get_variant_performance("campaign_generation")
            
            assert "error" in result
            assert "Database not available" in result["error"]


@pytest.mark.asyncio
async def test_get_variant_performance_no_data():
    """Test get_variant_performance when no data exists (Lines 337-346)."""
    abtest = PromptABTest()
    
    with patch("backend.services.db_models.PromptTestResult"):
        with patch("backend.services.prompt_optimizer.get_async_session") as mock_get_session:
            mock_session = AsyncMock()
            
            # Mock execute returning empty
            mock_result = MagicMock()
            mock_result.fetchone.return_value = None
            mock_session.execute.return_value = mock_result
            
            mock_get_session.return_value.__aenter__ = AsyncMock(return_value=mock_session)
            mock_get_session.return_value.__aexit__ = AsyncMock(return_value=False)
            
            result = await abtest.get_variant_performance("campaign_generation")
            
            assert result["test_id"] == "campaign_generation"
            assert result["test_status"] == "collecting_data"
            assert result["winner"] is None


@pytest.mark.asyncio
async def test_get_variant_performance_with_data():
    """Test get_variant_performance with data (Lines 322-346)."""
    abtest = PromptABTest()
    
    with patch("backend.services.db_models.PromptTestResult"):
        with patch("backend.services.prompt_optimizer.get_async_session") as mock_get_session:
            mock_session = AsyncMock()
            
            # Mock execute returning data
            mock_row = MagicMock()
            mock_row.avg_roas = 2.5
            mock_row.avg_conv_rate = 0.15
            mock_row.avg_ctr = 0.05
            mock_row.sample_size = 20
            mock_row.roas_stddev = 0.5
            mock_result = MagicMock()
            mock_result.fetchone.return_value = mock_row
            mock_session.execute.return_value = mock_result
            
            mock_get_session.return_value.__aenter__ = AsyncMock(return_value=mock_session)
            mock_get_session.return_value.__aexit__ = AsyncMock(return_value=False)
            
            result = await abtest.get_variant_performance(
                "campaign_generation",
                min_samples=10
            )
            
            assert result["test_id"] == "campaign_generation"
            assert result["test_status"] == "active"
            assert "variants" in result
            # Should have a winner since data meets min_samples
            assert result["winner"] is not None


@pytest.mark.asyncio
async def test_get_variant_performance_exception():
    """Test get_variant_performance handles exception (Lines 375-377)."""
    abtest = PromptABTest()
    
    with patch("backend.services.db_models.PromptTestResult"):
        with patch("backend.services.prompt_optimizer.get_async_session") as mock_get_session:
            mock_get_session.side_effect = Exception("DB error")
            
            with patch("backend.services.prompt_optimizer.logger"):
                result = await abtest.get_variant_performance("campaign_generation")
                
                assert "error" in result


# =============================================================================
# Test _calculate_confidence_interval
# =============================================================================

def test_calculate_confidence_interval_normal():
    """Test _calculate_confidence_interval with valid data (Lines 379-392)."""
    abtest = PromptABTest()
    
    result = abtest._calculate_confidence_interval(mean=2.0, stddev=0.5, n=100)
    
    assert len(result) == 2
    assert result[0] < result[1]  # lower < upper
    assert result[0] < 2.0  # lower bound below mean
    assert result[1] > 2.0  # upper bound above mean


def test_calculate_confidence_interval_insufficient_data():
    """Test _calculate_confidence_interval with n < 2 (Lines 383-384)."""
    abtest = PromptABTest()
    
    result = abtest._calculate_confidence_interval(mean=2.0, stddev=0.5, n=1)
    
    assert result == (2.0, 2.0)


def test_calculate_confidence_interval_zero_stddev():
    """Test _calculate_confidence_interval with zero stddev (Lines 383-384)."""
    abtest = PromptABTest()
    
    result = abtest._calculate_confidence_interval(mean=2.0, stddev=0, n=100)
    
    assert result == (2.0, 2.0)


# =============================================================================
# Test get_winning_variant
# =============================================================================

def test_get_winning_variant_found():
    """Test get_winning_variant returns active test (Lines 394-396)."""
    abtest = PromptABTest()
    abtest.active_tests["campaign_generation"] = "cultural_deep"
    
    result = abtest.get_winning_variant("campaign_generation")
    
    assert result == "cultural_deep"


def test_get_winning_variant_not_found():
    """Test get_winning_variant returns None when not set."""
    abtest = PromptABTest()
    
    result = abtest.get_winning_variant("nonexistent")
    
    assert result is None


# =============================================================================
# Test Global Instance
# =============================================================================

def test_global_prompt_optimizer():
    """Test global _prompt_optimizer instance (Line 400)."""
    assert _prompt_optimizer is None  # Initially None


def test_get_prompt_optimizer_singleton():
    """Test get_prompt_optimizer returns singleton (Lines 403-408)."""
    # Reset global
    import backend.services.prompt_optimizer as po_module
    original = po_module._prompt_optimizer
    po_module._prompt_optimizer = None
    
    try:
        optimizer1 = get_prompt_optimizer()
        optimizer2 = get_prompt_optimizer()
        
        assert optimizer1 is optimizer2
        assert isinstance(optimizer1, PromptABTest)
    finally:
        po_module._prompt_optimizer = original
