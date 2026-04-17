"""Mock Auth Router for E2E Testing.

This router provides endpoints required by StateFactory during TEST_MODE.
- /signup
- /test-create-user

Only enabled when TEST_MODE=true and MOCK_AUTH=true.
"""

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel
import os
import uuid
from typing import Dict, Any

router = APIRouter(prefix="/api/v1/auth", tags=["test-auth"])

class AuthRequest(BaseModel):
    email: str
    password: str

@router.post("/signup")
@router.post("/test-create-user")
async def mock_signup(request: AuthRequest):
    """Mock signup that returns a consistent user_123 session."""
    if os.getenv("TEST_MODE") != "true" or os.getenv("MOCK_AUTH") != "true":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Mock auth only available in TEST_MODE"
        )
    
    return {
        "id": "user_123",
        "user_id": "user_123",
        "email": request.email,
        "token": "mock_token_12345678901234567890123456789012",
        "access_token": "mock_token_12345678901234567890123456789012",
        "message": "Mock user created successfully"
    }

@router.post("/login")
async def mock_login(request: AuthRequest):
    """Mock login for completeness."""
    return await mock_signup(request)
