"""Demo endpoints for development and testing.

These endpoints provide:
- Demo data seeding (businesses, campaigns)
- Demo data retrieval
- Demo data clearing

WARNING: These endpoints should be disabled in production or protected.
"""

from fastapi import APIRouter, HTTPException, Depends
from typing import Dict, Any, List
import os

# Import seed functions
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
from scripts.seed_demo_data import (
    seed_demo_data,
    get_demo_businesses,
    get_demo_campaigns,
    clear_demo_data,
    DEMO_BUSINESSES,
    DEMO_CAMPAIGNS
)

router = APIRouter(tags=["Demo"])


def is_development():
    """Check if running in development mode."""
    return os.getenv("APP_ENV", "development").lower() == "development"


@router.post("/seed", response_model=Dict[str, Any])
async def seed_demo_endpoint(force: bool = False):
    """Seed demo data (businesses and campaigns).
    
    Creates:
    - 5 sample businesses across different cities
    - 5 sample campaigns for different festivals
    
    Args:
        force: If True, overwrite existing demo data
        
    Returns:
        Status with counts of seeded businesses and campaigns
    """
    # Development-only protection
    if not is_development():
        raise HTTPException(
            status_code=403,
            detail="Demo endpoints are only available in development mode"
        )
    
    result = seed_demo_data(force=force)
    return result


@router.get("/businesses", response_model=List[Dict[str, Any]])
async def get_demo_businesses_endpoint():
    """Get all demo businesses.
    
    Returns:
        List of 5+ sample businesses with details
    """
    businesses = get_demo_businesses()
    
    # If no data seeded yet, return static demo data
    if not businesses:
        return DEMO_BUSINESSES
    
    return businesses


@router.get("/campaigns", response_model=List[Dict[str, Any]])
async def get_demo_campaigns_endpoint():
    """Get all demo campaigns.
    
    Returns:
        List of sample campaigns with templates and metrics
    """
    campaigns = get_demo_campaigns()
    
    # If no data seeded yet, return static demo data
    if not campaigns:
        return DEMO_CAMPAIGNS
    
    return campaigns


@router.get("/dashboard", response_model=Dict[str, Any])
async def get_demo_dashboard():
    """Get demo data formatted for dashboard display.
    
    Returns:
        Dashboard-ready data with stats, businesses, and campaigns
    """
    businesses = get_demo_businesses() or DEMO_BUSINESSES
    campaigns = get_demo_campaigns() or DEMO_CAMPAIGNS
    
    # Calculate stats
    active_campaigns = sum(1 for c in campaigns if c.get("status") == "active")
    total_reach = sum(c.get("metrics", {}).get("reach", 0) for c in campaigns)
    avg_roi = sum(c.get("metrics", {}).get("roi", 0) for c in campaigns) / len(campaigns) if campaigns else 0
    
    return {
        "stats": {
            "total_businesses": len(businesses),
            "total_campaigns": len(campaigns),
            "active_campaigns": active_campaigns,
            "total_reach": total_reach,
            "avg_roi": round(avg_roi, 2),
            "cities": ["jaipur", "surat", "mumbai", "lucknow"]
        },
        "businesses": businesses,
        "recent_campaigns": sorted(
            campaigns,
            key=lambda x: x.get("created_at", ""),
            reverse=True
        )[:5]
    }


@router.delete("/clear", response_model=Dict[str, Any])
async def clear_demo_endpoint():
    """Clear all demo data.
    
    Returns:
        Status of clear operation
    """
    if not is_development():
        raise HTTPException(
            status_code=403,
            detail="Demo endpoints are only available in development mode"
        )
    
    result = clear_demo_data()
    return result


@router.get("/health")
async def demo_health():
    """Health check for demo endpoints."""
    return {
        "status": "ok",
        "mode": "development" if is_development() else "production",
        "features": ["seed", "businesses", "campaigns", "dashboard", "clear"]
    }
