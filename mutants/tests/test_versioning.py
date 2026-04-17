"""Tests for API versioning strategy."""

import pytest
from unittest.mock import Mock
from fastapi import Request, HTTPException
from backend.api.versioning import (
    APIVersion,
    VersionConfig,
    get_api_version,
    check_version_status,
    VersionedResponse
)


class TestAPIVersioning:
    """Test API version selection and status."""

    def test_get_api_version_from_header(self):
        """Should prioritize X-API-Version header."""
        request = Mock(spec=Request)
        request.headers = {"x-api-version": "2"}
        request.url = Mock()
        request.url.path = "/api/v1/resource"  # URL says v1, header says v2
        
        version = get_api_version(request)
        assert version == APIVersion.V2

    def test_get_api_version_from_path_v2(self):
        """Should detect v2 from path."""
        request = Mock(spec=Request)
        request.headers = {}
        request.url = Mock()
        request.url.path = "/api/v2/campaigns"
        
        version = get_api_version(request)
        assert version == APIVersion.V2

    def test_get_api_version_from_path_v1(self):
        """Should detect v1 from path."""
        request = Mock(spec=Request)
        request.headers = {}
        request.url = Mock()
        request.url.path = "/api/v1/campaigns"
        
        version = get_api_version(request)
        assert version == APIVersion.V1

    def test_get_api_version_default_v1(self):
        """Should default to v1."""
        request = Mock(spec=Request)
        request.headers = {}
        request.url = Mock()
        request.url.path = "/health"
        
        version = get_api_version(request)
        assert version == APIVersion.V1

    def test_get_api_version_invalid_header_raises_400(self):
        """Should raise 400 for unsupported version in header."""
        request = Mock(spec=Request)
        request.headers = {"x-api-version": "99"}
        
        with pytest.raises(HTTPException) as exc:
            get_api_version(request)
        assert exc.value.status_code == 400

    def test_check_version_status_stable(self):
        """Stable version should return None (no warning)."""
        status = check_version_status(APIVersion.V1)
        assert status is None

    def test_check_version_status_deprecated(self):
        """Deprecated version should return warning details."""
        # Temporarily mock V1 as deprecated for test
        with patch.dict(VersionConfig.VERSIONS[APIVersion.V1], {"deprecated": True, "sunset_date": "2026-12-31"}):
            status = check_version_status(APIVersion.V1)
            assert status is not None
            assert "deprecated" in status["warning"]
            assert status["sunset_date"] == "2026-12-31"

    def test_wrap_response_adds_metadata(self):
        """Should wrap data with version info and links."""
        data = {"id": 123}
        wrapped = VersionedResponse.wrap_response(data, APIVersion.V1)
        
        assert wrapped["api_version"] == "1"
        assert wrapped["data"] == data
        assert "_links" in wrapped
        assert wrapped["_links"]["self"] == "/api/v1"


from unittest.mock import patch
