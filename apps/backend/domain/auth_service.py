"""
Authentication Service - BharatMarket AI

Domain logic for user authentication without framework dependencies.
"""
from datetime import datetime, timezone
from typing import Optional, Dict, Any, Tuple
import hashlib
import secrets
import jwt
from dataclasses import dataclass


@dataclass
class User:
    id: str
    email: str
    password_hash: str
    business_type: str
    city: str
    last_login: Optional[datetime] = None
    failed_attempts: int = 0
    is_active: bool = True


class UserRepository:
    """Abstract repository - to be mocked in unit tests."""

    def get_by_email(self, email: str) -> Optional[User]:
        """Fetch user by email. Returns None if not found."""
        raise NotImplementedError("Repository must be implemented")

    def update_last_login(self, user_id: str, timestamp: datetime) -> None:
        """Update user's last login timestamp."""
        raise NotImplementedError("Repository must be implemented")

    def increment_failed_attempts(self, email: str) -> int:
        """Increment failed login counter. Returns new count."""
        raise NotImplementedError("Repository must be implemented")

    def reset_failed_attempts(self, user_id: str) -> None:
        """Reset failed attempts counter on successful login."""
        raise NotImplementedError("Repository must be implemented")


def verify_password(plain_password: str, password_hash: str) -> bool:
    """
    Verify password against hash.
    In production: Use bcrypt/argon2. Here: simple hash for demo.
    """
    # Simple hash comparison (DO NOT USE IN PRODUCTION)
    hashed = hashlib.sha256(plain_password.encode()).hexdigest()
    return secrets.compare_digest(hashed, password_hash)


def generate_token(user: User) -> str:
    """Generate JWT token for authenticated user."""
    payload = {
        "user_id": user.id,
        "email": user.email,
        "business_type": user.business_type,
        "city": user.city,
        "exp": datetime.now(timezone.utc).timestamp() + 3600,  # 1 hour expiry
    }
    # In production: use proper secret key from env
    return jwt.encode(payload, "demo-secret-key-that-is-at-least-32-bytes-long", algorithm="HS256")


def authenticate_user(
    email: str,
    password: str,
    repository: UserRepository
) -> Optional[Dict[str, Any]]:
    """
    Authenticate user with email and password.

    BEHAVIOR: Valid credentials grant access with token
    BEHAVIOR: Invalid password returns None
    BEHAVIOR: Non-existent email returns None

    Args:
        email: User's email address
        password: Plain text password
        repository: User repository for data access

    Returns:
        Dict with user data and token on success, None on failure
    """
    # Fetch user from repository
    user = repository.get_by_email(email)

    # BEHAVIOR: Non-existent email returns None
    if user is None:
        repository.increment_failed_attempts(email)
        return None

    # BEHAVIOR: Invalid password returns None
    if not verify_password(password, user.password_hash):
        repository.increment_failed_attempts(email)
        return None

    # BEHAVIOR: Valid credentials grant access with token
    # Update last login timestamp
    now = datetime.now(timezone.utc)
    repository.update_last_login(user.id, now)

    # Reset failed attempts on success
    repository.reset_failed_attempts(user.id)

    # Generate token
    token = generate_token(user)

    return {
        "user": {
            "id": user.id,
            "email": user.email,
            "business_type": user.business_type,
            "city": user.city,
            "last_login": now.isoformat(),
        },
        "token": token,
    }


def update_last_login(user_id: str, repository: UserRepository) -> None:
    """
    Update last login timestamp for user.
    Called internally by authenticate_user on successful login.
    """
    now = datetime.now(timezone.utc)
    repository.update_last_login(user_id, now)


def increment_failed_attempts(email: str, repository: UserRepository) -> int:
    """
    Increment failed login attempt counter.
    Called internally by authenticate_user on failed login.
    """
    return repository.increment_failed_attempts(email)
