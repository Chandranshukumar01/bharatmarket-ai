"""
Phase 5 Week 3: db/repositories/grievance.py - GRIEVANCE REPOSITORY Tests

Critical: DPDP compliance for grievances. Idempotency must work correctly.
Tests: Idempotency conflicts, payload validation, MagicMock defense, SLA handling.
"""

from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock

import pytest

pytestmark = pytest.mark.unit


# =============================================================================
# FAILURE MODE 1: Idempotency Conflicts
# =============================================================================


class TestIdempotencyConflicts:
    """Idempotency must detect payload mismatches correctly."""

    @pytest.mark.asyncio
    async def test_save_ticket__same_id_different_payload__returns_false(self, mock_db_session):
        """
        BEHAVIOR_ID: GRIEV_001
        BEHAVIOR: Same ticket ID, different payload → returns False (conflict)
        """
        from apps.backend.core.db.models import GrievanceTicket
        from apps.backend.db.repositories.grievance import GrievanceTicketRepository

        # Create existing ticket with different description
        existing = GrievanceTicket(
            id="GRV-20240101-123456",
            user_id="user-123",
            category="access",
            status="OPEN",
            sla_deadline=datetime.now(UTC) + timedelta(days=7),
            description="Original description",  # Different from new
        )

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = existing
        mock_db_session.execute = AsyncMock(return_value=mock_result)

        repo = GrievanceTicketRepository(mock_db_session)
        result = await repo.save_ticket(
            ticket_id="GRV-20240101-123456",
            user_id="user-123",
            category="access",
            status="OPEN",
            sla_deadline=datetime.now(UTC) + timedelta(days=7),
            description="Different description",  # Payload mismatch
        )

        assert result is False  # Conflict detected

        sla = datetime.now(UTC) + timedelta(days=7)
        desc = "Same description"

        existing = GrievanceTicket(
            id="GRV-20240101-123456",
            user_id="user-123",
            category="access",
            status="OPEN",
            sla_deadline=sla,
            description=desc,
        )

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = existing
        mock_db_session.execute = AsyncMock(return_value=mock_result)

        repo = GrievanceTicketRepository(mock_db_session)
        result = await repo.save_ticket(
            ticket_id="GRV-20240101-123456",
            user_id="user-123",
            category="access",
            status="OPEN",
            sla_deadline=sla,
            description=desc,
        )

        assert result is True  # Idempotent save


# =============================================================================
# FAILURE MODE 2: Database Session Failures
# =============================================================================


class TestSessionFailures:
    """Session failures must return False, never crash."""

    @pytest.mark.asyncio
    async def test_save_ticket__create_fails__returns_false(self, mock_db_session):
        """
        BEHAVIOR_ID: GRIEV_002
        BEHAVIOR: Create fails → returns False
        """
        from apps.backend.db.repositories.grievance import GrievanceTicketRepository

        # No existing ticket (will try to create)
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db_session.execute = AsyncMock(return_value=mock_result)
        mock_db_session.add = AsyncMock()
        mock_db_session.commit = AsyncMock(side_effect=Exception("DB constraint violation"))
        mock_db_session.rollback = AsyncMock()

        repo = GrievanceTicketRepository(mock_db_session)
        result = await repo.save_ticket(
            ticket_id="GRV-20240101-123456",
            user_id="user-123",
            category="access",
            status="OPEN",
            sla_deadline=datetime.now(UTC) + timedelta(days=7),
            description="Test",
        )

        assert result is False
        mock_db_session.rollback.assert_called_once()

    @pytest.mark.asyncio
    async def test_exists__session_fails__returns_false(self, mock_db_session):
        """
        BEHAVIOR_ID: GRIEV_003
        BEHAVIOR: Exists check fails → returns False (assume doesn't exist)
        """
        from apps.backend.db.repositories.grievance import GrievanceTicketRepository

        mock_db_session.execute = AsyncMock(side_effect=Exception("Connection lost"))

        repo = GrievanceTicketRepository(mock_db_session)
        result = await repo.exists("GRV-20240101-123456")

        assert result is False

    @pytest.mark.asyncio
    async def test_get_by_id__session_fails__returns_none(self, mock_db_session):
        """
        BEHAVIOR_ID: GRIEV_004
        BEHAVIOR: Get by ID fails → returns None
        """
        from apps.backend.db.repositories.grievance import GrievanceTicketRepository

        mock_db_session.execute = AsyncMock(side_effect=Exception("Query failed"))

        repo = GrievanceTicketRepository(mock_db_session)
        result = await repo.get_by_id("GRV-20240101-123456")

        assert result is None


# =============================================================================
# FAILURE MODE 3: MagicMock Defense
# =============================================================================


class TestMagicMockDefense:
    """Repository must defend against MagicMock in test environments."""

    @pytest.mark.asyncio
    async def test_exists__scalar_result_is_magicmock__returns_false(self, mock_db_session):
        """
        BEHAVIOR_ID: GRIEV_005
        BEHAVIOR: scalar_one_or_none returns MagicMock → returns False (defensive)
        """
        from apps.backend.db.repositories.grievance import GrievanceTicketRepository

        # This simulates a problematic test environment where scalar returns MagicMock
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = MagicMock()  # Not a string!
        mock_db_session.execute = AsyncMock(return_value=mock_result)

        repo = GrievanceTicketRepository(mock_db_session)
        result = await repo.exists("GRV-20240101-123456")

        # Should return False because MagicMock is not isinstance(str)
        assert result is False

    @pytest.mark.asyncio
    async def test_get_by_id__result_is_magicmock__returns_none(self, mock_db_session):
        """
        BEHAVIOR_ID: GRIEV_006
        BEHAVIOR: get_by_id returns MagicMock instance → returns None (defensive)
        """
        from apps.backend.db.repositories.grievance import GrievanceTicketRepository

        mock_result = MagicMock()
        # Return a MagicMock that's not a GrievanceTicket
        magic_instance = MagicMock()
        mock_result.scalar_one_or_none.return_value = magic_instance
        mock_db_session.execute = AsyncMock(return_value=mock_result)

        repo = GrievanceTicketRepository(mock_db_session)
        result = await repo.get_by_id("GRV-20240101-123456")

        # Should return None because MagicMock fails _is_valid_instance check
        assert result is None


# =============================================================================
# FAILURE MODE 4: SLA Deadline Edge Cases
# =============================================================================


class TestSLAEdgeCases:
    """SLA deadline edge cases must be handled."""

    @pytest.mark.asyncio
    async def test_save_ticket__sla_in_past__still_saves(self, mock_db_session):
        """
        BEHAVIOR_ID: GRIEV_007
        BEHAVIOR: SLA in past → still saves (validation is caller's responsibility)
        """
        from apps.backend.db.repositories.grievance import GrievanceTicketRepository

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db_session.execute = AsyncMock(return_value=mock_result)
        mock_db_session.add = AsyncMock()
        mock_db_session.commit = AsyncMock(return_value=None)

        repo = GrievanceTicketRepository(mock_db_session)
        result = await repo.save_ticket(
            ticket_id="GRV-20240101-123456",
            user_id="user-123",
            category="access",
            status="OPEN",
            sla_deadline=datetime.now(UTC) - timedelta(days=1),  # Past SLA
            description="Past SLA ticket",
        )

        assert result is True

    @pytest.mark.asyncio
    async def test_save_ticket__sla_exactly_now__saves(self, mock_db_session):
        """
        BEHAVIOR_ID: GRIEV_008
        BEHAVIOR: SLA exactly now → saves
        """
        from apps.backend.db.repositories.grievance import GrievanceTicketRepository

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db_session.execute = AsyncMock(return_value=mock_result)
        mock_db_session.add = AsyncMock()
        mock_db_session.commit = AsyncMock(return_value=None)

        repo = GrievanceTicketRepository(mock_db_session)
        result = await repo.save_ticket(
            ticket_id="GRV-20240101-123456",
            user_id="user-123",
            category="access",
            status="OPEN",
            sla_deadline=datetime.now(UTC),  # Now
            description="Due now",
        )

        assert result is True


# =============================================================================
# FAILURE MODE 5: Payload Validation Edge Cases
# =============================================================================


class TestPayloadValidationEdgeCases:
    """Payload checks must handle all edge cases."""

    @pytest.mark.asyncio
    async def test_get_with_payload_check__ticket_not_found__returns_false_false(
        self, mock_db_session
    ):
        """
        BEHAVIOR_ID: GRIEV_009
        BEHAVIOR: Ticket not found → returns (False, False)
        """
        from apps.backend.db.repositories.grievance import GrievanceTicketRepository

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db_session.execute = AsyncMock(return_value=mock_result)

        repo = GrievanceTicketRepository(mock_db_session)
        exists, same_payload = await repo.get_with_payload_check(
            ticket_id="GRV-NONEXISTENT",
            expected_user_id="user-123",
            expected_category="access",
            expected_status="OPEN",
            expected_sla_deadline=datetime.now(UTC),
            expected_description="Test",
        )

        assert exists is False
        assert same_payload is False

    @pytest.mark.asyncio
    async def test_get_with_payload_check__partial_match__returns_true_false(self, mock_db_session):
        """
        BEHAVIOR_ID: GRIEV_010
        BEHAVIOR: Partial payload match → returns (True, False)
        """
        from apps.backend.core.db.models import GrievanceTicket
        from apps.backend.db.repositories.grievance import GrievanceTicketRepository

        existing = GrievanceTicket(
            id="GRV-20240101-123456",
            user_id="user-123",
            category="access",
            status="OPEN",
            sla_deadline=datetime.now(UTC) + timedelta(days=7),
            description="Original description",
        )

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = existing
        mock_db_session.execute = AsyncMock(return_value=mock_result)

        repo = GrievanceTicketRepository(mock_db_session)
        exists, same_payload = await repo.get_with_payload_check(
            ticket_id="GRV-20240101-123456",
            expected_user_id="user-123",  # Same
            expected_category="access",  # Same
            expected_status="RESOLVED",  # Different!
            expected_sla_deadline=datetime.now(UTC) + timedelta(days=7),  # Same
            expected_description="Original description",  # Same
        )

        assert exists is True
        assert same_payload is False


# =============================================================================
# HAPPY PATHS (Tested last)
# =============================================================================


class TestHappyPaths:
    """Correct behavior - tested after failure modes."""

    @pytest.mark.asyncio
    async def test_save_ticket__new_ticket__creates_and_returns_true(self, mock_db_session):
        """
        BEHAVIOR_ID: GRIEV_011
        BEHAVIOR: New ticket → creates and returns True
        """
        from apps.backend.db.repositories.grievance import GrievanceTicketRepository

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        mock_db_session.execute = AsyncMock(return_value=mock_result)
        mock_db_session.add = AsyncMock()
        mock_db_session.commit = AsyncMock(return_value=None)

        repo = GrievanceTicketRepository(mock_db_session)
        result = await repo.save_ticket(
            ticket_id="GRV-20240101-123456",
            user_id="user-123",
            category="access",
            status="OPEN",
            sla_deadline=datetime.now(UTC) + timedelta(days=7),
            description="New ticket",
        )

        assert result is True
        mock_db_session.add.assert_called_once()
        mock_db_session.commit.assert_called_once()

    @pytest.mark.asyncio
    async def test_exists__ticket_exists__returns_true(self, mock_db_session):
        """
        BEHAVIOR_ID: GRIEV_012
        BEHAVIOR: Ticket exists → returns True
        """
        from apps.backend.db.repositories.grievance import GrievanceTicketRepository

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = "GRV-20240101-123456"  # Real string
        mock_db_session.execute = AsyncMock(return_value=mock_result)

        repo = GrievanceTicketRepository(mock_db_session)
        result = await repo.exists("GRV-20240101-123456")

        assert result is True

    @pytest.mark.asyncio
    async def test_get_by_id__ticket_exists__returns_ticket(
        self, mock_db_session, sample_grievance_ticket
    ):
        """
        BEHAVIOR_ID: GRIEV_013
        BEHAVIOR: Get existing ticket → returns ticket
        """
        from apps.backend.core.db.models import GrievanceTicket
        from apps.backend.db.repositories.grievance import GrievanceTicketRepository

        # Create a real GrievanceTicket instance
        ticket = GrievanceTicket(
            id="GRV-20240101-123456",
            user_id="user-123",
            category="access",
            status="OPEN",
            sla_deadline=datetime.now(UTC),
            description="Test",
        )

        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = ticket
        mock_db_session.execute = AsyncMock(return_value=mock_result)

        repo = GrievanceTicketRepository(mock_db_session)
        result = await repo.get_by_id("GRV-20240101-123456")

        assert result is ticket
        assert isinstance(result, GrievanceTicket)

    @pytest.mark.asyncio
    async def test_create__success__returns_true(self, mock_db_session):
        """
        BEHAVIOR_ID: GRIEV_014
        BEHAVIOR: Create ticket → returns True
        """
        from apps.backend.core.db.models import GrievanceTicket
        from apps.backend.db.repositories.grievance import GrievanceTicketRepository

        mock_db_session.add = AsyncMock()
        mock_db_session.commit = AsyncMock(return_value=None)

        ticket = GrievanceTicket(
            id="GRV-20240101-123456",
            user_id="user-123",
            category="access",
            status="OPEN",
            sla_deadline=datetime.now(UTC),
            description="Test",
        )

        repo = GrievanceTicketRepository(mock_db_session)
        result = await repo.create(ticket)

        assert result is True
