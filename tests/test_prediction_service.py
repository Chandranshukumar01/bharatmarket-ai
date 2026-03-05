"""Unit tests for Prediction Service - Ensemble model logic."""
import pytest
from unittest.mock import patch, MagicMock


class TestPredictionService:
    """Test the prediction service ensemble logic."""

    @pytest.mark.asyncio
    async def test_predict_festival_sales_returns_valid_structure(self):
        """Should return a valid prediction structure."""
        from backend.services.prediction_service import predict_festival_sales
        
        result = await predict_festival_sales(
            city="jaipur",
            festival="diwali_2024",
            business_type="jewelry",
            historical_avg_daily_sales=50000.0,
            historical_series=None
        )
        
        assert "prediction" in result
        assert "factors" in result
        assert "comparison" in result
        assert "confidence" in result
        assert "model_used" in result

    @pytest.mark.asyncio
    async def test_prediction_confidence_in_valid_range(self):
        """Confidence should be between 0 and 1."""
        from backend.services.prediction_service import predict_festival_sales
        
        result = await predict_festival_sales(
            city="lucknow",
            festival="eid_2024",
            business_type="textiles",
            historical_avg_daily_sales=30000.0,
            historical_series=None
        )
        
        assert 0.0 <= result["confidence"] <= 1.0

    @pytest.mark.asyncio
    async def test_prediction_uses_graph_context(self):
        """Prediction should incorporate GraphRAG context."""
        from backend.services.prediction_service import predict_festival_sales
        
        # High-impact festival for jewelry in Jaipur
        result = await predict_festival_sales(
            city="jaipur",
            festival="dhanteras_2024",
            business_type="jewelry",
            historical_avg_daily_sales=100000.0,
            historical_series=None
        )
        
        # Should have positive uplift for this combination
        prediction = result.get("prediction", {})
        uplift = prediction.get("expected_uplift_percent", 0)
        assert uplift > 0, "Dhanteras should have positive uplift for jewelry"


class TestHistoricalSeriesHandling:
    """Test handling of historical time series data."""

    @pytest.mark.asyncio
    async def test_handles_empty_series(self):
        """Should work without historical series."""
        from backend.services.prediction_service import predict_festival_sales
        
        result = await predict_festival_sales(
            city="surat",
            festival="navratri_2024",
            business_type="textiles",
            historical_avg_daily_sales=40000.0,
            historical_series=None
        )
        
        assert result is not None
        assert "prediction" in result

    @pytest.mark.asyncio
    async def test_handles_valid_series(self):
        """Should process valid historical series."""
        from backend.services.prediction_service import predict_festival_sales
        
        # Sample historical data
        historical = [
            {"ds": "2024-01-01", "y": 45000},
            {"ds": "2024-01-02", "y": 48000},
            {"ds": "2024-01-03", "y": 52000},
        ]
        
        result = await predict_festival_sales(
            city="mumbai",
            festival="diwali_2024",
            business_type="electronics",
            historical_avg_daily_sales=50000.0,
            historical_series=historical
        )
        
        assert result is not None
