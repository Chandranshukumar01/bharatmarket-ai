"""
Unit Tests: Authentication Service - Pure Domain Logic

Zero external dependencies - all dependencies injected via UserRepository abstraction.
Expected coverage: 95-100%

BEHAVIORS COVERED:
- auth/valid_credentials_returns_token
- auth/invalid_password_returns_none
- auth/nonexistent_user_returns_none
- auth/failed_attempts_incremented
- auth/successful_login_resets_failures
- auth/token_contains_user_data
- auth/token_has_expiry
- auth/password_verification

STATUS: Active source of truth for authentication testing
"""

from datetime import UTC, datetime

import jwt
import pytest

from apps.backend.domain.auth_service import (
    User,
    UserRepository,
    authenticate_user,
    generate_token,
    increment_failed_attempts,
    update_last_login,
    verify_password,
)


class TestVerifyPassword:
    """
    TEST ID: AUTH_001-003
    BEHAVIOR: Password verification with SHA256 hashing
    RISK: Critical (security foundation)
    TYPE: unit
    """

    def test_verify_correct_password(self):
        """
        BEHAVIOR_ID: AUTH_020
        BEHAVIOR: BEHAVIOR_ID: AUTH_001
        """
        password = "secure_password123"
        import hashlib

        expected_hash = hashlib.sha256(password.encode()).hexdigest()

        assert verify_password(password, expected_hash) is True

    def test_verify_incorrect_password_fails(self):
        """
        BEHAVIOR_ID: AUTH_021
        BEHAVIOR: BEHAVIOR_ID: AUTH_002
        """
        password = "correct_password"
        wrong_password = "wrong_password"
        import hashlib

        correct_hash = hashlib.sha256(password.encode()).hexdigest()

        assert verify_password(wrong_password, correct_hash) is False

    def test_verify_empty_password(self):
        """
        BEHAVIOR_ID: AUTH_022
        BEHAVIOR: BEHAVIOR_ID: AUTH_003
        """
        import hashlib

        empty_hash = hashlib.sha256(b"").hexdigest()

        assert verify_password("", empty_hash) is True
        assert verify_password("not_empty", empty_hash) is False


class TestGenerateToken:
    """
    TEST ID: AUTH_004-006
    BEHAVIOR: JWT token generation
    RISK: Critical (session security)
    TYPE: unit
    """

    def test_token_contains_user_data(self):
        """
        BEHAVIOR_ID: AUTH_023
        BEHAVIOR: BEHAVIOR_ID: AUTH_004
        """
        user = User(
            id="user_123",
            email="test@example.com",
            password_hash="hash",
            business_type="retail",
            city="mumbai",
        )

        token = generate_token(user)
        decoded = jwt.decode(
            token, "demo-secret-key-that-is-at-least-32-bytes-long", algorithms=["HS256"]
        )

        assert decoded["user_id"] == "user_123"
        assert decoded["email"] == "test@example.com"
        assert decoded["business_type"] == "retail"
        assert decoded["city"] == "mumbai"

    def test_token_has_expiry(self):
        """
        BEHAVIOR_ID: AUTH_024
        BEHAVIOR: BEHAVIOR_ID: AUTH_005
        """
        user = User(
            id="user_123",
            email="test@example.com",
            password_hash="hash",
            business_type="retail",
            city="mumbai",
        )

        before = datetime.now(UTC).timestamp()
        token = generate_token(user)
        after = datetime.now(UTC).timestamp()

        decoded = jwt.decode(
            token, "demo-secret-key-that-is-at-least-32-bytes-long", algorithms=["HS256"]
        )

        # Expiry should be ~1 hour from now (3600 seconds)
        assert decoded["exp"] > before + 3500
        assert decoded["exp"] < after + 3700

    def test_different_users_get_different_tokens(self):
        """
        BEHAVIOR_ID: AUTH_025
        BEHAVIOR: BEHAVIOR_ID: AUTH_006
        """
        user1 = User(
            id="user_1",
            email="a@example.com",
            password_hash="h1",
            business_type="retail",
            city="mumbai",
        )
        user2 = User(
            id="user_2",
            email="b@example.com",
            password_hash="h2",
            business_type="food",
            city="delhi",
        )

        token1 = generate_token(user1)
        token2 = generate_token(user2)

        assert token1 != token2


class MockUserRepository(UserRepository):
    """Mock repository for testing - implements UserRepository interface."""

    def __init__(self):
        self.users = {}
        self.failed_attempts = {}
        self.last_logins = {}

    def get_by_email(self, email: str):
        return self.users.get(email)

    def update_last_login(self, user_id: str, timestamp: datetime) -> None:
        self.last_logins[user_id] = timestamp

    def increment_failed_attempts(self, email: str) -> int:
        self.failed_attempts[email] = self.failed_attempts.get(email, 0) + 1
        return self.failed_attempts[email]

    def reset_failed_attempts(self, user_id: str) -> None:
        # Find email by user_id and reset
        for email, user in self.users.items():
            if user.id == user_id:
                self.failed_attempts[email] = 0
                break

    def add_user(self, user: User):
        self.users[user.email] = user


class TestAuthenticateUser:
    """
    TEST ID: AUTH_007-014
    BEHAVIOR: Full authentication flow
    RISK: Critical (login security)
    TYPE: unit
    """

    @pytest.fixture
    def repository(self):
        """Create mock repository with test user."""
        import hashlib

        repo = MockUserRepository()
        password = "correct_password"
        password_hash = hashlib.sha256(password.encode()).hexdigest()
        user = User(
            id="user_123",
            email="test@example.com",
            password_hash=password_hash,
            business_type="retail",
            city="mumbai",
        )
        repo.add_user(user)
        return repo

    def test_valid_credentials_return_user_and_token(self, repository):
        """
        BEHAVIOR_ID: AUTH_026
        BEHAVIOR: BEHAVIOR_ID: AUTH_007
        """
        result = authenticate_user("test@example.com", "correct_password", repository)

        assert result is not None
        assert "user" in result
        assert "token" in result
        assert result["user"]["email"] == "test@example.com"
        assert result["user"]["business_type"] == "retail"

    def test_invalid_password_returns_none(self, repository):
        """
        BEHAVIOR_ID: AUTH_027
        BEHAVIOR: BEHAVIOR_ID: AUTH_008
        """
        result = authenticate_user("test@example.com", "wrong_password", repository)

        assert result is None
        assert repository.failed_attempts.get("test@example.com") == 1

    def test_nonexistent_user_returns_none(self, repository):
        """
        BEHAVIOR_ID: AUTH_028
        BEHAVIOR: BEHAVIOR_ID: AUTH_009
        """
        result = authenticate_user("unknown@example.com", "any_password", repository)

        assert result is None
        assert repository.failed_attempts.get("unknown@example.com") == 1

    def test_failed_attempts_increment_multiple_times(self, repository):
        """
        BEHAVIOR_ID: AUTH_029
        BEHAVIOR: BEHAVIOR_ID: AUTH_010
        """
        for i in range(3):
            result = authenticate_user("test@example.com", "wrong_password", repository)
            assert result is None

        assert repository.failed_attempts.get("test@example.com") == 3

    def test_successful_login_resets_failed_attempts(self, repository):
        """
        BEHAVIOR_ID: AUTH_030
        BEHAVIOR: BEHAVIOR_ID: AUTH_011
        """
        # First, fail 3 times
        for _ in range(3):
            authenticate_user("test@example.com", "wrong_password", repository)

        assert repository.failed_attempts.get("test@example.com") == 3

        # Now succeed
        result = authenticate_user("test@example.com", "correct_password", repository)

        assert result is not None
        # Failed attempts should be reset via reset_failed_attempts call
        assert repository.failed_attempts.get("test@example.com") == 0

    def test_successful_login_updates_last_login(self, repository):
        """
        BEHAVIOR_ID: AUTH_031
        BEHAVIOR: BEHAVIOR_ID: AUTH_012
        """
        before = datetime.now(UTC)

        result = authenticate_user("test@example.com", "correct_password", repository)

        after = datetime.now(UTC)
        assert result is not None

        # Check that last_login was updated
        last_login = repository.last_logins.get("user_123")
        assert last_login is not None
        assert before <= last_login <= after

    def test_inactive_user_can_still_authenticate(self, repository):
        """
        BEHAVIOR_ID: AUTH_032
        BEHAVIOR: BEHAVIOR_ID: AUTH_013
        """
        # Add inactive user
        import hashlib

        password = "password123"
        password_hash = hashlib.sha256(password.encode()).hexdigest()
        inactive_user = User(
            id="user_inactive",
            email="inactive@example.com",
            password_hash=password_hash,
            business_type="retail",
            city="mumbai",
            is_active=False,  # Inactive
        )
        repository.add_user(inactive_user)

        # Can still authenticate (active check is separate concern)
        result = authenticate_user("inactive@example.com", "password123", repository)
        assert result is not None

    def test_empty_password_fails(self, repository):
        """
        BEHAVIOR_ID: AUTH_033
        BEHAVIOR: BEHAVIOR_ID: AUTH_014
        """
        result = authenticate_user("test@example.com", "", repository)
        assert result is None

    def test_empty_email_fails(self, repository):
        """
        BEHAVIOR_ID: AUTH_034
        BEHAVIOR: BEHAVIOR_ID: AUTH_015
        """
        result = authenticate_user("", "any_password", repository)
        assert result is None


class TestUpdateLastLogin:
    """
    TEST ID: AUTH_015
    BEHAVIOR: Update last login timestamp
    """

    def test_update_last_login(self):
        """
        BEHAVIOR_ID: AUTH_035
        BEHAVIOR: BEHAVIOR_ID: AUTH_016
        """
        repo = MockUserRepository()
        before = datetime.now(UTC)

        update_last_login("user_123", repo)

        after = datetime.now(UTC)
        assert "user_123" in repo.last_logins
        assert before <= repo.last_logins["user_123"] <= after


class TestIncrementFailedAttempts:
    """
    TEST ID: AUTH_016
    BEHAVIOR: Increment failed login counter
    """

    def test_increment_failed_attempts(self):
        """
        BEHAVIOR_ID: AUTH_036
        BEHAVIOR: BEHAVIOR_ID: AUTH_017
        """
        repo = MockUserRepository()

        count1 = increment_failed_attempts("test@example.com", repo)
        assert count1 == 1

        count2 = increment_failed_attempts("test@example.com", repo)
        assert count2 == 2

        count3 = increment_failed_attempts("other@example.com", repo)
        assert count3 == 1


class TestUserDataclass:
    """
    TEST ID: AUTH_017-018
    BEHAVIOR: User data structure validation
    """

    def test_user_creation_with_defaults(self):
        """
        BEHAVIOR_ID: AUTH_037
        BEHAVIOR: BEHAVIOR_ID: AUTH_018
        """
        user = User(
            id="user_1",
            email="test@example.com",
            password_hash="hash123",
            business_type="retail",
            city="mumbai",
        )

        assert user.id == "user_1"
        assert user.email == "test@example.com"
        assert user.password_hash == "hash123"
        assert user.business_type == "retail"
        assert user.city == "mumbai"
        assert user.last_login is None
        assert user.failed_attempts == 0
        assert user.is_active is True

    def test_user_creation_with_custom_values(self):
        """
        BEHAVIOR_ID: AUTH_038
        BEHAVIOR: BEHAVIOR_ID: AUTH_019
        """
        from datetime import datetime

        now = datetime.now(UTC)

        user = User(
            id="user_1",
            email="test@example.com",
            password_hash="hash",
            business_type="food",
            city="delhi",
            last_login=now,
            failed_attempts=3,
            is_active=False,
        )

        assert user.last_login == now
        assert user.failed_attempts == 3
        assert user.is_active is False
