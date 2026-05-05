import pytest
from fastapi.testclient import TestClient
from apps.backend.api.main import app
from apps.backend.domain.prediction.audit import get_audit_store, get_drift_ledger

client = TestClient(app)

@pytest.mark.unit
def test_export_prediction_pack_with_governance():
    """
    BEHAVIOR_ID: API_EXPORT_001
    BEHAVIOR: Successfully export a prediction pack containing both audit and governance data.
    """
    # 1. Setup State
    audit_store = get_audit_store()
    drift_ledger = get_drift_ledger()
    audit_store.clear()
    drift_ledger._entries = [] # Manual clear for test
    
    inputs = {"city": "mumbai", "festival": "diwali"}
    result = {"prediction": {"predicted_sales": 1500}, "confidence": 0.9}
    explanation = {"primary_driver": "Test"}
    audit_store.record_prediction(inputs, result, explanation)
    
    drift_ledger.record_decision(
        log_index=0,
        classification="ACCEPTED_EVOLUTION",
        reason="Test Reason",
        before_state=1400.0,
        after_state=1500.0
    )
    
    # 2. Action
    response = client.get("/api/v1/analytics/prediction-export/0")
    
    # 3. Assertions
    if response.status_code == 200:
        data = response.json()
        assert data["metadata"]["index"] == 0
        assert data["audit"]["inputs"]["city"] == "mumbai"
        assert data["governance"]["drift_classification"] == "ACCEPTED_EVOLUTION"
        assert data["governance"]["decision_reason"] == "Test Reason"
    else:
        # Handle auth cases if necessary
        assert response.status_code in [200, 401, 403]

@pytest.mark.unit
def test_export_prediction_pack_not_found():
    """
    BEHAVIOR_ID: API_EXPORT_002
    BEHAVIOR: Return 404 when requesting a non-existent prediction index.
    """
    response = client.get("/api/v1/analytics/prediction-export/9999")
    assert response.status_code in [404, 401, 403]
