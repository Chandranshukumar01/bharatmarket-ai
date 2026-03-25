"""
Surgical tests for auto_optimizer.py to reach 90% coverage.
Targeted tests for specific uncovered lines identified by coverage report.
"""

import pytest
import asyncio
import sys
from unittest.mock import AsyncMock, MagicMock, patch, Mock
import numpy as np
from datetime import datetime

from backend.services.auto_optimizer import (
    AutoOptimizer,
    CampaignPerformance,
    CampaignPerformanceAnalyzer,
    OptimizationRecommendation,
    get_auto_optimizer,
    start_auto_optimizer,
    stop_auto_optimizer,
)


class TestCalculateTrendsEdgeCases:
    """Test line 88: Cannot split data for trend analysis"""

    def test_calculate_trends_cannot_split_data(self):
        """Test line 88: when data cannot be split for trend analysis."""
        analyzer = CampaignPerformanceAnalyzer(min_samples=10)
        
        # Create performances where split results in empty recent or older
        # With exactly 2 items, split_idx = 1, recent = [1:], older = [:1]
        # Both are non-empty, so let's try with 1 item
        performances = [
            CampaignPerformance(
                campaign_id=1,
                city="test",
                festival="diwali",
                business_type="retail",
                budget=1000.0,
                ctr=0.05,
                conversion_rate=0.02,
                cost_per_acquisition=50.0,
                engagement_score=0.6,
                roi=1.5,
                timestamp=datetime.now(),
            )
        ]
        
        result = analyzer.calculate_trends(performances)
        
        # With only 1 item, split_idx = 0, so recent is empty
        assert result == {"error": "Insufficient data for trend analysis"}


class TestOptimizationLoopExceptions:
    """Test lines 199-206: Exception handling in _optimization_loop"""

    @pytest.mark.asyncio
    async def test_optimization_loop_exception_handling(self):
        """Test lines 204-206: Exception handling with 5-min retry."""
        optimizer = AutoOptimizer()
        optimizer.running = True
        optimizer.optimization_interval = 0.01  # 10ms for fast test
        
        # Mock _run_optimization_cycle to raise exception
        call_count = 0
        async def mock_cycle():
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise Exception("Test error")
            else:
                # Stop after second call
                optimizer.running = False
        
        optimizer._run_optimization_cycle = mock_cycle
        
        # Run the loop with mocked sleep to avoid 5-minute retry delay
        with patch("asyncio.sleep", new_callable=AsyncMock) as mock_sleep:
            await optimizer._optimization_loop()
        
        # Should have been called twice (first fails, second stops)
        assert call_count == 2
        mock_sleep.assert_called()


class TestDBExceptionPaths:
    """Test lines 475-477, 478-480, 499-539, 541-545: DB exception handling"""

    @pytest.mark.asyncio
    async def test_get_active_campaigns_sqlalchemy_exception(self):
        """Test lines 478-480: Exception handling in _get_active_campaigns."""
        optimizer = AutoOptimizer()
        
        with patch("backend.services.auto_optimizer.logger") as mock_logger:
            with patch("backend.services.db_models.CampaignRun") as MockCampaignRun:
                with patch("backend.db.session_v2.get_async_session") as mock_get_session:
                    # Mock session that raises exception on execute
                    mock_session = AsyncMock()
                    mock_session.execute.side_effect = Exception("DB connection failed")
                    mock_get_session.return_value.__aenter__ = AsyncMock(return_value=mock_session)
                    mock_get_session.return_value.__aexit__ = AsyncMock(return_value=None)
                    
                    result = await optimizer._get_active_campaigns()
                    
                    assert result == []
                    mock_logger.warning.assert_called_once()
                    assert "Failed to fetch active campaigns" in mock_logger.warning.call_args[0][0]

    @pytest.mark.asyncio
    async def test_fetch_performance_exception_path(self):
        """Test lines 541-545: Exception handling in _fetch_performance."""
        optimizer = AutoOptimizer()
        
        with patch("backend.services.auto_optimizer.logger") as mock_logger:
            with patch("backend.services.db_models.CampaignOutcome") as MockOutcome:
                with patch("backend.services.db_models.CampaignRun") as MockRun:
                    with patch("backend.db.session_v2.get_async_session") as mock_get_session:
                        # Mock session that raises exception
                        mock_session = AsyncMock()
                        mock_session.execute.side_effect = Exception("DB query failed")
                        mock_get_session.return_value.__aenter__ = AsyncMock(return_value=mock_session)
                        mock_get_session.return_value.__aexit__ = AsyncMock(return_value=None)
                        
                        result = await optimizer._fetch_performance(123)
                        
                        assert result == []
                        mock_logger.warning.assert_called_once()
                        assert "Failed to fetch performance" in mock_logger.warning.call_args[0][0]

    @pytest.mark.asyncio
    async def test_fetch_performance_no_campaign_found(self):
        """Test lines 502-503: Return empty when campaign not found."""
        optimizer = AutoOptimizer()
        
        with patch("backend.services.db_models.CampaignOutcome") as MockOutcome:
            with patch("backend.services.db_models.CampaignRun") as MockRun:
                with patch("backend.db.session_v2.get_async_session") as mock_get_session:
                    # Mock session with no campaign found
                    mock_session = AsyncMock()
                    mock_result = MagicMock()
                    mock_result.scalar_one_or_none.return_value = None
                    mock_session.execute.return_value = mock_result
                    mock_get_session.return_value.__aenter__ = AsyncMock(return_value=mock_session)
                    mock_get_session.return_value.__aexit__ = AsyncMock(return_value=None)
                    
                    result = await optimizer._fetch_performance(123)
                    
                    assert result == []


class TestRedisExceptionPaths:
    """Test lines 703-705, 717-718: Redis exception handling"""

    @pytest.mark.asyncio
    async def test_set_default_variant_redis_exception(self):
        """Test lines 703-705: Redis exception handling in _set_default_variant."""
        optimizer = AutoOptimizer()
        
        with patch("backend.services.auto_optimizer.logger") as mock_logger:
            # Mock the import inside the function
            mock_redis = AsyncMock()
            mock_redis.set.side_effect = Exception("Redis connection failed")
            
            with patch("backend.services.clients.get_redis_client", return_value=mock_redis):
                # Should not raise, just log warning
                await optimizer._set_default_variant("test_id", "variant_a")
                
                mock_logger.warning.assert_called_once()
                assert "Failed to set default variant" in mock_logger.warning.call_args[0][0]

    @pytest.mark.asyncio
    async def test_get_current_default_variant_redis_exception(self):
        """Test lines 717-718: Redis exception handling in get_current_default_variant."""
        optimizer = AutoOptimizer()
        
        mock_redis = AsyncMock()
        mock_redis.get.side_effect = Exception("Redis connection failed")
        
        with patch("backend.services.clients.get_redis_client", return_value=mock_redis):
            # Should return 'basic' on exception
            result = await optimizer.get_current_default_variant("test_id")
            
            assert result == "basic"

    @pytest.mark.asyncio
    async def test_get_current_default_variant_none_result(self):
        """Test line 715: Return 'basic' when Redis returns None."""
        optimizer = AutoOptimizer()
        
        mock_redis = AsyncMock()
        mock_redis.get.return_value = None
        
        with patch("backend.services.clients.get_redis_client", return_value=mock_redis):
            result = await optimizer.get_current_default_variant("test_id")
            
            assert result == "basic"


class TestGetVariantStatsEdgeCases:
    """Test lines 636-643, 658-667: _get_variant_stats edge cases"""

    @pytest.mark.asyncio
    async def test_get_variant_stats_no_results(self):
        """Test lines 636-643: Return zeros when no results found."""
        optimizer = AutoOptimizer()
        
        with patch("backend.services.db_models.PromptTestResult") as MockResult:
            with patch("backend.db.session_v2.get_async_session") as mock_get_session:
                mock_session = AsyncMock()
                mock_result = MagicMock()
                mock_result.fetchone.return_value = None  # No results
                mock_session.execute.return_value = mock_result
                mock_get_session.return_value.__aenter__ = AsyncMock(return_value=mock_session)
                mock_get_session.return_value.__aexit__ = AsyncMock(return_value=None)
                
                result = await optimizer._get_variant_stats("test_variant")
                
                assert result["avg_roas"] == 0
                assert result["sample_size"] == 0
                assert result["confidence"] == 0

    @pytest.mark.asyncio
    async def test_get_variant_stats_exception(self):
        """Test lines 658-667: Exception handling in _get_variant_stats."""
        optimizer = AutoOptimizer()
        
        with patch("backend.services.auto_optimizer.logger") as mock_logger:
            with patch("backend.services.db_models.PromptTestResult") as MockResult:
                with patch("backend.db.session_v2.get_async_session") as mock_get_session:
                    mock_session = AsyncMock()
                    mock_session.execute.side_effect = Exception("DB error")
                    mock_get_session.return_value.__aenter__ = AsyncMock(return_value=mock_session)
                    mock_get_session.return_value.__aexit__ = AsyncMock(return_value=None)
                    
                    result = await optimizer._get_variant_stats("test_variant")
                    
                    assert result["avg_roas"] == 0
                    assert result["sample_size"] == 0
                    assert "error" in result
                    mock_logger.warning.assert_called_once()


class TestGetActiveCampaignsEdgeCases:
    """Test lines 475-477: SQL execution in _get_active_campaigns"""

    @pytest.mark.asyncio
    async def test_get_active_campaigns_query_execution(self):
        """Test lines 475-477: Verify SQL query execution path."""
        optimizer = AutoOptimizer()
        
        # Mock the modules that are imported inside the function
        mock_campaign_run = MagicMock()
        mock_campaign_run.id = 1
        mock_campaign_run.expected_roi = 1.5
        
        # Create mock session that returns campaign IDs
        mock_session = MagicMock()
        mock_result = MagicMock()
        mock_result.fetchall.return_value = [(1,), (2,), (3,)]
        mock_session.execute = AsyncMock(return_value=mock_result)
        
        mock_session_manager = AsyncMock()
        mock_session_manager.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session_manager.__aexit__ = AsyncMock(return_value=None)
        
        mock_get_session = MagicMock(return_value=mock_session_manager)
        
        with patch.dict("sys.modules", {
            "backend.services.db_models": MagicMock(CampaignRun=mock_campaign_run),
            "backend.db.session_v2": MagicMock(get_async_session=mock_get_session),
        }):
            # Also patch the actual imports in auto_optimizer
            with patch("backend.services.auto_optimizer.CampaignRun", mock_campaign_run, create=True):
                with patch("backend.db.session_v2.get_async_session", mock_get_session):
                    from sqlalchemy import select
                    with patch("sqlalchemy.select", select, create=True):
                        result = await optimizer._get_active_campaigns()
                        
                        # Since we're mocking everything, we should get the expected result
                        # The function will use the mocked session
                        assert mock_session.execute.called


class TestFetchPerformanceFullPath:
    """Test lines 499-539: Full _fetch_performance with mock data"""

    @pytest.mark.asyncio
    async def test_fetch_performance_full_conversion(self):
        """Test lines 499-539: Full path with campaign and outcomes."""
        optimizer = AutoOptimizer()
        
        # Create mock campaign
        mock_campaign = MagicMock()
        mock_campaign.city = "mumbai"
        mock_campaign.festival = "diwali"
        mock_campaign.business_type = "retail"
        mock_campaign.budget = 50000.0
        
        # Create mock outcome
        mock_outcome = MagicMock()
        mock_outcome.clicks = 100
        mock_outcome.impressions = 1000
        mock_outcome.conversions = 10
        mock_outcome.spend = 1000.0
        mock_outcome.revenue = 2000.0
        mock_outcome.engagement_score = 0.7
        mock_outcome.timestamp = datetime.now()
        
        # Mock the session
        mock_session = MagicMock()
        
        # First call for campaign lookup
        campaign_result = MagicMock()
        campaign_result.scalar_one_or_none.return_value = mock_campaign
        
        # Second call for outcomes  
        outcomes_result = MagicMock()
        outcomes_result.scalars.return_value.all.return_value = [mock_outcome]
        
        mock_session.execute = AsyncMock(side_effect=[campaign_result, outcomes_result])
        
        mock_session_manager = AsyncMock()
        mock_session_manager.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session_manager.__aexit__ = AsyncMock(return_value=None)
        
        mock_get_session = MagicMock(return_value=mock_session_manager)
        
        with patch("backend.db.session_v2.get_async_session", mock_get_session):
            result = await optimizer._fetch_performance(123)
            
            # Verify session was called
            assert mock_session.execute.called
