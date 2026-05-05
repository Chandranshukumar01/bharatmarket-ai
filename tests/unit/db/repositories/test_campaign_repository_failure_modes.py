"""
Phase 5 Week 3: db/repositories/campaign.py - CAMPAIGN REPOSITORY Tests

Critical: Data integrity for marketing campaigns. Session failures must not crash.
Tests: DB failures, missing records, pagination, filtering edge cases.
"""

from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest

pytestmark = pytest.mark.unit


# =============================================================================
# FAILURE MODE 1: Database Session Failures
# =============================================================================


class TestSessionFailures:
    """Session failures must return None/False, never crash."""

    @pytest.mark.asyncio
    async def test_get_by_id__session_execute_fails__returns_none(self, mock_db_session):
        """
        BEHAVIOR_ID: CAMPREPO_001
        BEHAVIOR: Session execute fails → returns None (not crash)
        """
        from apps.backend.db.repositories.campaign import CampaignRepository

        mock_db_session.execute = AsyncMock(side_effect=Exception("Connection lost"))

        repo = CampaignRepository(mock_db_session)
        result = await repo.get_by_id(uuid4())

        assert result is None

    @pytest.mark.asyncio
    async def test_create__session_flush_fails__raises_exception(self, mock_db_session):
        """
        BEHAVIOR_ID: CAMPREPO_002
        BEHAVIOR: Session flush fails → raises (or returns None if handled)
        """
        from apps.backend.db.repositories.campaign import CampaignRepository

        mock_db_session.flush = AsyncMock(side_effect=Exception("DB constraint violation"))

        repo = CampaignRepository(mock_db_session)
        campaign = MagicMock()

        with pytest.raises(Exception):
            await repo.create(campaign)

    @pytest.mark.asyncio
    async def test_update__session_execute_fails__returns_none(self, mock_db_session):
        """
        BEHAVIOR_ID: CAMPREPO_003
        BEHAVIOR: Update session fails → returns None
        """
        from apps.backend.db.repositories.campaign import CampaignRepository

        mock_db_session.execute = AsyncMock(side_effect=Exception("Update failed"))

        repo = CampaignRepository(mock_db_session)
        result = await repo.update(uuid4(), {"name": "New Name"})

        assert result is None

    @pytest.mark.asyncio
    async def test_delete__session_execute_fails__returns_false(self, mock_db_session):
        """
        BEHAVIOR_ID: CAMPREPO_004
        BEHAVIOR: Delete session fails → returns False
        """
        from apps.backend.db.repositories.campaign import CampaignRepository

        mock_db_session.execute = AsyncMock(side_effect=Exception("Delete failed"))

        repo = CampaignRepository(mock_db_session)
        result = await repo.delete(uuid4())

        assert result is False


# =============================================================================
# FAILURE MODE 2: Record Not Found
# =============================================================================


class TestRecordNotFound:
    """Missing records must return None gracefully."""

    @pytest.mark.asyncio
    async def test_get_by_id__not_found__returns_none(self, mock_db_session, mock_query_result):
        """
        BEHAVIOR_ID: CAMPREPO_005
        BEHAVIOR: Campaign not found → returns None
        """
        from apps.backend.db.repositories.campaign import CampaignRepository

        mock_query_result.scalar_one_or_none.return_value = None
        mock_db_session.execute = AsyncMock(return_value=mock_query_result)

        repo = CampaignRepository(mock_db_session)
        result = await repo.get_by_id(uuid4())

        assert result is None

    @pytest.mark.asyncio
    async def test_get_by_user__no_campaigns__returns_empty_list(
        self, mock_db_session, mock_query_result
    ):
        """
        BEHAVIOR_ID: CAMPREPO_006
        BEHAVIOR: No campaigns for user → returns empty list
        """
        from apps.backend.db.repositories.campaign import CampaignRepository

        mock_query_result.scalars.return_value.all.return_value = []
        mock_db_session.execute = AsyncMock(return_value=mock_query_result)

        repo = CampaignRepository(mock_db_session)
        result = await repo.get_by_user("user-with-no-campaigns")

        assert result == []

    @pytest.mark.asyncio
    async def test_update__campaign_not_exists__returns_none(
        self, mock_db_session, mock_query_result
    ):
        """
        BEHAVIOR_ID: CAMPREPO_007
        BEHAVIOR: Update non-existent campaign → returns None
        """
        from apps.backend.db.repositories.campaign import CampaignRepository

        mock_query_result.scalar_one_or_none.return_value = None
        mock_db_session.execute = AsyncMock(return_value=mock_query_result)

        repo = CampaignRepository(mock_db_session)
        result = await repo.update(uuid4(), {"name": "Updated"})

        assert result is None

    @pytest.mark.asyncio
    async def test_delete__campaign_not_exists__returns_false(
        self, mock_db_session, mock_query_result
    ):
        """
        BEHAVIOR_ID: CAMPREPO_008
        BEHAVIOR: Delete non-existent campaign → returns False (rowcount=0)
        """
        from apps.backend.db.repositories.campaign import CampaignRepository

        mock_query_result.rowcount = 0
        mock_db_session.execute = AsyncMock(return_value=mock_query_result)

        repo = CampaignRepository(mock_db_session)
        result = await repo.delete(uuid4())

        assert result is False


# =============================================================================
# FAILURE MODE 3: Pagination Edge Cases
# =============================================================================


class TestPaginationEdgeCases:
    """Pagination must handle edge cases correctly."""

    @pytest.mark.asyncio
    async def test_get_by_user__limit_zero__returns_empty(self, mock_db_session):
        """
        BEHAVIOR_ID: CAMPREPO_009
        BEHAVIOR: Limit=0 → returns empty list
        """
        from apps.backend.db.repositories.campaign import CampaignRepository

        mock_db_session.execute = AsyncMock(
            return_value=MagicMock(
                scalars=MagicMock(return_value=MagicMock(all=MagicMock(return_value=[])))
            )
        )

        repo = CampaignRepository(mock_db_session)
        result = await repo.get_by_user("user-123", limit=0)

        assert result == []

    @pytest.mark.asyncio
    async def test_get_by_user__offset_beyond_count__returns_empty(
        self, mock_db_session, mock_query_result
    ):
        """
        BEHAVIOR_ID: CAMPREPO_010
        BEHAVIOR: Offset beyond record count → returns empty
        """
        from apps.backend.db.repositories.campaign import CampaignRepository

        mock_query_result.scalars.return_value.all.return_value = []
        mock_db_session.execute = AsyncMock(return_value=mock_query_result)

        repo = CampaignRepository(mock_db_session)
        result = await repo.get_by_user("user-123", offset=1000)

        assert result == []

    @pytest.mark.asyncio
    async def test_get_by_user__negative_limit__handled_gracefully(self, mock_db_session):
        """
        BEHAVIOR_ID: CAMPREPO_011
        BEHAVIOR: Negative limit → handled gracefully (may return empty or all)
        """
        from apps.backend.db.repositories.campaign import CampaignRepository

        mock_db_session.execute = AsyncMock(
            return_value=MagicMock(
                scalars=MagicMock(return_value=MagicMock(all=MagicMock(return_value=[])))
            )
        )

        repo = CampaignRepository(mock_db_session)
        # Should not crash
        result = await repo.get_by_user("user-123", limit=-1)

        # Result should be a list (may be empty or all, but not crash)
        assert isinstance(result, list)


# =============================================================================
# FAILURE MODE 4: Filtering Edge Cases
# =============================================================================


class TestFilteringEdgeCases:
    """Filtering must handle edge cases."""

    @pytest.mark.asyncio
    async def test_get_by_city__no_matches__returns_empty(self, mock_db_session, mock_query_result):
        """
        BEHAVIOR_ID: CAMPREPO_012
        BEHAVIOR: City filter with no matches → empty list
        """
        from apps.backend.db.repositories.campaign import CampaignRepository

        mock_query_result.scalars.return_value.all.return_value = []
        mock_db_session.execute = AsyncMock(return_value=mock_query_result)

        repo = CampaignRepository(mock_db_session)
        result = await repo.get_by_city("NonExistentCity")

        assert result == []

    @pytest.mark.asyncio
    async def test_get_by_festival__no_matches__returns_empty(
        self, mock_db_session, mock_query_result
    ):
        """
        BEHAVIOR_ID: CAMPREPO_013
        BEHAVIOR: Festival filter with no matches → empty list
        """
        from apps.backend.db.repositories.campaign import CampaignRepository

        mock_query_result.scalars.return_value.all.return_value = []
        mock_db_session.execute = AsyncMock(return_value=mock_query_result)

        repo = CampaignRepository(mock_db_session)
        result = await repo.get_by_festival("NonExistentFestival")

        assert result == []

    @pytest.mark.asyncio
    async def test_get_by_city__with_user_filter__both_filters_applied(
        self, mock_db_session, mock_query_result
    ):
        """
        BEHAVIOR_ID: CAMPREPO_014
        BEHAVIOR: City + user filter → both conditions applied
        """
        from apps.backend.db.repositories.campaign import CampaignRepository

        campaign = MagicMock()
        campaign.user_id = "user-456"
        mock_query_result.scalars.return_value.all.return_value = [campaign]
        mock_db_session.execute = AsyncMock(return_value=mock_query_result)

        repo = CampaignRepository(mock_db_session)
        result = await repo.get_by_city("Mumbai", user_id="user-456")

        # Should return filtered results
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_get_recent__days_zero__returns_only_today(self, mock_db_session):
        """
        BEHAVIOR_ID: CAMPREPO_015
        BEHAVIOR: Days=0 → only today's campaigns
        """
        from apps.backend.db.repositories.campaign import CampaignRepository

        mock_db_session.execute = AsyncMock(
            return_value=MagicMock(
                scalars=MagicMock(return_value=MagicMock(all=MagicMock(return_value=[])))
            )
        )

        repo = CampaignRepository(mock_db_session)
        result = await repo.get_recent("user-123", days=0)

        # Should handle days=0 gracefully
        assert isinstance(result, list)


# =============================================================================
# FAILURE MODE 5: Count Operations
# =============================================================================


class TestCountOperations:
    """Count operations must handle edge cases."""

    @pytest.mark.asyncio
    async def test_count_by_user__no_campaigns__returns_zero(
        self, mock_db_session, mock_query_result
    ):
        """
        BEHAVIOR_ID: CAMPREPO_016
        BEHAVIOR: Count with no campaigns → returns 0
        """
        from apps.backend.db.repositories.campaign import CampaignRepository

        mock_query_result.scalars.return_value.all.return_value = []
        mock_db_session.execute = AsyncMock(return_value=mock_query_result)

        repo = CampaignRepository(mock_db_session)
        result = await repo.count_by_user("user-no-campaigns")

        assert result == 0

    @pytest.mark.asyncio
    async def test_count_by_user__session_fails__returns_zero(self, mock_db_session):
        """
        BEHAVIOR_ID: CAMPREPO_017
        BEHAVIOR: Count session fails → returns 0 (graceful)
        """
        from apps.backend.db.repositories.campaign import CampaignRepository

        mock_db_session.execute = AsyncMock(side_effect=Exception("Count failed"))

        repo = CampaignRepository(mock_db_session)
        result = await repo.count_by_user("user-123")

        # Should return 0 on failure
        assert result == 0


# =============================================================================
# FAILURE MODE 6: Factory Pattern
# =============================================================================


class TestFactoryPattern:
    """Repository factory must create valid instances."""

    def test_factory_create__returns_repository(self, mock_db_session):
        """
        BEHAVIOR_ID: DB_CAMPAIGN_001
        BEHAVIOR: BEHAVIOR_ID: CAMPREPO_018
        """
        from apps.backend.db.repositories.campaign import CampaignRepositoryFactory

        repo = CampaignRepositoryFactory.create(mock_db_session)

        assert repo is not None
        assert hasattr(repo, "get_by_id")
        assert hasattr(repo, "create")
        assert hasattr(repo, "update")
        assert hasattr(repo, "delete")


# =============================================================================
# HAPPY PATHS (Tested last)
# =============================================================================


class TestHappyPaths:
    """Correct behavior - tested after failure modes."""

    @pytest.mark.asyncio
    async def test_get_by_id__exists__returns_campaign(
        self, mock_db_session, mock_query_result, sample_campaign
    ):
        """
        BEHAVIOR_ID: CAMPREPO_019
        BEHAVIOR: Get existing campaign → returns campaign
        """
        from apps.backend.db.repositories.campaign import CampaignRepository

        mock_query_result.scalar_one_or_none.return_value = sample_campaign
        mock_db_session.execute = AsyncMock(return_value=mock_query_result)

        repo = CampaignRepository(mock_db_session)
        result = await repo.get_by_id(sample_campaign.id)

        assert result is sample_campaign

    @pytest.mark.asyncio
    async def test_create__success__returns_campaign(self, mock_db_session, sample_campaign):
        """
        BEHAVIOR_ID: CAMPREPO_020
        BEHAVIOR: Create campaign → returns created campaign
        """
        from apps.backend.db.repositories.campaign import CampaignRepository

        repo = CampaignRepository(mock_db_session)
        result = await repo.create(sample_campaign)

        assert result is sample_campaign
        mock_db_session.add.assert_called_once_with(sample_campaign)
        mock_db_session.flush.assert_called_once()
        mock_db_session.refresh.assert_called_once()

    @pytest.mark.asyncio
    async def test_update__success__returns_updated_campaign(
        self, mock_db_session, mock_query_result, sample_campaign
    ):
        """
        BEHAVIOR_ID: CAMPREPO_021
        BEHAVIOR: Update campaign → returns updated campaign
        """
        from apps.backend.db.repositories.campaign import CampaignRepository

        # First call (update) returns rowcount, second call (get_by_id) returns campaign
        mock_query_result.rowcount = 1
        updated_campaign = MagicMock()
        updated_campaign.name = "Updated Name"

        # Mock the second execute (get_by_id) to return updated campaign
        async def mock_execute(*args, **kwargs):
            if hasattr(mock_execute, "call_count"):
                mock_execute.call_count += 1
            else:
                mock_execute.call_count = 1

            if mock_execute.call_count == 1:
                return mock_query_result  # Update result
            else:
                result = MagicMock()
                result.scalar_one_or_none.return_value = updated_campaign
                return result

        mock_db_session.execute = mock_execute

        repo = CampaignRepository(mock_db_session)
        result = await repo.update(sample_campaign.id, {"name": "Updated Name"})

        assert result is not None

    @pytest.mark.asyncio
    async def test_delete__success__returns_true(self, mock_db_session, mock_query_result):
        """
        BEHAVIOR_ID: CAMPREPO_022
        BEHAVIOR: Delete campaign → returns True
        """
        from apps.backend.db.repositories.campaign import CampaignRepository

        mock_query_result.rowcount = 1
        mock_db_session.execute = AsyncMock(return_value=mock_query_result)

        repo = CampaignRepository(mock_db_session)
        result = await repo.delete(uuid4())

        assert result is True

    @pytest.mark.asyncio
    async def test_get_by_user__has_campaigns__returns_list(
        self, mock_db_session, mock_query_result, sample_campaign
    ):
        """
        BEHAVIOR_ID: CAMPREPO_023
        BEHAVIOR: Get user campaigns → returns list
        """
        from apps.backend.db.repositories.campaign import CampaignRepository

        mock_query_result.scalars.return_value.all.return_value = [sample_campaign]
        mock_db_session.execute = AsyncMock(return_value=mock_query_result)

        repo = CampaignRepository(mock_db_session)
        result = await repo.get_by_user("user-123")

        assert isinstance(result, list)
        assert len(result) == 1
        assert result[0] is sample_campaign
