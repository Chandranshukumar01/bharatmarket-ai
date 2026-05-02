"""Golden paths conftest - imports infrastructure fixtures.

This conftest uses session-level mocking to prevent real API calls
during golden path tests.
"""

import os
import sys
from unittest.mock import AsyncMock, MagicMock, patch

# WINDOWS FIX: Force ProactorEventLoop before any asyncio operations
if sys.platform == "win32":
    import asyncio

    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

# CRITICAL: Set TEST_MODE before any backend imports to prevent import-time blocking
os.environ["TEST_MODE"] = "true"
os.environ["OTEL_SDK_DISABLED"] = "true"

# Apply mocks BEFORE any app imports
# =====================================

# Import path compatibility - handle both old and new structures
try:
    from apps.backend.models.langgraph_workflow import generate_campaign_with_langgraph

    BACKEND_PREFIX = "apps.backend"
except ImportError:
    BACKEND_PREFIX = "backend"

# Mock the langgraph workflow to prevent real LLM calls
_mock_result = {
    "content": "Test campaign content",
    "message": "🎉 Diwali Special Jewelry Sale!",
    "cultural_score": 0.85,
    "expected_roi": 2.5,
    "timeline": {
        "phases": [
            {"name": "Pre-launch", "duration_days": 7},
            {"name": "Active", "duration_days": 14},
        ]
    },
    "budget_allocation": {
        "whatsapp": 0.6,
        "sms": 0.4,
    },
    "draft": {
        "whatsapp_text": "🎉 Diwali Special! Get 20% off on all jewelry. Limited time offer!",
        "sms_text": "Diwali Sale! 20% off jewelry. Shop now!",
    },
    "validation": {
        "checks": {
            "language_match": True,
            "festival_relevance": True,
            "cultural_appropriateness": True,
        },
        "warnings": [],
    },
    "target_audience": "Local jewelry buyers in Jaipur",
    "key_messaging": "Traditional Diwali savings on premium jewelry",
}

# Create mock module for langgraph_workflow
_mock_langgraph_module = MagicMock()
_mock_langgraph_module.generate_campaign_with_langgraph = AsyncMock(
    return_value=_mock_result
)
_mock_langgraph_module.setup_checkpointer = AsyncMock()
_mock_langgraph_module.close_checkpointer = AsyncMock()
sys.modules[f"{BACKEND_PREFIX}.models.langgraph_workflow"] = _mock_langgraph_module
# Also mock old path for compatibility
sys.modules["backend.models.langgraph_workflow"] = _mock_langgraph_module

# Mock Neo4j to prevent connection attempts
_mock_neo4j_module = MagicMock()
_mock_neo4j_module.get_neo4j_driver = MagicMock(return_value=MagicMock())
_mock_neo4j_module.init_attribution_schema = AsyncMock()
sys.modules[f"{BACKEND_PREFIX}.services.graph_attribution"] = _mock_neo4j_module
sys.modules["backend.services.graph_attribution"] = _mock_neo4j_module

# Mock external service getters
_email_mock = AsyncMock()
_whatsapp_mock = AsyncMock()
_webhook_mock = AsyncMock()
_search_mock = AsyncMock()


def _get_email_service():
    return _email_mock


def _get_whatsapp_service():
    return _whatsapp_mock


def _get_webhook_service():
    return _webhook_mock


def _get_search_service():
    return _search_mock


# Apply patches to the generate module before import
def _get_patch_target(base_path, name):
    return f"{base_path}.api.routes.campaigns.generate.{name}"


_patches = []
for prefix in [BACKEND_PREFIX, "backend"]:
    _patches.extend(
        [
            patch(
                _get_patch_target(prefix, "generate_campaign_with_langgraph"),
                _mock_langgraph_module.generate_campaign_with_langgraph,
            ),
            patch(_get_patch_target(prefix, "get_email_service"), _get_email_service),
            patch(
                _get_patch_target(prefix, "get_whatsapp_service"), _get_whatsapp_service
            ),
            patch(
                _get_patch_target(prefix, "get_webhook_service"), _get_webhook_service
            ),
            patch(_get_patch_target(prefix, "get_search_service"), _get_search_service),
            patch(
                _get_patch_target(prefix, "record_campaign"),
                AsyncMock(return_value=None),
            ),
            patch(
                _get_patch_target(prefix, "record_campaign_node"),
                AsyncMock(return_value=None),
            ),
        ]
    )

# Start all patches (save_campaign_run will be patched per-test via fixture)
for p in _patches:
    p.start()

# Now import fixtures (after mocks are set up)
import pytest
import pytest_asyncio

# Handle fixture imports with compatibility
try:
    from tests.unit.infrastructure.db_isolation import (
        db_session,
        isolated_db_engine,
    )
except ImportError:
    # Fallback: create minimal fixtures
    @pytest_asyncio.fixture
    async def db_session():
        """Minimal db_session fixture - needs proper implementation."""
        yield None

    @pytest_asyncio.fixture
    async def isolated_db_engine():
        """Minimal isolated_db_engine fixture - needs proper implementation."""
        yield None


@pytest_asyncio.fixture
async def golden_path_client(db_session):
    """Client with mocked LLM for golden path tests - uses minimal test app."""
    import httpx
    from asgi_lifespan import LifespanManager
    from tests.unit.infrastructure.app_factory import create_test_app

    test_app = create_test_app()
    try:
        from apps.backend.db.session_app_scoped import get_db_session
        from apps.backend.services.persistence import save_campaign_run
        from apps.backend.services.db_models import CampaignRun
    except ImportError:
        from backend.db.session_app_scoped import get_db_session
        from backend.services.db_models import CampaignRun

    # REAL save_campaign_run that writes to test database
    async def _real_save_campaign_run(**kwargs):
        """Actually persist campaign to test database."""
        campaign = CampaignRun(
            city=kwargs.get("city", "jaipur"),
            festival=kwargs.get("festival", "diwali"),
            business_type=kwargs.get("business_type", "jewelry"),
            budget=kwargs.get("budget", 50000),
            language=kwargs.get("language", "hindi"),
            message=kwargs.get("message", "Test campaign message"),
            cultural_score=kwargs.get("cultural_score", 0.85),
            expected_roi=kwargs.get("expected_roi", 2.5),
            draft_json=kwargs.get("draft_json"),
            raw_json=kwargs.get("raw_json"),
            validation_json=kwargs.get("validation_json"),
        )
        db_session.add(campaign)
        await db_session.commit()
        return campaign.id

    # Apply the real save function as a patch for this test
    with patch(
        "backend.api.routes.campaigns.generate.save_campaign_run",
        _real_save_campaign_run,
    ):
        # Wire in test DB session
        async def _override_get_db():
            yield db_session

        test_app.dependency_overrides[get_db_session] = _override_get_db

        # Use LifespanManager to properly handle startup/shutdown
        async with LifespanManager(test_app):
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(test_app),
                base_url="http://testserver",
                headers={"x-test-token": os.environ.get("TEST_AUTH_TOKEN", "test")},
            ) as client:
                yield client

        # Cleanup
        test_app.dependency_overrides.pop(get_db_session, None)


@pytest.fixture
def mock_campaign_llm():
    """Access to the mock for assertions."""
    return _mock_langgraph_module.generate_campaign_with_langgraph


def pytest_sessionfinish():
    """Stop all patches at session end."""
    for p in _patches:
        p.stop()
