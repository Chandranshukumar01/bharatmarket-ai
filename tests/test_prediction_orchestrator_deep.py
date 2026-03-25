"""Deep behavioral tests for Prediction Orchestrator Service.

Coverage Goal: 90%+ for prediction_orchestrator.py
"""

import pytest
from unittest.mock import patch, MagicMock, AsyncMock
from typing import Dict, Any
from fastapi import HTTPException

from backend.services.prediction_orchestrator import (
    PredictionValidationError,
    PredictionServiceError,
    orchestrate_festival_prediction,
    get_upcoming_festivals_for_city,
    batch_predict_festivals,
)


# =============================================================================
# Test Custom Exceptions
# =============================================================================

def test_prediction_validation_error():
    """Test PredictionValidationError exception (Lines 17-19)."""
    error = PredictionValidationError("Validation failed")
    assert str(error) == "Validation failed"
    assert isinstance(error, Exception)


def test_prediction_service_error():
    """Test PredictionServiceError exception (Lines 22-24)."""
    error = PredictionServiceError("Service failed")
    assert str(error) == "Service failed"
    assert isinstance(error, Exception)


# =============================================================================
# Test orchestrate_festival_prediction - Validation
# =============================================================================

@pytest.mark.asyncio
async def test_orchestrate_validation_city_fails():
    """Test orchestrate_festival_prediction with invalid city (Lines 62-67)."""
    with patch("backend.services.prediction_orchestrator.validators.validate_city", side_effect=ValueError("Invalid city")):
        with pytest.raises((PredictionValidationError, ValueError)) as exc_info:
            await orchestrate_festival_prediction(
                city="Invalid",
                festival="Diwali",
                business_type="Retail",
                historical_avg_daily_sales=1000.0
            )

        assert "Invalid city" in str(exc_info.value)


@pytest.mark.asyncio
async def test_orchestrate_validation_festival_fails():
    """Test orchestrate_festival_prediction with invalid festival (Lines 64-67)."""
    with patch("backend.services.prediction_orchestrator.validators.validate_city", return_value="jaipur"):
        with patch("backend.services.prediction_orchestrator.validators.validate_festival", side_effect=ValueError("Invalid festival")):
            with pytest.raises((PredictionValidationError, ValueError)) as exc_info:
                await orchestrate_festival_prediction(
                    city="Jaipur",
                    festival="Invalid",
                    business_type="Retail",
                    historical_avg_daily_sales=1000.0
                )

            assert "Invalid festival" in str(exc_info.value)


@pytest.mark.asyncio
async def test_orchestrate_validation_business_type_fails():
    """Test orchestrate_festival_prediction with invalid business type (Lines 65-67)."""
    with patch("backend.services.prediction_orchestrator.validators.validate_city", return_value="jaipur"):
        with patch("backend.services.prediction_orchestrator.validators.validate_festival"):
            with patch("backend.services.prediction_orchestrator.validators.validate_business_type", side_effect=ValueError("Invalid type")):
                with pytest.raises((PredictionValidationError, ValueError)) as exc_info:
                    await orchestrate_festival_prediction(
                        city="Jaipur",
                        festival="Diwali",
                        business_type="Invalid",
                        historical_avg_daily_sales=1000.0
                    )

                assert "Invalid type" in str(exc_info.value)


@pytest.mark.asyncio
async def test_orchestrate_validation_negative_sales():
    """Test orchestrate_festival_prediction with negative sales (Lines 70-73)."""
    with patch("backend.services.prediction_orchestrator.validators.validate_city", return_value="jaipur"):
        with patch("backend.services.prediction_orchestrator.validators.validate_festival"):
            with patch("backend.services.prediction_orchestrator.validators.validate_business_type", return_value="retail"):
                with pytest.raises(PredictionValidationError) as exc_info:
                    await orchestrate_festival_prediction(
                        city="Jaipur",
                        festival="Diwali",
                        business_type="Retail",
                        historical_avg_daily_sales=-100.0
                    )

                assert "Historical average sales must be positive" in str(exc_info.value)


@pytest.mark.asyncio
async def test_orchestrate_validation_zero_sales():
    """Test orchestrate_festival_prediction with zero sales (Lines 70-73)."""
    with patch("backend.services.prediction_orchestrator.validators.validate_city", return_value="jaipur"):
        with patch("backend.services.prediction_orchestrator.validators.validate_festival"):
            with patch("backend.services.prediction_orchestrator.validators.validate_business_type", return_value="retail"):
                with pytest.raises(PredictionValidationError) as exc_info:
                    await orchestrate_festival_prediction(
                        city="Jaipur",
                        festival="Diwali",
                        business_type="Retail",
                        historical_avg_daily_sales=0.0
                    )

                assert "Historical average sales must be positive" in str(exc_info.value)


# =============================================================================
# Test orchestrate_festival_prediction - Prediction Execution
# =============================================================================

@pytest.mark.asyncio
async def test_orchestrate_prediction_success():
    """Test orchestrate_festival_prediction success (Lines 76-87)."""
    with patch("backend.services.prediction_orchestrator.validators.validate_city", return_value="jaipur"):
        with patch("backend.services.prediction_orchestrator.validators.validate_festival"):
            with patch("backend.services.prediction_orchestrator.validators.validate_business_type", return_value="retail"):
                with patch("backend.services.prediction_orchestrator.prediction_service.predict_festival_sales", new_callable=AsyncMock) as mock_predict:
                    mock_predict.return_value = {
                        "prediction": {"expected_uplift_percent": 25.0},
                        "confidence": 0.85
                    }

                    with patch("backend.services.prediction_orchestrator.analytics_store.record_prediction"):
                        with patch("backend.services.prediction_orchestrator.persistence.save_prediction_run", new_callable=AsyncMock):
                            result = await orchestrate_festival_prediction(
                                city="Jaipur",
                                festival="Diwali",
                                business_type="Retail",
                                historical_avg_daily_sales=1000.0
                            )

                            assert result is not None
                            mock_predict.assert_awaited_once()


@pytest.mark.asyncio
async def test_orchestrate_prediction_fails():
    """Test orchestrate_festival_prediction when prediction fails (Lines 84-86)."""
    with patch("backend.services.prediction_orchestrator.validators.validate_city", return_value="jaipur"):
        with patch("backend.services.prediction_orchestrator.validators.validate_festival"):
            with patch("backend.services.prediction_orchestrator.validators.validate_business_type", return_value="retail"):
                with patch("backend.services.prediction_orchestrator.prediction_service.predict_festival_sales", new_callable=AsyncMock) as mock_predict:
                    mock_predict.side_effect = Exception("Prediction service down")

                    with pytest.raises(PredictionServiceError) as exc_info:
                        await orchestrate_festival_prediction(
                            city="Jaipur",
                            festival="Diwali",
                            business_type="Retail",
                            historical_avg_daily_sales=1000.0
                        )
                    assert "Prediction service down" in str(exc_info.value)


# =============================================================================
# Test orchestrate_festival_prediction - Analytics Recording
# =============================================================================

@pytest.mark.asyncio
async def test_orchestrate_record_analytics_success():
    """Test orchestrate_festival_prediction records analytics (Lines 89-101)."""
    with patch("backend.services.prediction_orchestrator.validators.validate_city", return_value="jaipur"):
        with patch("backend.services.prediction_orchestrator.validators.validate_festival"):
            with patch("backend.services.prediction_orchestrator.validators.validate_business_type", return_value="retail"):
                with patch("backend.services.prediction_orchestrator.prediction_service.predict_festival_sales", new_callable=AsyncMock) as mock_predict:
                    mock_predict.return_value = {
                        "prediction": {"expected_uplift_percent": 25.0},
                        "confidence": 0.85
                    }

                    with patch("backend.services.prediction_orchestrator.analytics_store.record_prediction") as mock_record:
                        with patch("backend.services.prediction_orchestrator.persistence.save_prediction_run", new_callable=AsyncMock):
                            await orchestrate_festival_prediction(
                                city="Jaipur",
                                festival="Diwali",
                                business_type="Retail",
                                historical_avg_daily_sales=1000.0
                            )

                            mock_record.assert_called_once()


@pytest.mark.asyncio
async def test_orchestrate_record_analytics_fails():
    """Test orchestrate_festival_prediction handles analytics failure gracefully (Lines 100-101)."""
    with patch("backend.services.prediction_orchestrator.validators.validate_city", return_value="jaipur"):
        with patch("backend.services.prediction_orchestrator.validators.validate_festival"):
            with patch("backend.api.routes.validators.validate_business_type", return_value="retail"):
                with patch("backend.services.prediction_service.predict_festival_sales", new_callable=AsyncMock) as mock_predict:
                    mock_predict.return_value = {
                        "prediction": {"expected_uplift_percent": 25.0},
                        "confidence": 0.85
                    }
                    
                    with patch("backend.services.analytics_store.record_prediction", side_effect=Exception("Analytics error")):
                        with patch("backend.services.prediction_orchestrator.logger"):
                            with patch("backend.services.persistence.save_prediction_run", new_callable=AsyncMock):
                                # Should not raise, just log error
                                result = await orchestrate_festival_prediction(
                                    city="Jaipur",
                                    festival="Diwali",
                                    business_type="Retail",
                                    historical_avg_daily_sales=1000.0
                                )
                                
                                assert result is not None


@pytest.mark.asyncio
async def test_orchestrate_record_analytics_no_prediction():
    """Test orchestrate_festival_prediction with no prediction data (Lines 89)."""
    with patch("backend.services.prediction_orchestrator.validators.validate_city", return_value="jaipur"):
        with patch("backend.services.prediction_orchestrator.validators.validate_festival"):
            with patch("backend.api.routes.validators.validate_business_type", return_value="retail"):
                with patch("backend.services.prediction_service.predict_festival_sales", new_callable=AsyncMock) as mock_predict:
                    mock_predict.return_value = None  # No prediction data
                    
                    with patch("backend.services.persistence.save_prediction_run", new_callable=AsyncMock):
                        # Should handle None result gracefully
                        result = await orchestrate_festival_prediction(
                            city="Jaipur",
                            festival="Diwali",
                            business_type="Retail",
                            historical_avg_daily_sales=1000.0
                        )
                        
                        assert result is None


# =============================================================================
# Test orchestrate_festival_prediction - Persistence
# =============================================================================

@pytest.mark.asyncio
async def test_orchestrate_persistence_success():
    """Test orchestrate_festival_prediction persists result (Lines 104-115)."""
    with patch("backend.services.prediction_orchestrator.validators.validate_city", return_value="jaipur"):
        with patch("backend.services.prediction_orchestrator.validators.validate_festival"):
            with patch("backend.api.routes.validators.validate_business_type", return_value="retail"):
                with patch("backend.services.prediction_service.predict_festival_sales", new_callable=AsyncMock) as mock_predict:
                    mock_predict.return_value = {
                        "prediction": {"expected_uplift_percent": 25.0},
                        "confidence": 0.85
                    }
                    
                    with patch("backend.services.analytics_store.record_prediction"):
                        with patch("backend.services.persistence.save_prediction_run", new_callable=AsyncMock) as mock_save:
                            await orchestrate_festival_prediction(
                                city="Jaipur",
                                festival="Diwali",
                                business_type="Retail",
                                historical_avg_daily_sales=1000.0
                            )
                            
                            mock_save.assert_called_once()


@pytest.mark.asyncio
async def test_orchestrate_persistence_fails():
    """Test orchestrate_festival_prediction handles persistence failure gracefully (Lines 114-115)."""
    with patch("backend.services.prediction_orchestrator.validators.validate_city", return_value="jaipur"):
        with patch("backend.services.prediction_orchestrator.validators.validate_festival"):
            with patch("backend.api.routes.validators.validate_business_type", return_value="retail"):
                with patch("backend.services.prediction_service.predict_festival_sales", new_callable=AsyncMock) as mock_predict:
                    mock_predict.return_value = {
                        "prediction": {"expected_uplift_percent": 25.0},
                        "confidence": 0.85
                    }
                    
                    with patch("backend.services.analytics_store.record_prediction"):
                        with patch("backend.services.persistence.save_prediction_run", new_callable=AsyncMock) as mock_save:
                            mock_save.side_effect = Exception("DB error")
                            
                            with patch("backend.services.prediction_orchestrator.logger"):
                                # Should not raise, just log error
                                result = await orchestrate_festival_prediction(
                                    city="Jaipur",
                                    festival="Diwali",
                                    business_type="Retail",
                                    historical_avg_daily_sales=1000.0
                                )
                                
                                assert result is not None


# =============================================================================
# Test get_upcoming_festivals_for_city
# =============================================================================

def test_get_upcoming_festivals_success():
    """Test get_upcoming_festivals_for_city success (Lines 120-158)."""
    with patch("backend.services.config_loader.load_festivals") as mock_load:
        mock_load.return_value = {
            "diwali": {"commercial_impact_score": 5, "peak_categories": ["electronics", "clothing"]},
            "holi": {"commercial_impact_score": 4, "peak_categories": ["colors", "sweets"]}
        }
        
        with patch("config.settings.CITY_CONFIG", {
            "jaipur": {"key_festivals": ["diwali", "holi"]}
        }):
            result = get_upcoming_festivals_for_city("Jaipur", limit=5)
            
            assert result["city"] == "jaipur"
            assert len(result["upcoming_festivals"]) == 2
            assert result["total"] == 2


def test_get_upcoming_festivals_empty():
    """Test get_upcoming_festivals_for_city with no festivals (Lines 136-157)."""
    with patch("backend.services.config_loader.load_festivals") as mock_load:
        mock_load.return_value = {}
        
        with patch("config.settings.CITY_CONFIG", {
            "unknown": {"key_festivals": []}
        }):
            result = get_upcoming_festivals_for_city("Unknown", limit=5)
            
            assert result["city"] == "unknown"
            assert len(result["upcoming_festivals"]) == 0
            assert result["total"] == 0


def test_get_upcoming_festivals_limit():
    """Test get_upcoming_festivals_for_city respects limit (Lines 143)."""
    with patch("backend.services.config_loader.load_festivals") as mock_load:
        mock_load.return_value = {
            "diwali": {"commercial_impact_score": 5, "peak_categories": []},
            "holi": {"commercial_impact_score": 4, "peak_categories": []},
            "eid": {"commercial_impact_score": 3, "peak_categories": []}
        }
        
        with patch("config.settings.CITY_CONFIG", {
            "jaipur": {"key_festivals": ["diwali", "holi", "eid"]}
        }):
            result = get_upcoming_festivals_for_city("Jaipur", limit=2)
            
            assert len(result["upcoming_festivals"]) == 2
            assert result["total"] == 2


def test_get_upcoming_festivals_unknown_city():
    """Test get_upcoming_festivals_for_city with unknown city (Lines 136)."""
    with patch("backend.services.config_loader.load_festivals") as mock_load:
        mock_load.return_value = {}
        
        with patch("config.settings.CITY_CONFIG", {}):
            result = get_upcoming_festivals_for_city("UnknownCity", limit=5)
            
            assert result["city"] == "unknowncity"
            assert len(result["upcoming_festivals"]) == 0


# =============================================================================
# Test batch_predict_festivals
# =============================================================================

@pytest.mark.asyncio
async def test_batch_predict_success():
    """Test batch_predict_festivals success (Lines 161-207)."""
    with patch("backend.services.prediction_orchestrator.validators.validate_city", return_value="jaipur"):
        with patch("backend.services.prediction_service.predict_festival_sales", new_callable=AsyncMock) as mock_predict:
            mock_predict.return_value = {
                "prediction": {"expected_uplift_percent": 25.0},
                "confidence": 0.85
            }
            
            result = await batch_predict_festivals(
                cities=["Jaipur"],
                festival="Diwali",
                default_business_type="retail",
                default_baseline_sales=50000.0
            )
            
            assert result["festival"] == "Diwali"
            assert "jaipur" in result["predictions"]
            assert result["errors"] == []


@pytest.mark.asyncio
async def test_batch_predict_multiple_cities():
    """Test batch_predict_festivals with multiple cities (Lines 184-201)."""
    with patch("backend.services.prediction_orchestrator.validators.validate_city") as mock_validate:
        mock_validate.side_effect = ["jaipur", "delhi"]
        
        with patch("backend.services.prediction_service.predict_festival_sales", new_callable=AsyncMock) as mock_predict:
            mock_predict.return_value = {
                "prediction": {"expected_uplift_percent": 25.0},
                "confidence": 0.85
            }
            
            result = await batch_predict_festivals(
                cities=["Jaipur", "Delhi"],
                festival="Diwali"
            )
            
            assert len(result["predictions"]) == 2
            assert "jaipur" in result["predictions"]
            assert "delhi" in result["predictions"]


@pytest.mark.asyncio
async def test_batch_predict_with_errors():
    """Test batch_predict_festivals with some failures (Lines 199-201)."""
    with patch("backend.services.prediction_orchestrator.validators.validate_city") as mock_validate:
        mock_validate.side_effect = ["jaipur", Exception("Invalid city")]
        
        with patch("backend.services.prediction_service.predict_festival_sales", new_callable=AsyncMock) as mock_predict:
            mock_predict.return_value = {
                "prediction": {"expected_uplift_percent": 25.0},
                "confidence": 0.85
            }
            
            with patch("backend.services.prediction_orchestrator.logger"):
                result = await batch_predict_festivals(
                    cities=["Jaipur", "InvalidCity"],
                    festival="Diwali"
                )
                
                assert result is not None
                assert len(result["predictions"]) >= 1
                assert len(result["errors"]) >= 1
                assert any(e["city"] == "InvalidCity" for e in result["errors"])


@pytest.mark.asyncio
async def test_batch_predict_all_fail():
    """Test batch_predict_festivals when all cities fail."""
    with patch("backend.services.prediction_orchestrator.validators.validate_city", side_effect=Exception("Error")):
        with patch("backend.services.prediction_orchestrator.logger"):
            result = await batch_predict_festivals(
                cities=["City1", "City2"],
                festival="Diwali"
            )
            
            assert result is not None
            assert len(result["errors"]) >= 2
