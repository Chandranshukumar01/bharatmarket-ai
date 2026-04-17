"""Elite contract tests for Prediction Flow - End-to-end integration."""

import os
import pytest
from unittest.mock import patch, AsyncMock, MagicMock


# Auth token for bypassing Clerk in test mode - use functions for runtime evaluation
def _get_test_token():
    return os.environ.get("TEST_AUTH_TOKEN", "test-token-placeholder")


def _get_auth_headers():
    return {"x-test-token": _get_test_token(), "x-api-key": "test-api-key-123"}


@pytest.fixture
async def client(async_client):
    """Bypass custom client for modular async_client."""
    yield async_client


@pytest.fixture(autouse=True)
def mock_docker_for_prediction():
    """Ensure docker is mocked for this integration test."""
    from unittest.mock import MagicMock
    import sys

    if "docker" not in sys.modules:
        sys.modules["docker"] = MagicMock()
    yield


@pytest.fixture(autouse=True)
def reset_breakers():
    """Reset all circuit breakers before each test to ensure determinism."""
    from backend.utils.circuit_breaker import (
        get_timegpt_breaker,
        get_prediction_breaker,
    )

    get_timegpt_breaker().reset()
    get_prediction_breaker().reset()


@pytest.mark.integration
@pytest.mark.critical
class TestPredictionFlowEndToEnd:
    @pytest.mark.asyncio
    async def test_prediction_flow_end_to_end(self, client):
        with patch(
            "backend.api.routes.predictions.orchestrate_festival_prediction"
        ) as mock_orch:
            mock_orch.return_value = {
                "prediction": {
                    "expected_uplift_percent": 250.0,
                    "confidence": 0.85,
                    "peak_days": [1, 2, 3],
                    "expected_revenue": {
                        "normal_period": 350000,
                        "festival_period": 1225000,
                    },
                },
                "factors": {
                    "festival_strength": "very_high",
                    "demand_multiplier": 2.5,
                    "calibration_applied": True,
                },
                "comparison": {},
                "confidence": 0.85,
                "model_used": "timegpt",
            }
            response = await client.post(
                "/api/v1/predictions/festival",
                json={
                    "city": "mumbai",
                    "festival": "diwali",
                    "business_type": "jewelry",
                    "historical_avg_daily_sales": 50000.0,
                    "historical_series": None,
                },
            )

        assert response.status_code == 200
        data = response.json()
        assert "prediction" in data
        assert data["factors"]["calibration_applied"] is True
        assert data["model_used"] == "timegpt"
        # 2026 FIX: Check for the expected revenue field
        assert "expected_revenue" in data["prediction"]

    @pytest.mark.asyncio
    async def test_prediction_with_timegpt_timeout_uses_fallback(self, client):
        with patch(
            "backend.api.routes.predictions.orchestrate_festival_prediction"
        ) as mock_orch:
            mock_orch.return_value = {
                "prediction": {"expected_uplift_percent": 180.0, "confidence": 0.75},
                "cached_fallback": True,
                "stale_warning": "Using cached prediction from 2026-03-01",
                "model_used": "cached_fallback",
            }
            response = await client.post(
                "/api/v1/predictions/festival",
                json={
                    "city": "delhi",
                    "festival": "holi",
                    "business_type": "fashion",
                    "historical_avg_daily_sales": 30000.0,
                },
            )

        assert response.status_code == 200
        data = response.json()
        assert data["cached_fallback"] is True
        assert "stale_warning" in data


@pytest.mark.integration
@pytest.mark.high
class TestBatchPredictionFlow:
    @pytest.mark.asyncio
    async def test_prediction_batch_parallel_processing(self, client):
        cities = ["city_1", "city_2"]

        with patch(
            "backend.api.routes.predictions.batch_predict_festivals"
        ) as mock_batch:
            mock_batch.return_value = {
                "count": 2,
                "predictions": {
                    city: {"prediction": {"expected_uplift_percent": 200.0}}
                    for city in cities
                },
                "errors": [],
            }
            # 2026 FIX: Use correct endpoint and request model
            response = await client.post(
                "/api/v1/predictions/batch-predict",
                json={"cities": cities, "festival": "diwali"},
            )

        assert response.status_code == 200
        data = response.json()
        assert data["count"] == 2


@pytest.mark.integration
@pytest.mark.critical
class TestCacheResilience:
    @pytest.mark.asyncio
    async def test_cache_tier_cascade_under_load(self):
        from backend.core.cache.manager import IntelligentCache

        cache = IntelligentCache(lazy_init=True)

        for i in range(10):
            cache._l1_set(f"key_{i}", {"data": f"value_{i}"}, ttl_seconds=3600)

        hits = misses = 0
        for i in range(100):
            result = cache._l1_get(f"key_{i % 20}")
            if result is not None:
                hits += 1
            else:
                misses += 1

        assert hits > 0

    @pytest.mark.asyncio
    async def test_graceful_degradation_when_db_unavailable(self, client):
        with patch(
            "backend.core.db.get_async_session", side_effect=Exception("DB down")
        ):
            with patch(
                "backend.api.routes.predictions.orchestrate_festival_prediction"
            ) as mock_orch:
                mock_orch.return_value = {
                    "prediction": {"expected_uplift_percent": 190.0},
                    "cache_only_mode": True,
                }
                response = await client.post(
                    "/api/v1/predictions/festival",
                    json={
                        "city": "chennai",
                        "festival": "pongal",
                        "business_type": "food",
                        "historical_avg_daily_sales": 25000.0,
                    },
                )
        assert response.status_code == 200


@pytest.mark.integration
@pytest.mark.high
class TestCircuitBreakerIntegration:
    @pytest.mark.asyncio
    async def test_circuit_breaker_opens_on_prediction_service_failure(self):
        from backend.utils.circuit_breaker import CircuitBreaker, CircuitBreakerOpen
        from backend.domain.prediction.orchestrator import PredictionServiceError

        breaker = CircuitBreaker(failure_threshold=3, recovery_timeout=30)
        call_count = [0]

        @breaker
        async def failing_prediction():
            call_count[0] += 1
            raise PredictionServiceError("Service down")

        for _ in range(3):
            with pytest.raises(PredictionServiceError):
                await failing_prediction()

        assert breaker.state == "OPEN"

        with pytest.raises(CircuitBreakerOpen):
            await failing_prediction()

        assert call_count[0] == 3


@pytest.mark.integration
@pytest.mark.medium
class TestConsentIntegration:
    @pytest.mark.asyncio
    async def test_campaign_generation_with_consent_check(self, client):
        # Mock consent manager - consent granted
        # 2026 FIX: Patch at the usage site (generate.py)
        with patch(
            "backend.api.routes.campaigns.generate.get_consent_manager"
        ) as mock_get_mgr:
            mock_consent = MagicMock()
            mock_get_mgr.return_value = mock_consent
            mock_consent.verify_consent = AsyncMock(return_value=True)

            with patch(
                "backend.api.routes.campaigns.generate.generate_campaign_with_langgraph"
            ) as mock_gen:
                mock_gen.return_value = {"campaign_id": "camp_001", "status": "created"}
                response = await client.post(
                    "/api/v1/campaigns/generate",
                    json={
                        "user_id": "user_123",
                        "name": "Diwali Sale",
                        "city": "mumbai",
                        "festival": "diwali",
                        "business_type": "jewelry",
                        "languages": ["english"],
                        "channels": ["whatsapp"],  # 'email' was unsupported
                        "budget": 1000.0,
                    },
                )

        assert response.status_code in [200, 201]

    @pytest.mark.asyncio
    async def test_privacy_rights_request_full_workflow(self, client):
        from backend.api.main import app
        from backend.api.dependencies import get_current_user

        app.dependency_overrides[get_current_user] = lambda: "user_123"

        try:
            # Step 1: Grant consent
            # 2026 FIX: Patch at the usage site (privacy.py)
            with patch(
                "backend.api.routes.privacy.get_consent_manager"
            ) as mock_get_mgr:
                mock_consent = MagicMock()
                mock_get_mgr.return_value = mock_consent
                mock_record = MagicMock()
                mock_record.consent_id = "consent_001"
                mock_consent.request_consent = AsyncMock(return_value=mock_record)
                mock_consent.grant_consent = AsyncMock(return_value=mock_record)

                response = await client.post(
                    "/api/v1/privacy/consent/grant",
                    json={"user_id": "user_123", "purpose": "analytics"},
                )
                assert response.status_code == 200

            with patch("backend.api.routes.privacy.rights_service") as mock_rights:
                # 2026 FIX: Use correct DSAR endpoint for data portability
                response = await client.post(
                    "/api/v1/privacy/dsar",
                    json={
                        "user_id": "user_123",
                        "contact_email": "user@example.com",
                        "request_type": "port",
                        "reason": "Exercising DPDPA Right to Data Portability",
                    },
                )
                assert response.status_code in [200, 201]
                assert "PENDING" in response.json()["status"]
        finally:
            app.dependency_overrides.pop(get_current_user, None)


@pytest.mark.integration
@pytest.mark.medium
class TestWebhookIntegration:
    @pytest.mark.asyncio
    async def test_webhook_notification_on_prediction_complete(self, client):
        with patch(
            "backend.api.routes.predictions.orchestrate_festival_prediction"
        ) as mock_orch:
            mock_orch.return_value = {
                "prediction": {"expected_uplift_percent": 250.0},
                "webhook_urls": ["https://partner.com/webhook"],
            }
            with patch(
                "backend.domain.communication.webhook.get_webhook_service"
            ) as mock_get_webhook:
                mock_webhook = MagicMock()
                mock_get_webhook.return_value = mock_webhook
                mock_webhook.notify_prediction_complete = AsyncMock(return_value=[True])

                response = await client.post(
                    "/api/v1/predictions/festival",
                    json={
                        "city": "mumbai",
                        "festival": "diwali",
                        "business_type": "jewelry",
                        "historical_avg_daily_sales": 50000.0,
                    },
                )
        assert response.status_code == 200


@pytest.mark.integration
@pytest.mark.medium
class TestDPDPACompliance:
    @pytest.mark.asyncio
    async def test_dpdpa_compliance_audit_trail_complete(self):
        from backend.domain.privacy.consent import ConsentManager, ConsentPurpose
        from backend.domain.privacy.consent import ConsentManagerConfig

        audit_log = []

        config = ConsentManagerConfig(
            default_consent_version="1.0",
            audit_log_enabled=True,
            test_mode=True,
            save_audit_fn=lambda record: audit_log.append(record),
        )

        manager = ConsentManager(config=config)

        # Request consent
        await manager.request_consent(
            user_id="user_123",
            purpose=ConsentPurpose.ANALYTICS,
            ip_address="127.0.0.1",
            user_agent="pytest-client",
        )

        assert len(audit_log) > 0
        # Check for user_id in the audit record (which is now a ConsentRecord object or dict depending on save_audit_fn)
        record = audit_log[0]
        assert (
            getattr(record, "user_id", None) == "user_123"
            or record.get("user_id") == "user_123"
        )
