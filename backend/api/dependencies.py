import os
import uuid

from fastapi import HTTPException, Request, status


def get_current_user(request: Request) -> str:
    """Dependency to get the current authenticated user ID."""
    user_id = getattr(request.state, "user_id", None)
    if not user_id:
        # Support development bypass if configured
        if os.getenv("APP_ENV") == "development" or os.getenv("TEST_MODE") == "true":
            return "mock_user_123"
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated"
        )
    return user_id


def get_current_business(request: Request) -> uuid.UUID:
    """Dependency to get the current business context."""
    biz_id = request.headers.get("x-business-id")
    if not biz_id:
        # Default business for demo/development purposes
        return uuid.UUID("00000000-0000-0000-0000-000000000001")
    try:
        return uuid.UUID(biz_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid business ID format"
        )
