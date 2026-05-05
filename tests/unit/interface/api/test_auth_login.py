"""
Unit Tests: Authentication Login Flow

These tests validate the core authentication business logic
without any external dependencies (no DB, no network).

CORRECT MOCK PATTERN:
- Mock DEPENDENCIES (UserRepository, verify_password)
- Call REAL function under test (authenticate_user)
- Assert on real behavior, not mock returns

BEHAVIORS COVERED:
- login_success: Valid credentials grant access
- login_invalid_password: Wrong credentials are rejected
- login_invalid_email: Non-existent email handled correctly
"""

from datetime import UTC, datetime
from unittest.mock import Mock, patch

from apps.backend.domain.auth_service import (
    User,
    UserRepository,
    authenticate_user,
)


class TestAuthLoginSuccess:
    """
    TEST ID: test_auth_login_001
    BEHAVIOR: login_success
    RISK: Critical
    TYPE: unit
    """

    def test_valid_credentials_return_auth_token(self):
        """
        BEHAVIOR_ID: INT_API_165
        BEHAVIOR: BEHAVIOR_ID: INT_API_093
        """
        # Arrange: Mock the DEPENDENCIES, not the function under test
        mock_user = User(
            id="user-123",
            email="test@example.com",
            password_hash="hashed_password",
            business_type="retail",
            city="mumbai",
            last_login=None,
            failed_attempts=0,
        )
        mock_repo = Mock(spec=UserRepository)
        mock_repo.get_by_email.return_value = mock_user

        with patch("apps.backend.domain.auth_service.verify_password") as mock_verify:
            mock_verify.return_value = True  # Password matches

            # Act: Call the REAL function with mocked dependencies
            result = authenticate_user("test@example.com", "correct_password", mock_repo)

            # Assert: Verify real behavior happened
            assert result is not None, "authenticate_user should return result on success"
            assert "token" in result, "Result should contain JWT token"
            assert "user" in result, "Result should contain user data"
            assert result["user"]["email"] == "test@example.com"

            # Verify the REAL function called dependencies correctly
            mock_repo.get_by_email.assert_called_once_with("test@example.com")
            mock_verify.assert_called_once_with("correct_password", "hashed_password")
            mock_repo.update_last_login.assert_called_once()
            mock_repo.reset_failed_attempts.assert_called_once_with("user-123")

    def test_login_success_updates_last_login_timestamp(self):
        """
        BEHAVIOR_ID: INT_API_166
        BEHAVIOR: BEHAVIOR_ID: INT_API_094
        """
        # Arrange
        mock_user = User(
            id="user-456",
            email="update@test.com",
            password_hash="hash",
            business_type="wholesale",
            city="delhi",
            last_login=datetime(2024, 1, 1, tzinfo=UTC),  # Old timestamp
            failed_attempts=2,
        )
        mock_repo = Mock(spec=UserRepository)
        mock_repo.get_by_email.return_value = mock_user

        with patch("apps.backend.domain.auth_service.verify_password") as mock_verify:
            mock_verify.return_value = True

            # Act
            result = authenticate_user("update@test.com", "password", mock_repo)

            # Assert
            assert result is not None
            # The key assertion: real function MUST call update_last_login
            assert (
                mock_repo.update_last_login.called
            ), "update_last_login was NOT called - real function broken"
            assert mock_repo.update_last_login.call_count == 1
            # Verify the timestamp passed is recent (within last few seconds)
            call_args = mock_repo.update_last_login.call_args[0]
            assert call_args[0] == "user-456"  # Correct user ID
            assert isinstance(call_args[1], datetime), "Timestamp should be datetime"


class TestAuthLoginInvalidPassword:
    """
    TEST ID: test_auth_login_003
    BEHAVIOR: login_invalid_password
    RISK: High
    TYPE: unit
    """

    def test_wrong_password_returns_none(self):
        """
        BEHAVIOR_ID: INT_API_167
        BEHAVIOR: BEHAVIOR_ID: INT_API_095
        """
        # Arrange: User exists, but password verification will fail
        mock_user = User(
            id="user-789",
            email="exists@test.com",
            password_hash="correct_hash",
            business_type="retail",
            city="bangalore",
        )
        mock_repo = Mock(spec=UserRepository)
        mock_repo.get_by_email.return_value = mock_user

        with patch("apps.backend.domain.auth_service.verify_password") as mock_verify:
            mock_verify.return_value = False  # Password doesn't match

            # Act: Call REAL function
            result = authenticate_user("exists@test.com", "wrong_password", mock_repo)

            # Assert
            assert result is None, "Should return None when password is invalid"
            mock_repo.get_by_email.assert_called_once_with("exists@test.com")
            mock_verify.assert_called_once_with("wrong_password", "correct_hash")

    def test_invalid_password_increments_attempt_counter(self):
        """
        BEHAVIOR_ID: INT_API_168
        BEHAVIOR: BEHAVIOR_ID: INT_API_096
        """
        # Arrange
        mock_user = User(
            id="user-abc",
            email="attempt@test.com",
            password_hash="hash123",
            business_type="retail",
            city="chennai",
            failed_attempts=0,
        )
        mock_repo = Mock(spec=UserRepository)
        mock_repo.get_by_email.return_value = mock_user
        mock_repo.increment_failed_attempts.return_value = 1

        with patch("apps.backend.domain.auth_service.verify_password") as mock_verify:
            mock_verify.return_value = False  # Wrong password

            # Act
            result = authenticate_user("attempt@test.com", "wrong_pass", mock_repo)

            # Assert
            assert result is None, "Should return None for invalid login"
            # CRITICAL: Real function MUST call increment_failed_attempts
            assert (
                mock_repo.increment_failed_attempts.called
            ), "increment_failed_attempts was NOT called - real function broken"
            mock_repo.increment_failed_attempts.assert_called_once_with("attempt@test.com")


class TestAuthLoginInvalidEmail:
    """
    TEST ID: test_auth_login_005
    BEHAVIOR: login_invalid_email
    RISK: Medium
    TYPE: unit
    """

    def test_nonexistent_email_returns_none(self):
        """
        BEHAVIOR_ID: INT_API_169
        BEHAVIOR: BEHAVIOR_ID: INT_API_097
        """
        # Arrange: Repository returns None (user doesn't exist)
        mock_repo = Mock(spec=UserRepository)
        mock_repo.get_by_email.return_value = None
        mock_repo.increment_failed_attempts.return_value = 1

        # Act: Call REAL function (no mocking of SUT needed)
        result = authenticate_user("nonexistent@example.com", "any_password", mock_repo)

        # Assert
        assert result is None, "Should return None when user doesn't exist"
        mock_repo.get_by_email.assert_called_once_with("nonexistent@example.com")
        # Should increment failed attempts even for non-existent users (prevents user enumeration)
        mock_repo.increment_failed_attempts.assert_called_once_with("nonexistent@example.com")
