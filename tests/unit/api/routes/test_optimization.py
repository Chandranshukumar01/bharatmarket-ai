"""Tests for optimization.py (backend/api/routes/optimization.py).

Revenue Optimization API Routes tests.
"""
import pytest
from unittest.mock import MagicMock, AsyncMock, patch
from fastapi import HTTPException
from uuid import UUID

from backend.api.routes.optimization import (
    router,
    ConversionRecordRequest,
    run_prompt_optimization,
    get_prompt_optimization_status,
)


@pytest.mark.unit
def test_conversion_record_request_model():
    """Test ConversionRecordRequest model."""
    request = ConversionRecordRequest(
        campaign_id=123,
        actual_roi=2.5
    )
    
    assert request.campaign_id == 123
    assert request.actual_roi == 2.5


@pytest.mark.unit
@pytest.mark.asyncio
@patch('backend.domain.analytics.auto_optimizer.AutoOptimizer.optimize_campaign_generation')
@patch('backend.domain.campaign.optimizer.get_auto_optimizer')
async def test_run_prompt_optimization_success(mock_get_optimizer, mock_optimize):
    """Test successful prompt optimization run."""
    # Mock the auto optimizer
    mock_optimizer = AsyncMock()
    mock_get_optimizer.return_value = mock_optimizer
    
    # Mock the optimize_campaign_generation method directly
    mock_optimize.return_value = {
        "status": "optimized",
        "action": "Switched default prompt to variant_b",
        "expected_improvement": "1.50x ROAS",
        "confidence": 0.95,
        "winner_stats": {"avg_roas": 1.5, "confidence": 0.95}
    }
    
    result = await run_prompt_optimization()
    
    assert result["status"] == "optimized"
    assert "winner_stats" in result


@pytest.mark.unit
@pytest.mark.asyncio
@patch('backend.domain.ai.prompt_optimizer.get_prompt_optimizer', create=True)
async def test_run_prompt_optimization_error(mock_get_optimizer):
    """Test prompt optimization with error."""
    mock_prompt_tester = AsyncMock()
    mock_prompt_tester.get_variant_performance.side_effect = Exception("Optimization failed")
    mock_get_optimizer.return_value = mock_prompt_tester
    
    with pytest.raises(HTTPException) as exc_info:
        await run_prompt_optimization()
    
    assert exc_info.value.status_code == 500


@pytest.mark.unit
@pytest.mark.asyncio
@patch('backend.domain.analytics.auto_optimizer.AutoOptimizer.get_all_variant_stats')
@patch('backend.api.routes.optimization.get_auto_optimizer')
async def test_get_prompt_optimization_status_success(mock_get_optimizer, mock_get_stats):
    """Test getting prompt optimization status."""
    # Mock the auto optimizer
    mock_optimizer = AsyncMock()
    mock_optimizer.get_current_default_variant.return_value = "variant_a"
    mock_optimizer.auto_optimize_threshold = 0.05
    mock_get_optimizer.return_value = mock_optimizer
    
    # Mock the get_all_variant_stats method directly
    mock_get_stats.return_value = {
        "variant_a": {"conversion_rate": 0.12, "samples": 1000},
        "variant_b": {"conversion_rate": 0.15, "samples": 1000}
    }
    
    result = await get_prompt_optimization_status()
    
    assert "current_default_variant" in result
    assert "variant_performance" in result


@pytest.mark.unit
@pytest.mark.asyncio
@patch('backend.api.routes.optimization.get_auto_optimizer')
async def test_get_prompt_optimization_status_error(mock_get_optimizer):
    """Test getting prompt optimization status with error."""
    mock_optimizer = AsyncMock()
    mock_optimizer.get_current_default_variant.side_effect = Exception("Status unavailable")
    mock_get_optimizer.return_value = mock_optimizer
    
    with pytest.raises(HTTPException) as exc_info:
        await get_prompt_optimization_status()
    
    assert exc_info.value.status_code == 500
