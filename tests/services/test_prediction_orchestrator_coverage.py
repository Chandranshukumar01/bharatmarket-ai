import pytest
from unittest.mock import MagicMock, patch, AsyncMock
from backend.services.prediction_orchestrator import (
    orchestrate_festival_prediction,
    get_upcoming_festivals_for_city,
    batch_predict_festivals,
    PredictionValidationError,
    PredictionServiceError
)

@pytest.fixture
def mock_deps():
    with patch("backend.services.prediction_orchestrator.validators") as v, \
         patch("backend.services.prediction_orchestrator.prediction_service") as ps, \
         patch("backend.services.prediction_orchestrator.analytics_store") as as_store, \
         patch("backend.services.prediction_orchestrator.persistence") as p:
        v.validate_city.return_value = "mumbai"
        v.validate_festival.return_value = "diwali"
        v.validate_business_type.return_value = "jewelry"
        p.save_prediction_run = AsyncMock()
        yield v, ps, as_store, p

@pytest.mark.asyncio
async def test_orchestrate_validation_failures(mock_deps):
    v, ps, as_store, p = mock_deps
    
    # ValueError in validation (line 100-101)
    v.validate_city.side_effect = ValueError("Invalid City")
    with pytest.raises(PredictionValidationError, match="Input validation failed"):
        await orchestrate_festival_prediction("x", "y", "z", 100)
    
    # Negative sales constraint (line 105-107)
    v.validate_city.side_effect = None
    with pytest.raises(PredictionValidationError, match="Historical average sales must be positive"):
        await orchestrate_festival_prediction("mumbai", "diwali", "jewelry", -10)

@pytest.mark.asyncio
async def test_orchestrate_prediction_success(mock_deps):
    v, ps, as_store, p = mock_deps
    
    mock_res = {
        "prediction": {"expected_uplift_percent": 25.0},
        "confidence": 0.85
    }
    ps.predict_festival_sales = AsyncMock(return_value=mock_res)
    
    res = await orchestrate_festival_prediction("mumbai", "diwali", "jewelry", 50000)
    assert res == mock_res
    as_store.record_prediction.assert_called()
    p.save_prediction_run.assert_called()

@pytest.mark.asyncio
async def test_orchestrate_cache_fallback_success(mock_deps):
    v, ps, as_store, p = mock_deps
    
    # Prediction fails (line 119)
    ps.predict_festival_sales.side_effect = Exception("Service Down")
    
    mock_cached = {"prediction": {"expected_uplift_percent": 20.0}, "confidence": 0.7}
    
    with patch("backend.services.prediction_cache.get_prediction_cache") as mock_cache_factory:
        mock_cache = mock_cache_factory.return_value
        mock_cache.get_prediction = AsyncMock(return_value=mock_cached)
        
        res = await orchestrate_festival_prediction("mumbai", "diwali", "jewelry", 50000)
        assert res["cached_fallback"] is True
        assert res["prediction"]["expected_uplift_percent"] == 20.0

@pytest.mark.asyncio
async def test_orchestrate_cache_fallback_failure(mock_deps):
    v, ps, as_store, p = mock_deps
    ps.predict_festival_sales.side_effect = Exception("Service Down")
    
    # Cache fails too (line 134-140)
    with patch("backend.services.prediction_cache.get_prediction_cache", side_effect=Exception("Cache Down")):
        with pytest.raises(PredictionServiceError, match="Prediction failed"):
            await orchestrate_festival_prediction("mumbai", "diwali", "jewelry", 50000)

@pytest.mark.asyncio
async def test_orchestrate_analytics_persistence_resilience(mock_deps):
    v, ps, as_store, p = mock_deps
    ps.predict_festival_sales = AsyncMock(return_value={"prediction": {}, "confidence": 0.5})
    
    # Errors should be caught (lines 154, 168)
    as_store.record_prediction.side_effect = Exception("Analytics Error")
    p.save_prediction_run.side_effect = Exception("Persistence Error")
    
    res = await orchestrate_festival_prediction("mumbai", "diwali", "jewelry", 50000)
    assert res is not None # Still returns result

def test_get_upcoming_festivals_coverage():
    # lines 173-206
    mock_city_config = {"mumbai": {"key_festivals": ["diwali", "holi"]}}
    mock_festivals = {
        "diwali": {"commercial_impact_score": 5, "peak_categories": ["Gold"]},
        "holi": {"commercial_impact_score": 4, "peak_categories": ["Colors"]}
    }
    
    with patch("config.settings.CITY_CONFIG", mock_city_config), \
         patch("backend.services.config_loader.load_festivals", return_value=mock_festivals):
        
        res = get_upcoming_festivals_for_city("mumbai")
        assert res["city"] == "mumbai"
        assert len(res["upcoming_festivals"]) == 2
        assert res["upcoming_festivals"][0]["name"] == "Diwali"
        assert res["upcoming_festivals"][0]["commercial_impact"] == 5

@pytest.mark.asyncio
async def test_batch_predict_festivals_coverage(mock_deps):
    # lines 214-259
    v, ps, as_store, p = mock_deps
    
    # Fix: validator should preserve city names, not always return "mumbai"
    v.validate_city.side_effect = lambda c: c.lower()
    
    async def side_effect(city, **kwargs):
        if city == "mumbai":
            return {"prediction": {"expected_uplift_percent": 10}, "confidence": 0.9}
        raise Exception(f"Failed for {city}")

    ps.predict_festival_sales.side_effect = side_effect
    
    res = await batch_predict_festivals(["mumbai", "delhi"], "diwali")
    assert "mumbai" in res["predictions"]
    assert len(res["errors"]) == 1
    assert res["errors"][0]["city"] == "delhi"
