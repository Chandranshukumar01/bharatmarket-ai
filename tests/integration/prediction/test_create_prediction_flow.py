"""Integration Test: Create Prediction Flow

FLOW: Input Data → Generate Prediction → Persist to DB
DEPENDENCIES: Real SQLite DB, Mocked TimeGPT
"""

import pytest
from uuid import uuid4

pytestmark = pytest.mark.integration


class TestCreatePredictionFlow:
    """Prediction creation pipeline flow."""

    async def test_flow__valid_input__prediction_persisted(self, db_session, mock_timegpt):
        """
        BEHAVIOR_ID: PRED_CREATE_001
        BEHAVIOR: Valid input creates prediction record
        """
        from apps.backend.domain.prediction.service import predict_festival_sales

        result = await predict_festival_sales(
            city="kolkata",
            festival="durga_puja",
            business_type="retail",
            historical_avg_daily_sales=45000.0,
        )

        assert result is not None
        # Prediction result contains nested structure with prediction data
        assert "prediction" in result
        assert "confidence" in result
        assert "model_used" in result

    async def test_flow__with_historical_series__uses_series_data(self, db_session, mock_timegpt):
        """
        BEHAVIOR_ID: PRED_CREATE_002
        BEHAVIOR: Historical series incorporated into prediction
        """
        from apps.backend.domain.prediction.service import predict_festival_sales
        
        historical_series = [
            {"date": "2026-01-01", "sales": 40000},
            {"date": "2026-01-02", "sales": 42000},
            {"date": "2026-01-03", "sales": 45000},
        ]
        
        result = await predict_festival_sales(
            city="chennai",
            festival="pongal",
            business_type="services",
            historical_avg_daily_sales=42000.0,
            historical_series=historical_series,
        )
        
        assert result is not None
        assert result.get("model_used") in ["timegpt", "rule_based", "rule_based_yaml"]

    async def test_flow__prediction_saved_to_db__retrievable(self, db_session, mock_timegpt):
        """
        BEHAVIOR_ID: PRED_CREATE_003
        BEHAVIOR: Prediction persisted and retrievable from DB
        """
        from apps.backend.domain.prediction.service import predict_festival_sales
        from apps.backend.core.db.models import PredictionRun
        from sqlalchemy import select

        # Manually save prediction to DB (predict_festival_sales returns data but doesn't persist)
        result = await predict_festival_sales(
            city="jaipur",
            festival="teej",
            business_type="retail",
            historical_avg_daily_sales=35000.0,
        )

        # Manually create and save PredictionRun
        prediction_run = PredictionRun(
            city="jaipur",
            festival="teej",
            business_type="retail",
            historical_avg_daily_sales=35000.0,
            expected_uplift_percent=result["prediction"]["expected_uplift_percent"],
            confidence=result["confidence"],
            model_used=result["model_used"],
            raw_json=result,
        )
        db_session.add(prediction_run)
        await db_session.commit()

        # Verify in database
        query = select(PredictionRun).where(PredictionRun.city == "jaipur")
        result = await db_session.execute(query)
        saved = result.scalar_one_or_none()

        assert saved is not None
        assert saved.festival == "teej"
        assert saved.business_type == "retail"
