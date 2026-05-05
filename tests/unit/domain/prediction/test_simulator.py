import pytest

from apps.backend.domain.prediction.audit import PredictionAuditLog
from apps.backend.domain.prediction.simulator import PredictionSimulator

pytestmark = pytest.mark.unit


class TestPredictionSimulator:
    """
    Validates the Prediction Replay & Debug Simulator (Phase 7).
    Fully state-based, mock-free tests ensuring reproducibility truth.
    """

    def setup_method(self):
        self.audit_log = PredictionAuditLog()
        self.simulator = PredictionSimulator()

    @pytest.mark.asyncio
    async def test_replay_identical_logic_zero_drift(self):
        """
        BEHAVIOR_ID: SIM_001
        BEHAVIOR: Replaying a prediction with identical logic results in zero drift (Deterministic Stability).
        """
        inputs = {
            "city": "mumbai",
            "festival": "diwali",
            "business_type": "retail",
            "historical_avg_daily_sales": 1000.0,
        }

        from apps.backend.domain.prediction.audit import get_audit_store

        store = get_audit_store()
        store.clear()

        # Scenario: Orchestrator returns 1500.0
        async def fake_orch(*args, **kwargs):
            return {"prediction": {"predicted_sales": 1500.0}, "confidence": 0.9}

        store.record_prediction(
            inputs, {"prediction": {"predicted_sales": 1500.0}, "confidence": 0.9}, {}
        )

        # Action: Replay with our fake orchestrator that matches history
        report = await self.simulator.replay_prediction(0, orchestration_fn=fake_orch)

        # State Assertions
        assert report["drift"]["detected"] is False
        assert report["drift"]["status"] == "DETERMINISTIC_STABLE"

    @pytest.mark.asyncio
    async def test_invalid_index_raises_error(self):
        """
        BEHAVIOR_ID: SIM_002
        BEHAVIOR: Replaying an invalid log index raises ValueError.
        """
        with pytest.raises(ValueError, match="Invalid audit log index"):
            await self.simulator.replay_prediction(999)

    @pytest.mark.asyncio
    async def test_drift_detection_logic(self):
        """
        BEHAVIOR_ID: SIM_003
        BEHAVIOR: Simulator correctly identifies drift when results differ.
        """
        # NO MOCKS: Using a simple function to simulate behavior change
        inputs = {
            "city": "mumbai",
            "festival": "diwali",
            "business_type": "retail",
            "historical_avg_daily_sales": 1000.0,
        }
        historical_val = 1500.0
        current_val = 2000.0  # Forced drift

        from apps.backend.domain.prediction.audit import get_audit_store

        store = get_audit_store()
        store.clear()
        store.record_prediction(inputs, {"prediction": {"predicted_sales": historical_val}}, {})

        async def drifting_orch(*args, **kwargs):
            return {"prediction": {"predicted_sales": current_val}}

        report = await self.simulator.replay_prediction(0, orchestration_fn=drifting_orch)

        assert report["drift"]["detected"] is True
        assert report["drift"]["magnitude"] == 500.0
        assert report["drift"]["status"] == "BEHAVIOR_DRIFTED"
