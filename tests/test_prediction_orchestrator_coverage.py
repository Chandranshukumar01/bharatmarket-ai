"""Targeted coverage for prediction_orchestrator.py."""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from backend.services import prediction_orchestrator


class TestPredictionOrchestratorCoverage:

    @pytest.mark.asyncio
    async def test_orchestrate_festival_prediction_success(self):
        # We patch at the module level where they are imported (top of file)
        with patch("backend.services.prediction_orchestrator.validators") as mock_v, \
             patch("backend.services.prediction_orchestrator.prediction_service") as mock_ps, \
             patch("backend.services.prediction_orchestrator.analytics_store") as mock_as, \
             patch("backend.services.prediction_orchestrator.persistence") as mock_p:
            
            mock_v.validate_city.return_value = "jaipur"
            mock_v.validate_festival.return_value = "diwali"
            mock_v.validate_business_type.return_value = "retail"
            
            mock_ps.predict_festival_sales = AsyncMock(return_value={
                "prediction": {"expected_uplift_percent": 25.0},
                "confidence": 0.85
            })
            mock_p.save_prediction_run = AsyncMock()
            
            result = await prediction_orchestrator.orchestrate_festival_prediction(
                city="Jaipur",
                festival="Diwali",
                business_type="Retail",
                historical_avg_daily_sales=50000.0
            )
            
            assert result["prediction"]["expected_uplift_percent"] == 25.0
            assert mock_as.record_prediction.called
            assert mock_p.save_prediction_run.called

    @pytest.mark.asyncio
    async def test_orchestrate_festival_prediction_validation_error(self):
        with patch("backend.services.prediction_orchestrator.validators") as mock_v:
            mock_v.validate_city.side_effect = ValueError("Invalid city")
            
            with pytest.raises(prediction_orchestrator.PredictionValidationError):
                await prediction_orchestrator.orchestrate_festival_prediction(
                    city="Invalid",
                    festival="Diwali",
                    business_type="Retail",
                    historical_avg_daily_sales=50000.0
                )

    @pytest.mark.asyncio
    async def test_orchestrate_cache_fallback_on_service_failure(self):
        # get_prediction_cache is imported INSIDE the function, 
        # so we patch the SOURCE module.
        with patch("backend.services.prediction_orchestrator.validators") as mock_v, \
             patch("backend.services.prediction_orchestrator.prediction_service") as mock_ps, \
             patch("backend.services.prediction_cache.get_prediction_cache") as mock_gpc:
            
            mock_v.validate_city.return_value = "mumbai"
            mock_ps.predict_festival_sales = AsyncMock(side_effect=Exception("Service timeout"))
            
            mock_cache = AsyncMock()
            mock_cache.get_prediction.return_value = {
                "prediction": {"expected_uplift_percent": 15.0},
                "confidence": 0.70
            }
            mock_gpc.return_value = mock_cache
            
            result = await prediction_orchestrator.orchestrate_festival_prediction(
                city="Mumbai",
                festival="Holi",
                business_type="Retail",
                historical_avg_daily_sales=40000.0
            )
            
            assert result["cached_fallback"] is True
            assert result["prediction"]["expected_uplift_percent"] == 15.0

    def test_get_upcoming_festivals_for_city(self):
        # CITY_CONFIG and load_festivals are imported INSIDE the function,
        # so we patch their SOURCE modules.
        with patch("config.settings.CITY_CONFIG", {"jaipur": {"key_festivals": ["diwali"]}}), \
             patch("backend.services.config_loader.load_festivals") as mock_load:
            
            mock_load.return_value = {
                "diwali": {"commercial_impact_score": 5, "peak_categories": ["electronics"]}
            }
            
            result = prediction_orchestrator.get_upcoming_festivals_for_city("Jaipur")
            assert result["city"] == "jaipur"
            assert len(result["upcoming_festivals"]) == 1
            assert result["upcoming_festivals"][0]["id"] == "diwali"

    @pytest.mark.asyncio
    async def test_batch_predict_festivals(self):
        # This function imports prediction_service as batch_prediction_service 
        # AT LOCAL SCOPE inside the function.
        # But wait! It uses `import backend.services.prediction_service as batch_prediction_service`.
        # To patch this, we should patch the module path.
        with patch("backend.services.prediction_service.predict_festival_sales", new_callable=AsyncMock) as mock_predict, \
             patch("backend.services.prediction_orchestrator.validators") as mock_v:
            
            mock_v.validate_city.return_value = "jaipur"
            mock_predict.return_value = {
                "prediction": {"expected_uplift_percent": 20},
                "confidence": 0.9
            }
            
            result = await prediction_orchestrator.batch_predict_festivals(
                cities=["Jaipur"],
                festival="Diwali"
            )
            
            assert "jaipur" in result["predictions"]
            assert result["predictions"]["jaipur"]["confidence"] == 0.9
