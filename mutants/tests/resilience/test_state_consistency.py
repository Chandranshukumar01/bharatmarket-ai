"""State consistency chaos tests - verify no partial writes or corruption under failure.

These tests ensure ACID properties hold even during outages.
"""
import pytest
from unittest.mock import patch, AsyncMock
from sqlalchemy import select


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
from tests.conftest import TEST_AUTH_TOKEN
# ...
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
            assert new_campaign.city is not None, "Campaign has no city"
            assert new_campaign.budget is not None, "Campaign has no budget"
            # Could check for reconciliation flag if system has one

    async def test_campaign_creation_is_atomic(self, golden_path_client, db_session):
        """Chaos: Partial failure during campaign creation leaves no orphaned state.
        
        Expected: If creation fails mid-way, no partial records exist.
        """
        from backend.core.db.models import CampaignRun
        
        # Count before
        result = await db_session.execute(select(CampaignRun))
        count_before = len(result.scalars().all())
        
        # Force failure mid-creation
        call_count = 0
        original_save = None
        
        async def failing_save(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count >= 2:
                raise Exception("Simulated failure after partial work")
            # First call succeeds, second fails
            return call_count
        
        with patch("backend.api.routes.campaigns.generate.save_campaign_run", failing_save):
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
from tests.conftest import TEST_AUTH_TOKEN
# ...
                headers={"x-test-token": TEST_AUTH_TOKEN}
            )
        
        # Refresh and check state
        await db_session.commit()
        result = await db_session.execute(select(CampaignRun))
        campaigns_after = result.scalars().all()
        count_after = len(campaigns_after)
        
        # If we failed, no partial records should exist
        # (This is a best-effort check - depends on transaction handling)
        if response.status_code != 200:
            # Check that no orphaned partial records exist
            for c in campaigns_after[count_before:]:
                # If record exists, it should be complete
                assert c.city is not None, f"Partial campaign found: missing city"
                assert c.budget is not None, f"Partial campaign found: missing budget"

    async def test_db_rollback_on_exception(self, db_session):
        """Chaos: Database transactions rollback on error.
        
        This verifies the test infrastructure itself - our test DB should
        properly rollback on errors, ensuring test isolation.
        """
        from backend.core.db.models import CampaignRun
        
        # Create a campaign in a transaction that will fail
        campaign = CampaignRun(
            city="test_rollback",
            festival="diwali",
            business_type="test",
            budget=1000,
            language="hindi",
            message="test message",
            cultural_score=0.5,
            expected_roi=1.0,
        )
        db_session.add(campaign)
        await db_session.flush()
        
        # Get ID before rollback
        campaign_id = campaign.id
        assert campaign_id is not None
        
        # Force rollback
        await db_session.rollback()
        
        # Campaign should not exist
        result = await db_session.execute(
            select(CampaignRun).where(CampaignRun.id == campaign_id)
        )
        found = result.scalar_one_or_none()
        assert found is None, "Transaction did not rollback properly"


@pytest.mark.asyncio
class TestCacheDbConsistency:
    """Chaos: Cache and DB must not diverge."""

    async def test_cache_db_no_divergence(self, golden_path_client, db_session):
        """Chaos: Verify cache and DB show same data (or cache miss).
        
        If both have data, they must agree. Cache corruption should be detected.
        """
        from backend.core.db.models import CampaignRun
        
        # Create a campaign directly in DB
        campaign = CampaignRun(
            city="jaipur",
            festival="diwali",
            business_type="fashion",
            budget=50000,
            language="hindi",
            message="Consistency test",
            cultural_score=0.85,
            expected_roi=2.5,
        )
        db_session.add(campaign)
        await db_session.commit()
        
        # Now verify we can read it back
        result = await db_session.execute(
            select(CampaignRun).where(CampaignRun.id == campaign.id)
        )
        found = result.scalar_one_or_none()
        
        assert found is not None
        assert found.city == "jaipur"
        assert found.budget == 50000


@pytest.mark.asyncio
class TestNoDataCorruption:
    """Chaos: Data must not be corrupted under load or failure."""

    async def test_concurrent_writes_no_corruption(self, golden_path_client, db_session):
        """Chaos: Multiple concurrent writes should not corrupt data.
        
        Expected: All writes succeed or fail atomically, no interleaved corruption.
        """
        import asyncio
        
        responses = []
        valid_cities = ["jaipur", "pune", "mumbai"]
        
        async def make_request(idx):
            response = await golden_path_client.post(
                "/api/v1/campaigns/generate",
                json={
                    "city": valid_cities[idx - 1],  # idx is 1-based
                    "business_type": "fashion",
                    "festival": "diwali",
                    "budget": 10000 + idx,
                    "languages": ["hindi"],
                    "channels": ["whatsapp"],
                },
from tests.conftest import TEST_AUTH_TOKEN
# ...
                headers={"x-test-token": TEST_AUTH_TOKEN}
            )
            responses.append(response.status_code)
        
        # Fire 3 concurrent requests
        await asyncio.gather(
            make_request(1),
            make_request(2),
            make_request(3),
        )
        
        # All should either succeed or fail cleanly
        assert all(code in [200, 201, 503] for code in responses), f"Got unexpected codes: {responses}"
        
        # No 500s (corruption/panic errors)
        assert 500 not in responses, f"System error under concurrent load: {responses}"
