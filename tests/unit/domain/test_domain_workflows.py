"""Elite tests for Domain Workflows - Campaign, Analytics, Prediction."""

import pytest
from unittest.mock import MagicMock, patch, AsyncMock
from datetime import datetime, timedelta


@pytest.mark.unit
class TestCampaignPerformanceAnalyzer:
    def test_analyzer_creation(self):
        from backend.domain.analytics.auto_optimizer import CampaignPerformanceAnalyzer

        analyzer = CampaignPerformanceAnalyzer(min_samples=10)
        assert analyzer is not None
        assert analyzer.min_samples == 10

    def test_calculate_trends_with_data(self):
        from backend.domain.analytics.auto_optimizer import (
            CampaignPerformanceAnalyzer,
            CampaignPerformance,
        )

        analyzer = CampaignPerformanceAnalyzer()
        performances = [
            CampaignPerformance(
                campaign_id=1,
                city="delhi",
                festival="diwali",
                business_type="retail",
                budget=5000.0,
                ctr=0.05,
                conversion_rate=0.02,
                cost_per_acquisition=50.0,
                engagement_score=0.7,
                roi=2.5,
                timestamp=datetime.utcnow() - timedelta(days=i),
            )
            for i in range(10)
        ]
        trends = analyzer.calculate_trends(performances)
        assert isinstance(trends, dict)
        assert "trend_direction" in trends
        assert "sample_count" in trends

    def test_detect_anomalies_workflow_integration(self):
        """Test anomaly detection in workflow context."""
        from backend.domain.analytics.auto_optimizer import (
            CampaignPerformanceAnalyzer,
            CampaignPerformance,
        )

        analyzer = CampaignPerformanceAnalyzer()
        performances = [
            CampaignPerformance(
                campaign_id=1,
                city="delhi",
                festival="diwali",
                business_type="retail",
                budget=5000.0,
                ctr=0.05,
                conversion_rate=0.02,
                cost_per_acquisition=50.0,
                engagement_score=0.7,
                roi=2.5 if i < 4 else 10.0,
                timestamp=datetime.utcnow() - timedelta(days=i),
            )
            for i in range(5)
        ]
        anomalies = analyzer.detect_anomalies(performances)
        assert isinstance(anomalies, list)


@pytest.mark.unit
class TestAutoOptimizer:
    def test_optimizer_creation(self):
        from backend.domain.analytics.auto_optimizer import AutoOptimizer

        optimizer = AutoOptimizer(min_samples=5, auto_optimize_threshold=0.7)
        assert optimizer.min_samples == 5
        assert optimizer.auto_optimize_threshold == 0.7

    def test_generate_recommendations_declining_ctr(self):
        from backend.domain.analytics.auto_optimizer import AutoOptimizer

        optimizer = AutoOptimizer()
        trends = {"ctr_trend": -0.20, "trend_direction": "declining"}
        latest = MagicMock(
            engagement_score=0.5, conversion_rate=0.02, cost_per_acquisition=50.0
        )
        recommendations = optimizer._generate_recommendations(1, trends, latest, [])
        assert isinstance(recommendations, list)
        assert len(recommendations) > 0
        assert any(r.type == "targeting" for r in recommendations)

    def test_generate_recommendations_high_engagement_low_conversion(self):
        from backend.domain.analytics.auto_optimizer import AutoOptimizer

        optimizer = AutoOptimizer()
        trends = {"ctr_trend": 0.0, "trend_direction": "stable"}
        latest = MagicMock(
            engagement_score=0.75, conversion_rate=0.01, cost_per_acquisition=50.0
        )
        recommendations = optimizer._generate_recommendations(1, trends, latest, [])
        assert any(r.type == "creative" for r in recommendations)

    def test_calculate_confidence(self):
        from backend.domain.analytics.auto_optimizer import (
            AutoOptimizer,
            OptimizationRecommendation,
        )

        optimizer = AutoOptimizer()
        recommendations = [
            OptimizationRecommendation(
                type="targeting",
                action="expand",
                reason="test",
                priority=5,
                expected_impact=0.15,
            )
        ]
        trends = {"trend_direction": "declining"}
        confidence = optimizer._calculate_confidence(recommendations, trends, 50)
        assert 0.0 <= confidence <= 1.0
        assert confidence > 0.5

    @pytest.mark.asyncio
    async def test_analyze_and_optimize_insufficient_data(self):
        from backend.domain.analytics.auto_optimizer import AutoOptimizer

        optimizer = AutoOptimizer(min_samples=100)
        with patch.object(optimizer, "_fetch_performance", return_value=[]):
            result = await optimizer.analyze_and_optimize(1)
            assert result.status == "insufficient_data"
            assert result.confidence == 0.0


@pytest.mark.unit
class TestTimeGPTForecast:
    def test_timegpt_service_creation(self):
        from backend.domain.prediction.timegpt import TimeGPTService

        with patch("backend.domain.prediction.timegpt.get_settings") as mock_settings:
            mock_settings.return_value = MagicMock(
                enable_timegpt=False, timegpt_api_key=None, timegpt_model="timegpt-1"
            )
            assert TimeGPTService() is not None

    @pytest.mark.asyncio
    async def test_forecast_with_fallback(self):
        from backend.domain.prediction.timegpt import TimeGPTService

        with patch("backend.domain.prediction.timegpt.get_settings") as mock_settings:
            mock_settings.return_value = MagicMock(
                enable_timegpt=False, timegpt_api_key=None, timegpt_model="timegpt-1"
            )
            service = TimeGPTService()
            result = await service.forecast(
                historical_avg_daily_sales=50000.0, horizon_days=7
            )
            assert result is not None
            assert "expected_uplift_percent" in result

    @pytest.mark.asyncio
    async def test_forecast_with_calibration(self):
        from backend.domain.prediction.timegpt import TimeGPTService

        with patch("backend.domain.prediction.timegpt.get_settings") as mock_settings:
            with patch(
                "backend.domain.prediction.timegpt.intelligent_cache"
            ) as mock_cache:
                mock_settings.return_value = MagicMock(
                    enable_timegpt=False,
                    timegpt_api_key=None,
                    timegpt_model="timegpt-1",
                )
                # FIX: intelligent_cache.get is awaited, so use AsyncMock
                mock_cache.get = AsyncMock(return_value=None)
                mock_cache.set = AsyncMock(return_value=None)

                service = TimeGPTService()
                result = await service.forecast_with_calibration(
                    city="delhi",
                    business_type="retail",
                    historical_avg_daily_sales=50000.0,
                    horizon_days=7,
                )
                if result:
                    assert "city" in result
                    assert "business_type" in result
                    assert "calibration_applied" in result


@pytest.mark.unit
class TestPredictionOrchestrator:
    @pytest.mark.asyncio
    async def test_orchestrate_festival_prediction_success(self):
        from backend.domain.prediction.orchestrator import (
            orchestrate_festival_prediction,
        )

        with patch(
            "backend.domain.prediction.orchestrator.prediction_service"
        ) as mock_service:
            with patch("backend.domain.prediction.orchestrator.persistence"):
                # FIX: prediction_service.predict_festival_sales is awaited — use AsyncMock
                mock_service.predict_festival_sales = AsyncMock(
                    return_value={
                        "prediction": {"expected_uplift_percent": 25.0},
                        "confidence": 0.85,
                    }
                )

                result = await orchestrate_festival_prediction(
                    city="delhi",
                    festival="diwali",
                    business_type="retail",
                    historical_avg_daily_sales=50000.0,
                )
                assert result is not None
                assert "prediction" in result

    @pytest.mark.asyncio
    async def test_orchestrate_validation_error(self):
        from backend.domain.prediction.orchestrator import (
            orchestrate_festival_prediction,
            PredictionValidationError,
        )

        with pytest.raises(PredictionValidationError):
            await orchestrate_festival_prediction(
                city="invalid_city",
                festival="diwali",
                business_type="retail",
                historical_avg_daily_sales=50000.0,
            )

    @pytest.mark.asyncio
    async def test_orchestrate_negative_sales_error(self):
        from backend.domain.prediction.orchestrator import (
            orchestrate_festival_prediction,
            PredictionValidationError,
        )

        with pytest.raises(PredictionValidationError):
            await orchestrate_festival_prediction(
                city="delhi",
                festival="diwali",
                business_type="retail",
                historical_avg_daily_sales=-1000.0,
            )


@pytest.mark.unit
class TestCampaignWorkflowIntegration:
    @pytest.mark.asyncio
    async def test_full_optimization_workflow(self):
        from backend.domain.analytics.auto_optimizer import (
            AutoOptimizer,
            CampaignPerformance,
        )

        optimizer = AutoOptimizer(min_samples=3)
        performances = [
            CampaignPerformance(
                campaign_id=1,
                city="delhi",
                festival="diwali",
                business_type="retail",
                budget=5000.0,
                ctr=0.05 - (i * 0.01),
                conversion_rate=0.02,
                cost_per_acquisition=50.0 + (i * 10),
                engagement_score=0.7,
                roi=2.5 - (i * 0.3),
                timestamp=datetime.utcnow() - timedelta(days=i),
            )
            for i in range(5)
        ]
        with patch.object(optimizer, "_fetch_performance", return_value=performances):
            with patch.object(
                optimizer, "_apply_optimization_change", return_value=True
            ):
                result = await optimizer.analyze_and_optimize(1)
                assert result is not None
                assert hasattr(result, "status")
                assert hasattr(result, "recommendations")
