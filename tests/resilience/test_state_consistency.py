"""State consistency chaos tests - verify no partial writes or corruption under failure.

These tests ensure ACID properties hold even during outages.
"""
import pytest
from unittest.mock import patch, AsyncMock
from sqlalchemy import select
from tests.conftest import TEST_AUTH_TOKEN

import os

pytestmark = [
    pytest.mark.chaos,
    pytest.mark.e2e,
    pytest.mark.skipif(
        not os.getenv("CI") and not os.getenv("RUN_CHAOS_TESTS"),
        reason="Chaos tests require CI environment or RUN_CHAOS_TESTS=1"
    ),
]


@pytest.mark.asyncio
class TestStateConsistency:
    """Chaos: Database state must remain consistent regardless of failures."""

    async def test_no_partial_writes_on_cache_failure(self, golden_path_client, db_session):
        """Chaos: DB commit succeeds but cache write fails → verify consistency.
        
        Expected: Either full rollback OR campaign marked as 'pending_reconciliation'.
        Never: Partial data that looks complete but is actually broken.
        """
        from backend.core.db.models import CampaignRun
        
        # Count campaigns before
        result = await db_session.execute(select(CampaignRun))
        count_before = len(result.scalars().all())
        
        # Mock cache to fail after (hypothetically) DB commit
        with patch("backend.core.cache.manager.get_cache") as mock_cache:
            mock_cache_instance = AsyncMock()
            mock_cache_instance.set.side_effect = Exception("Redis down after DB commit")
            mock_cache.return_value = mock_cache_instance
            
            response = await golden_path_client.post(
                "/api/v1/campaigns/generate",
                json={
                    "city": "jaipur",
                    "business_type": "fashion",
                    "festival": "diwali",
                    "budget": 50000,
                    "languages": ["hindi"],
                    "channels": ["whatsapp"],
                },
                headers={"x-test-token": TEST_AUTH_TOKEN}
            )
        
        # Refresh session to see current DB state
        await db_session.commit()
        result = await db_session.execute(select(CampaignRun))
        campaigns_after = result.scalars().all()
        count_after = len(campaigns_after)
        
        # Either:
        # 1. No new campaign (rolled back)
        # 2. New campaign exists with proper state
        if count_after > count_before:
            # If campaign was created, it should have required fields
            new_campaign = campaigns_after[-1]
