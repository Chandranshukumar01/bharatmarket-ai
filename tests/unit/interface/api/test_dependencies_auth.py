"""
Unit Tests: API Dependencies - Auth & Business Context

B-004 Coverage: Authentication and business context dependencies
"""

import pytest
import os
import uuid
from unittest.mock import Mock, patch
from fastapi import HTTPException, status

from apps.backend.api.dependencies import (
    get_current_user,
    get_current_business,
)


class TestGetCurrentUser:
    """Test user authentication dependency."""

    def test_get_current_user_from_state(self):
        """
        BEHAVIOR_ID: INT_API_183
        BEHAVIOR: BEHAVIOR_ID: INT_API_111
        """
        request = Mock()
        request.state = Mock()
        request.state.user_id = "user_123"
        
        user = get_current_user(request)
        
        assert user == "user_123"

    @patch.dict(os.environ, {"APP_ENV": "development", "TEST_MODE": "true"})
    def test_get_current_user_dev_test_mode_bypass(self):
        """
        BEHAVIOR_ID: INT_API_184
        BEHAVIOR: BEHAVIOR_ID: INT_API_112
        """
        request = Mock()
        request.state = Mock()
        request.state.user_id = None
        
        user = get_current_user(request)
        
        assert user == "mock_user_123"

    @patch.dict(os.environ, {"APP_ENV": "production"})
    def test_get_current_user_production_requires_auth(self):
        """
        BEHAVIOR_ID: INT_API_185
        BEHAVIOR: BEHAVIOR_ID: INT_API_113
        """
        request = Mock()
        request.state = Mock()
        request.state.user_id = None
        
        with pytest.raises(HTTPException) as exc_info:
            get_current_user(request)
        
        assert exc_info.value.status_code == status.HTTP_401_UNAUTHORIZED
        assert "Authentication required" in exc_info.value.detail

    @patch.dict(os.environ, {"APP_ENV": "staging"})
    def test_get_current_user_staging_requires_auth(self):
        """
        BEHAVIOR_ID: INT_API_186
        BEHAVIOR: BEHAVIOR_ID: INT_API_114
        """
        request = Mock()
        request.state = Mock()
        request.state.user_id = None
        
        with pytest.raises(HTTPException) as exc_info:
            get_current_user(request)
        
        assert exc_info.value.status_code == status.HTTP_401_UNAUTHORIZED

    @patch.dict(os.environ, {"APP_ENV": "development", "TEST_MODE": "false"})
    def test_get_current_user_dev_no_test_requires_auth(self):
        """
        BEHAVIOR_ID: INT_API_187
        BEHAVIOR: BEHAVIOR_ID: INT_API_115
        """
        request = Mock()
        request.state = Mock()
        request.state.user_id = None
        
        with pytest.raises(HTTPException) as exc_info:
            get_current_user(request)
        
        assert exc_info.value.status_code == status.HTTP_401_UNAUTHORIZED


class TestGetCurrentBusiness:
    """Test business context dependency."""

    def test_get_current_business_from_state(self):
        """
        BEHAVIOR_ID: INT_API_188
        BEHAVIOR: BEHAVIOR_ID: INT_API_116
        """
        test_uuid = uuid.uuid4()
        request = Mock()
        request.state = Mock()
        request.state.business_id = str(test_uuid)
        request.headers = {}
        
        business_id = get_current_business(request)
        
        assert business_id == test_uuid

    def test_get_current_business_from_header(self):
        """
        BEHAVIOR_ID: INT_API_189
        BEHAVIOR: BEHAVIOR_ID: INT_API_117
        """
        test_uuid = uuid.uuid4()
        request = Mock()
        request.state = Mock()
        request.state.business_id = None
        request.headers = {"x-business-id": str(test_uuid)}
        
        business_id = get_current_business(request)
        
        assert business_id == test_uuid

    @patch.dict(os.environ, {"APP_ENV": "development", "TEST_MODE": "true"})
    def test_get_current_business_dev_test_default(self):
        """
        BEHAVIOR_ID: INT_API_190
        BEHAVIOR: BEHAVIOR_ID: INT_API_118
        """
        request = Mock()
        request.state = Mock()
        request.state.business_id = None
        request.headers = {}
        
        business_id = get_current_business(request)
        
        assert business_id == uuid.UUID("00000000-0000-0000-0000-000000000001")

    @patch.dict(os.environ, {"APP_ENV": "production"})
    def test_get_current_business_production_requires_header(self):
        """
        BEHAVIOR_ID: INT_API_191
        BEHAVIOR: BEHAVIOR_ID: INT_API_119
        """
        request = Mock()
        request.state = Mock()
        request.state.business_id = None
        request.headers = {}
        
        with pytest.raises(HTTPException) as exc_info:
            get_current_business(request)
        
        assert exc_info.value.status_code == status.HTTP_400_BAD_REQUEST
        assert "Missing x-business-id header" in exc_info.value.detail

    def test_get_current_business_invalid_uuid_format(self):
        """
        BEHAVIOR_ID: INT_API_192
        BEHAVIOR: BEHAVIOR_ID: INT_API_120
        """
        request = Mock()
        request.state = Mock()
        request.state.business_id = None
        request.headers = {"x-business-id": "not-a-valid-uuid"}
        
        with pytest.raises(HTTPException) as exc_info:
            get_current_business(request)
        
        assert exc_info.value.status_code == status.HTTP_400_BAD_REQUEST
        assert "Invalid business ID format" in exc_info.value.detail

    def test_get_current_business_invalid_state_uuid(self):
        """
        BEHAVIOR_ID: INT_API_193
        BEHAVIOR: BEHAVIOR_ID: INT_API_121
        """
        request = Mock()
        request.state = Mock()
        request.state.business_id = "invalid-uuid"
        request.headers = {}
        
        with pytest.raises(HTTPException) as exc_info:
            get_current_business(request)
        
        assert exc_info.value.status_code == status.HTTP_400_BAD_REQUEST
