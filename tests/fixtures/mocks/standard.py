"""Standard Mock Fixtures - Ghost Utility Elimination

Shared mocks for common test dependencies:
- mock_db_session: Async DB session mock (replaces 8+ redundant definitions)
- mock_resend: Email service mock (replaces 3+ redundant definitions)
- mock_timegpt: TimeGPT service mock (replaces 3+ redundant definitions)

Usage:
    from tests.fixtures.mocks import mock_db_session, mock_resend

    def test_something(mock_db_session, mock_resend):
        # Use shared mocks instead of redefining
        pass

V5 Audit Fix: Eliminates Ghost Utility redundancy.
"""

import pytest
from unittest.mock import MagicMock, AsyncMock
from typing import Generator
from contextlib import asynccontextmanager


@pytest.fixture
def mock_db_session() -> MagicMock:
    """Create a properly configured mock async session.

    Replaces redundant definitions in 8+ files:
    - tests/unit/persistence/conftest.py
    - tests/unit/db/repositories/conftest.py
    - tests/unit/analytics/store/conftest.py
    - tests/unit/services/conftest.py
    - tests/unit/db/repositories/test_campaign_repository_failure_modes.py
    - tests/unit/db/repositories/test_grievance_repository_failure_modes.py
    - tests/unit/persistence/test_campaign_read.py
    - tests/unit/persistence/test_prediction_read.py
    - tests/unit/persistence/test_prediction_write.py
    - tests/unit/persistence/test_campaign_write.py
    - mutants/tests/services/test_prompt_optimizer.py
    """
    session = MagicMock()
    session.execute = AsyncMock()
    session.commit = AsyncMock()
    session.rollback = AsyncMock()
    session.refresh = AsyncMock()
    session.flush = AsyncMock()
    session.add = MagicMock()  # add() is synchronous
    session.close = AsyncMock()
    session.__aenter__ = AsyncMock(return_value=session)
    session.__aexit__ = AsyncMock(return_value=None)
    return session


@pytest.fixture
def mock_session_cm(mock_db_session: MagicMock) -> MagicMock:
    """Mock session context manager.

    Returns a context manager that yields the mock_db_session.
    """
    cm = MagicMock()
    cm.__aenter__ = AsyncMock(return_value=mock_db_session)
    cm.__aexit__ = AsyncMock(return_value=None)
    return cm


@pytest.fixture
def mock_resend() -> Generator[MagicMock, None, None]:
    """Mock Resend email service.

    Replaces redundant definitions in 7+ files:
    - tests/unit/legacy_test_email_integration.py
    - tests/unit/legacy_test_email_end_to_end.py
    - tests/unit/domain/communication/test_email.py
    - mutants/tests/test_email_service.py
    - tests/integration/email/test_campaign_send_flow.py
    - tests/integration/email/conftest.py
    - mutants/tests/unit/services/test_email_service.py
    """
    from unittest.mock import patch
    resend_mock = MagicMock()
    # resend.Emails.send is synchronous (makes HTTP request)
    resend_mock.Emails = MagicMock()
    resend_mock.Emails.send = MagicMock(return_value={"id": "mock-email-id"})
    # Patch the resend module where it's used in the email service
    with patch("apps.backend.domain.communication.email.resend", resend_mock):
        yield resend_mock


@pytest.fixture
def mock_timegpt() -> MagicMock:
    """Mock TimeGPT prediction service.

    Replaces redundant definitions in 10+ files:
    - tests/unit/interface/services/test_timegpt_service.py
    - mutants/tests/unit/system_layer/test_prediction_service.py
    - tests/unit/prediction/test_timegpt_integration.py
    - mutants/tests/integration/test_orchestrator_timegpt_cache_chain.py
    - tests/integration/prediction/test_create_prediction_flow.py
    - mutants/tests/degradation/test_graceful_degradation.py
    - mutants/tests/integration/conftest.py
    - mutants/tests/unit/domain/prediction/test_prediction_service_industrial.py
    - tests/integration/prediction/conftest.py
    - tests/unit/prediction/conftest.py
    """
    timegpt_mock = MagicMock()

    # Mock prediction response
    prediction_result = {
        "value": 150.0,
        "confidence": 0.85,
        "forecast": [150.0, 160.0, 155.0],
        "timestamp": "2026-01-01T00:00:00Z",
    }

    timegpt_mock.predict = AsyncMock(return_value=prediction_result)
    timegpt_mock.forecast = AsyncMock(return_value=prediction_result)
    timegpt_mock.get_forecast = AsyncMock(return_value=prediction_result)
    timegpt_mock.predict_batch = AsyncMock(return_value=[prediction_result])

    # Mock health check
    timegpt_mock.health_check = AsyncMock(return_value={"status": "healthy"})

    return timegpt_mock


@pytest.fixture
def mock_redis() -> MagicMock:
    """Mock Redis client.

    Provides a mock Redis client for caching and session storage tests.
    """
    redis_mock = MagicMock()
    redis_mock.get = AsyncMock(return_value=None)
    redis_mock.set = AsyncMock(return_value=True)
    redis_mock.delete = AsyncMock(return_value=True)
    redis_mock.exists = AsyncMock(return_value=0)
    redis_mock.expire = AsyncMock(return_value=True)
    redis_mock.ttl = AsyncMock(return_value=-1)
    redis_mock.pipeline = MagicMock(return_value=redis_mock)
    redis_mock.execute = AsyncMock(return_value=[])
    redis_mock.flushdb = AsyncMock(return_value=True)
    redis_mock.scan = AsyncMock(return_value=(0, []))
    return redis_mock


@pytest.fixture
def mock_execute_result() -> MagicMock:
    """Mock SQLAlchemy execute result with scalars.

    Common pattern for mocking database query results.
    """
    result = MagicMock()
    result.scalars.return_value.all.return_value = []
    result.scalars.return_value.first.return_value = None
    result.scalars.return_value.one_or_none.return_value = None
    result.fetchall.return_value = []
    result.fetchone.return_value = None
    return result


@pytest.fixture
def sample_campaign_data() -> dict:
    """Standard sample campaign data for testing.

    Replaces redundant definitions in 3+ files:
    - tests/integration/email/conftest.py
    - tests/unit/legacy_test_email_integration.py
    - tests/unit/interface/api/test_budget_routes.py
    """
    return {
        "city": "mumbai",
        "festival": "diwali",
        "business_type": "retail",
        "budget": 50000,
        "predicted_roi": 2.5,
    }


@pytest.fixture
def sample_weekly_stats() -> dict:
    """Standard sample weekly stats for report testing.

    Replaces redundant definitions in 2+ files:
    - tests/integration/email/conftest.py
    - tests/unit/legacy_test_email_integration.py
    """
    return {
        "total_campaigns": 5,
        "avg_roi": 2.3,
        "total_spend": 125000,
        "top_channel": "whatsapp",
    }


@pytest.fixture
def mock_budget_manager() -> Generator[MagicMock, None, None]:
    """Mock budget manager to bypass Redis dependency.

    Replaces redundant definitions in 2+ files:
    - tests/integration/email/conftest.py
    - tests/unit/legacy_test_email_integration.py
    """
    from unittest.mock import Mock, patch
    with patch("apps.backend.domain.communication.email.get_budget_manager") as mock_get:
        mock_manager = Mock()
        mock_manager.check_and_increment = AsyncMock(return_value=True)
        mock_get.return_value = mock_manager
        yield mock_manager
