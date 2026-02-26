"""API Versioning Strategy for BharatMarket AI.

Implements semantic versioning with backward compatibility guarantees:
- v1: Current stable API (maintained for 12 months)
- v2: Future API (when breaking changes needed)

Version Selection:
- Header: X-API-Version: 1 or 2
- URL: /api/v1/... or /api/v2/...
- Default: v1 (if not specified)

Migration Policy:
- Deprecation warnings at 6 months
- Sunset at 12 months
- 3-month grace period with 410 Gone
"""

from __future__ import annotations

from enum import Enum
from typing import Optional

from fastapi import HTTPException, Request
from pydantic import BaseModel


class APIVersion(str, Enum):
    """Supported API versions."""
    V1 = "1"
    V2 = "2"


class VersionConfig:
    """Configuration for each API version."""
    
    VERSIONS = {
        APIVersion.V1: {
            "status": "stable",
            "deprecated": False,
            "sunset_date": None,
            "docs_url": "/docs/v1",
        },
        APIVersion.V2: {
            "status": "beta",
            "deprecated": False,
            "sunset_date": None,
            "docs_url": "/docs/v2",
        },
    }


class VersionInfo(BaseModel):
    """Version information response."""
    current: str
    supported: list[str]
    latest: str
    deprecated: list[str]
    documentation: str


def get_api_version(request: Request) -> APIVersion:
    """
    Determine API version from request.
    
    Priority:
    1. X-API-Version header
    2. URL path prefix (/api/v1/, /api/v2/)
    3. Default to v1
    """
    # Check header first
    header_version = request.headers.get("x-api-version")
    if header_version:
        try:
            return APIVersion(header_version)
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid API version: {header_version}. Supported: 1, 2"
            )
    
    # Check URL path
    path = request.url.path
    if "/api/v2/" in path:
        return APIVersion.V2
    elif "/api/v1/" in path:
        return APIVersion.V1
    
    # Default to v1
    return APIVersion.V1


def check_version_status(version: APIVersion) -> Optional[dict]:
    """
    Check version status and return deprecation warning if applicable.
    
    Returns warning header content or None if version is current.
    """
    config = VersionConfig.VERSIONS.get(version)
    if not config:
        return None
    
    if config["deprecated"]:
        return {
            "warning": f"API version {version.value} is deprecated",
            "sunset_date": config["sunset_date"],
            "migration_guide": f"{config['docs_url']}/migration",
        }
    
    return None


class VersionedResponse:
    """Wrapper for versioned API responses."""
    
    @staticmethod
    def wrap_response(data: dict, version: APIVersion) -> dict:
        """Add version metadata to response."""
        return {
            "api_version": version.value,
            "data": data,
            "_links": {
                "self": f"/api/v{version.value}",
                "docs": VersionConfig.VERSIONS[version]["docs_url"],
            },
        }
