"""Admin API endpoints for usage monitoring and system management."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Header
from typing import Optional
import hmac

from backend.api.middleware.consolidated.usage_tracker import usage_tracker
from backend.core.config.settings import get_settings
from backend.core.common.lazy_loader import loader

router = APIRouter(prefix="/admin", tags=["admin"])


def verify_admin(x_api_key: Optional[str] = Header(None)) -> bool:
    """Verify admin API key securely."""
    settings = get_settings()
    
    if not x_api_key:
        raise HTTPException(status_code=401, detail="Admin API key required")
        
    admin_key = settings.admin_api_key
    if not admin_key:
        # Security failsafe: if no key is configured, reject all access
        raise HTTPException(status_code=403, detail="Admin access disabled (API key not configured)")
        
    auth_success = hmac.compare_digest(
        x_api_key.encode("utf-8"), 
        admin_key.encode("utf-8")
    )
    
    if not auth_success:
        raise HTTPException(status_code=403, detail="Invalid Admin API key")
        
    return True


@router.get("/usage")
async def get_usage_report(admin: bool = Depends(verify_admin)):
    """
    Real-time usage and cost report.

    Shows:
    - Daily API costs
    - Endpoint usage statistics
    - Quota consumption
    - Performance recommendations
    """
    report = usage_tracker.get_report()
    return report


@router.get("/services")
async def get_service_status(admin: bool = Depends(verify_admin)):
    """
    Status of lazy-loaded services.

    Shows which services are initialized and available.
    """
    return {
        "lazy_services": loader.health(),
        "registered_services": list(loader._factories.keys()),
        "initialized_services": list(loader._initialized),
    }


@router.post("/services/{service_name}/reset")
async def reset_service(service_name: str, admin: bool = Depends(verify_admin)):
    """
    Force re-initialization of a lazy-loaded service.

    Useful for recovering from transient failures.
    """
    if service_name not in loader._factories:
        raise HTTPException(
            status_code=404, detail=f"Service {service_name} not registered"
        )

    loader.reset(service_name)
    return {
        "message": f"Service {service_name} marked for re-initialization",
        "status": "pending",
        "next_access": "will trigger initialization",
    }


@router.get("/health/detailed")
async def detailed_health_check(admin: bool = Depends(verify_admin)):
    """
    Detailed health check with all service states.
    """
    from backend.api.main import _check_redis, _check_neo4j, _check_postgres

    redis_status = _check_redis()
    neo4j_status = _check_neo4j()
    postgres_status = await _check_postgres()

    return {
        "timestamp": __import__("datetime").datetime.now().isoformat(),
        "core_dependencies": {
            "postgres": postgres_status,
            "redis": redis_status,
            "neo4j": neo4j_status,
        },
        "lazy_services": loader.health(),
        "usage_today": usage_tracker.get_report()["total_cost_usd"],
    }
