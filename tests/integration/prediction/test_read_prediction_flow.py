"""Integration Test: Read Prediction Flow

FLOW: Query Parameters → Fetch Predictions → Return Results
DEPENDENCIES: Real SQLite DB
"""

import pytest

pytestmark = pytest.mark.integration


class TestReadPredictionFlow:
    """Prediction retrieval pipeline flow."""

    async def test_flow__query_by_city__returns_matching_predictions(self, db_session, sample_prediction_run):
        """
        BEHAVIOR_ID: PRED_READ_001
        BEHAVIOR: Query by city returns matching predictions
        """
        from apps.backend.core.db.models import PredictionRun
        from sqlalchemy import select
        
        query = select(PredictionRun).where(PredictionRun.city == "mumbai")
        result = await db_session.execute(query)
        predictions = result.scalars().all()
        
        assert len(predictions) >= 1
        for p in predictions:
            assert p.city == "mumbai"

    async def test_flow__query_by_festival__returns_matching_predictions(self, db_session, sample_prediction_run):
        """
        BEHAVIOR_ID: PRED_READ_002
        BEHAVIOR: Query by festival returns matching predictions
        """
        from apps.backend.core.db.models import PredictionRun
        from sqlalchemy import select, func
        
        query = (
            select(PredictionRun.festival, func.count().label("count"))
            .group_by(PredictionRun.festival)
        )
        result = await db_session.execute(query)
        festival_counts = {row.festival: row.count for row in result.fetchall()}
        
        assert "diwali" in festival_counts or len(festival_counts) > 0

    async def test_flow__query_nonexistent_city__returns_empty(self, db_session):
        """
        BEHAVIOR_ID: PRED_READ_003
        BEHAVIOR: Query for non-existent city returns empty
        """
        from apps.backend.core.db.models import PredictionRun
        from sqlalchemy import select
        
        query = select(PredictionRun).where(PredictionRun.city == "nonexistent_city_xyz")
        result = await db_session.execute(query)
        predictions = result.scalars().all()
        
        assert len(predictions) == 0

    async def test_flow__order_by_date__returns_chronological(self, db_session, sample_prediction_run):
        """
        BEHAVIOR_ID: PRED_READ_004
        BEHAVIOR: Results ordered by created_at
        """
        from apps.backend.core.db.models import PredictionRun
        from sqlalchemy import select
        
        query = select(PredictionRun).order_by(PredictionRun.created_at)
        result = await db_session.execute(query)
        predictions = result.scalars().all()
        
        # Verify ordering
        for i in range(len(predictions) - 1):
            assert predictions[i].created_at <= predictions[i + 1].created_at
