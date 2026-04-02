"""Contract tests for GrievanceTicketRepository.

These verify repository behavior WITHOUT touching SQLAlchemy internals.
All mocks are at Repository level, not ORM level.

2026 Standard: Tests mock Repository contracts, not implementation.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime

from backend.db.repositories.grievance import GrievanceTicketRepository
from backend.services.db_models import GrievanceTicket


class TestGrievanceTicketRepositoryContract:
    """Contract tests: Repository interface guarantees."""
    
    @pytest.fixture
    def mock_session(self):
        """Session mock that behaves like real AsyncSession."""
        session = AsyncMock()
        # Configure execute chain
        execute_result = MagicMock()
        session.execute.return_value = execute_result
        return session, execute_result
    
    @pytest.fixture
    def repo(self, mock_session):
        """Repository instance with mocked session."""
        session, _ = mock_session
        return GrievanceTicketRepository(session)
    
    @pytest.mark.asyncio
    async def test_exists_returns_bool_never_magicmock(self, repo, mock_session):
        """CRITICAL CONTRACT: exists() always returns bool.
        
        This prevents the MagicMock truthiness bug that caused original failures.
        """
        session, execute_result = mock_session
        
        # Test case 1: No ticket found
        execute_result.scalar_one_or_none.return_value = None
        result = await repo.exists("GRV-NOTFOUND")
        assert result is False  # Must be exactly False, not falsy
        assert type(result) is bool
        
        # Test case 2: Ticket found (string ID returned)
        execute_result.scalar_one_or_none.return_value = "GRV-001"
        result = await repo.exists("GRV-001")
        assert result is True
        assert type(result) is bool
        
        # Test case 3: MagicMock poisoned result (defensive)
        execute_result.scalar_one_or_none.return_value = MagicMock()
        result = await repo.exists("GRV-MOCK")
        assert result is False  # Defensive: reject non-string IDs
    
    @pytest.mark.asyncio
    async def test_get_by_id_returns_none_or_valid_instance(self, repo, mock_session):
        """CONTRACT: get_by_id returns None OR valid GrievanceTicket."""
        session, execute_result = mock_session
        
        # Mock returns None
        execute_result.scalar_one_or_none.return_value = None
        result = await repo.get_by_id("GRV-NOTFOUND")
        assert result is None
        
        # Mock returns valid GrievanceTicket
        valid_ticket = GrievanceTicket(
            id="GRV-001",
            user_id="user1",
            category="access",
            status="open",
            sla_deadline=datetime.now(),
            description="test"
        )
        execute_result.scalar_one_or_none.return_value = valid_ticket
        result = await repo.get_by_id("GRV-001")
        assert result is valid_ticket
        
        # Mock returns MagicMock (simulates test fixture issue)
        bad_mock = MagicMock()
        execute_result.scalar_one_or_none.return_value = bad_mock
        result = await repo.get_by_id("GRV-BAD")
        assert result is None  # Defensive: reject MagicMock
    
    @pytest.mark.asyncio
    async def test_get_with_payload_check_contract(self, repo, mock_session):
        """CONTRACT: Returns (exists: bool, same_payload: bool) tuple."""
        # All return values are tuples of two booleans
        session, execute_result = mock_session
        
        # Simulate: ticket doesn't exist
        execute_result.scalar_one_or_none.return_value = None
        exists, same = await repo.get_with_payload_check(
            "GRV-001", "user1", "access", "open", datetime.now(), "desc"
        )
        assert exists is False
        assert same is False
        assert isinstance(exists, bool)
        assert isinstance(same, bool)
    
    @pytest.mark.asyncio
    async def test_create_returns_bool(self, repo, mock_session):
        """CONTRACT: create() returns bool indicating success/failure."""
        session, _ = mock_session
        
        # Mock GrievanceTicket model
        with patch("backend.db.repositories.grievance.GrievanceTicket") as MockTicket:
            ticket_instance = MagicMock()
            MockTicket.return_value = ticket_instance
            
            # Success case
            result = await repo.create(ticket_instance)
            assert result is True
            assert type(result) is bool
            session.commit.assert_called_once()
            
            # Failure case
            session.reset_mock()
            session.commit.side_effect = Exception("DB Error")
            result = await repo.create(ticket_instance)
            assert result is False
            assert type(result) is bool
    
    @pytest.mark.asyncio
    async def test_save_ticket_idempotent_duplicate(self, repo, mock_session):
        """CONTRACT: save_ticket returns True for exact duplicate (idempotent)."""
        session, execute_result = mock_session
        
        # Simulate existing ticket with same payload
        existing_ticket = GrievanceTicket(
            id="GRV-001",
            user_id="user1",
            category="access",
            status="open",
            sla_deadline=datetime(2026, 3, 25, 12, 0),
            description="test complaint"
        )
        execute_result.scalar_one_or_none.return_value = existing_ticket
        
        result = await repo.save_ticket(
            ticket_id="GRV-001",
            user_id="user1",
            category="access",
            status="open",
            sla_deadline=datetime(2026, 3, 25, 12, 0),
            description="test complaint"
        )
        
        assert result is True  # Idempotent: same payload
        session.add.assert_not_called()  # No new record created
        session.commit.assert_not_called()
    
    @pytest.mark.asyncio
    async def test_save_ticket_conflict(self, repo, mock_session):
        """CONTRACT: save_ticket returns False for ID conflict (different payload)."""
        session, execute_result = mock_session
        
        # Simulate existing ticket with DIFFERENT payload
        existing_ticket = GrievanceTicket(
            id="GRV-001",
            user_id="user1",
            category="access",
            status="open",
            sla_deadline=datetime(2026, 3, 25, 12, 0),
            description="original complaint"
        )
        execute_result.scalar_one_or_none.return_value = existing_ticket
        
        result = await repo.save_ticket(
            ticket_id="GRV-001",
            user_id="user2",  # Different user!
            category="access",
            status="open",
            sla_deadline=datetime(2026, 3, 25, 12, 0),
            description="test complaint"
        )
        
        assert result is False  # Conflict detected
        session.add.assert_not_called()
    
    @pytest.mark.asyncio
    async def test_save_ticket_new(self, repo, mock_session):
        """CONTRACT: save_ticket creates ticket when not exists."""
        session, execute_result = mock_session
        
        # No existing ticket
        execute_result.scalar_one_or_none.return_value = None
        
        result = await repo.save_ticket(
            ticket_id="GRV-NEW",
            user_id="user1",
            category="access",
            status="open",
            sla_deadline=datetime(2026, 3, 25, 12, 0),
            description="new complaint"
        )
        
        assert result is True
        session.add.assert_called_once()  # Ticket was added
        session.commit.assert_called_once()


class TestRepositoryFactory:
    """Contract tests for RepositoryFactory."""
    
    @pytest.mark.asyncio
    async def test_get_repository_yields_repo_with_session(self):
        """CONTRACT: Factory provides repository with valid session."""
        from backend.db.repositories import RepositoryFactory
        
        with patch("backend.db.repositories.get_async_session") as mock_get_session:
            mock_session = AsyncMock()
            
            # Create proper async context manager
            mock_get_session.return_value.__aenter__ = AsyncMock(return_value=mock_session)
            mock_get_session.return_value.__aexit__ = AsyncMock(return_value=None)
            
            async with RepositoryFactory.get_repository(GrievanceTicketRepository) as repo:
                assert isinstance(repo, GrievanceTicketRepository)
                assert repo.session is mock_session
