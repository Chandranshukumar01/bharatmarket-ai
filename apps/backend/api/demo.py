"""Demo endpoints for development and testing.

These endpoints provide:
- Demo data seeding (businesses, campaigns)
- Demo data retrieval
- Demo data clearing

WARNING: These endpoints should be disabled in production or protected.
"""

from fastapi import APIRouter, HTTPException
from typing import Dict, Any, List
import os

import json
from datetime import datetime, timedelta

# Static Demo Data (Inlined to avoid phantom dependencies on scripts/)
DEMO_BUSINESSES = [
    {
        "id": "biz_001",
        "name": "Sharma Kirana Store",
        "type": "retail",
        "city": "jaipur",
        "address": "123 Johari Bazaar, Jaipur",
        "contact": "+91-9876543210",
        "description": "Traditional neighborhood grocery serving local families for 15 years",
    },
    {
        "id": "biz_002",
        "name": "Patel Jewellers",
        "type": "jewelry",
        "city": "jaipur",
        "address": "45 MI Road, Jaipur",
        "contact": "+91-9876543211",
        "description": "Authentic Rajasthani gold and silver jewelry specialists",
    },
    {
        "id": "biz_003",
        "name": "Ramesh Textiles",
        "type": "textiles",
        "city": "surat",
        "address": "78 Ring Road, Surat",
        "contact": "+91-9876543212",
        "description": "Premium saree and fabric wholesale retailer",
    },
    {
        "id": "biz_004",
        "name": "Modern Electronics",
        "type": "electronics",
        "city": "mumbai",
        "address": "90 Lamington Road, Mumbai",
        "contact": "+91-9876543213",
        "description": "Consumer electronics and mobile accessories store",
    },
    {
        "id": "biz_005",
        "name": "Lucknow Chikan House",
        "type": "textiles",
        "city": "lucknow",
        "address": "22 Hazratganj, Lucknow",
        "contact": "+91-9876543214",
        "description": "Authentic Lucknowi chikan embroidery specialists",
    },
]

DEMO_CAMPAIGNS = [
    {
        "id": "camp_001",
        "business_id": "biz_001",
        "name": "Diwali Festive Sale 2024",
        "festival": "diwali",
        "city": "jaipur",
        "language": "hindi",
        "budget": 25000,
        "status": "active",
        "created_at": (datetime.now() - timedelta(days=7)).isoformat(),
        "templates": {
            "whatsapp": "🪔 Diwali Dhamaka Offer! 🪔\n\nशर्मा किराना स्टोर में इस दीवाली -\n✅ 20% OFF on all groceries\n✅ Free delivery above ₹500\n✅ Lucky draw worth ₹10,000\n\n📞 Order now: +91-9876543210\n📍 Visit: Johari Bazaar, Jaipur\n\n*Offer valid till Diwali* 🎉",
            "sms": "Sharma Kirana Diwali Offer! 20% OFF on all items + Free delivery above Rs.500. Visit Johari Bazaar or call 9876543210. Valid till Diwali!",
        },
        "metrics": {"reach": 1250, "engagement": 340, "conversions": 89, "roi": 2.4},
    },
    {
        "id": "camp_002",
        "business_id": "biz_002",
        "name": "Akshaya Tritiya Gold Campaign",
        "festival": "akshaya_tritiya",
        "city": "jaipur",
        "language": "hindi",
        "budget": 50000,
        "status": "completed",
        "created_at": (datetime.now() - timedelta(days=30)).isoformat(),
        "templates": {
            "whatsapp": "🙏 Akshaya Tritiya Special 🙏\n\nPatel Jewellers में -\n✨ 916 Hallmark Gold - ₹58,500/10g\n✨ Making charges: FLAT 50% OFF\n✨ Free silver coin on ₹25,000+ purchase\n\n🪙 पवित्र दिन पर पवित्र खरीदारी\n\n📞 9876543211\n📍 MI Road, Jaipur",
            "sms": "Patel Jewellers Akshaya Tritiya Offer! Gold @ Rs.58,500/10g + 50% OFF making charges. Visit MI Road or call 9876543211. Limited time!",
        },
        "metrics": {"reach": 2800, "engagement": 890, "conversions": 156, "roi": 3.1},
    },
    {
        "id": "camp_003",
        "business_id": "biz_003",
        "name": "Navratri Special Saree Collection",
        "festival": "navratri",
        "city": "surat",
        "language": "gujarati",
        "budget": 35000,
        "status": "active",
        "created_at": (datetime.now() - timedelta(days=3)).isoformat(),
        "templates": {
            "whatsapp": "🌸 નવરાત્રિ સ્પેશિયલ ઑફર 🌸\n\nરમેશ ટેક્સટાઈલ્સમાં -\n🎀 Navratri Special Chaniya Choli - ₹999 onwards\n🎀 Silk Sarees - 30% OFF\n🎀 Heavy work lehengas - Buy 1 Get 1 Free\n\n📞 Call: +91-9876543212\n📍 Ring Road, Surat\n\n*નવરાત્રિ પૂર્ણ થતાં પહેલાં આવો* 🙏",
            "sms": "Ramesh Textiles Navratri Offer! Chaniya Choli Rs.999+, Silk Sarees 30% OFF, Buy 1 Get 1 on Lehengas. Visit Ring Road, Surat. Call 9876543212!",
        },
        "metrics": {"reach": 1850, "engagement": 520, "conversions": 134, "roi": 2.8},
    },
    {
        "id": "camp_004",
        "business_id": "biz_004",
        "name": "Republic Day Electronics Sale",
        "festival": "republic_day",
        "city": "mumbai",
        "language": "english",
        "budget": 40000,
        "status": "scheduled",
        "created_at": (datetime.now() - timedelta(days=1)).isoformat(),
        "templates": {
            "whatsapp": "🇮🇳 Republic Day Sale 🇮🇳\n\nModern Electronics -\n📱 iPhone 15 - ₹5,000 OFF\n💻 Laptops - Up to 30% OFF\n🎧 Headphones - Buy 1 Get 1\n📺 Smart TVs - Free Installation\n\n🎆 Extra 10% OFF with code: REPUBLIC10\n\n📞 9876543213\n📍 Lamington Road, Mumbai",
            "sms": "Modern Electronics Republic Day Sale! iPhone 15 Rs.5000 OFF, Laptops 30% OFF, Headphones BOGO. Use code REPUBLIC10. Call 9876543213!",
        },
        "metrics": {"reach": 0, "engagement": 0, "conversions": 0, "roi": 0},
    },
    {
        "id": "camp_005",
        "business_id": "biz_005",
        "name": "Eid Chikan Collection Launch",
        "festival": "eid",
        "city": "lucknow",
        "language": "hindi",
        "budget": 30000,
        "status": "active",
        "created_at": (datetime.now() - timedelta(days=5)).isoformat(),
        "templates": {
            "whatsapp": "🌙 ईद मुबारक 🌙\n\nलखनऊ चिकन हाउस प्रस्तुत करता है -\n🧵 Exclusive Eid Chikan Collection\n🧵 Premium Kurtas - 25% OFF\n🧵 Bridal Lehengas - Custom Orders Open\n\n✨ पारंपरिक लखनवी चिकन कढ़ाई\n✨ 100% Pure Cotton & Silk\n\n📞 9876543214\n📍 Hazratganj, Lucknow",
            "sms": "Lucknow Chikan House Eid Collection! Premium Kurtas 25% OFF, Custom Bridal Lehengas. Visit Hazratganj or call 9876543214. Eid Mubarak!",
        },
        "metrics": {"reach": 980, "engagement": 280, "conversions": 67, "roi": 2.1},
    },
]


def get_demo_storage_path() -> str:
    """Get path for demo data storage inside apps/backend/data."""
    base_dir = os.path.dirname(os.path.dirname(__file__))
    data_dir = os.path.join(base_dir, "data")
    os.makedirs(data_dir, exist_ok=True)
    return os.path.join(data_dir, "demo_data.json")


def load_demo_data() -> Dict[str, List[Dict]]:
    path = get_demo_storage_path()
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"businesses": [], "campaigns": []}


def save_demo_data(data: Dict[str, List[Dict]]) -> None:
    path = get_demo_storage_path()
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def seed_demo_data(force: bool = False) -> Dict[str, Any]:
    existing = load_demo_data()
    if existing.get("businesses") and not force:
        return {
            "status": "already_seeded",
            "businesses_count": len(existing["businesses"]),
            "campaigns_count": len(existing["campaigns"]),
            "message": "Demo data already exists.",
        }
    data = {
        "businesses": DEMO_BUSINESSES,
        "campaigns": DEMO_CAMPAIGNS,
        "seeded_at": datetime.now().isoformat(),
    }
    save_demo_data(data)
    return {
        "status": "success",
        "businesses_count": len(DEMO_BUSINESSES),
        "campaigns_count": len(DEMO_CAMPAIGNS),
        "message": "Demo data seeded successfully",
    }


def get_demo_businesses() -> List[Dict]:
    return load_demo_data().get("businesses", [])


def get_demo_campaigns() -> List[Dict]:
    return load_demo_data().get("campaigns", [])


def clear_demo_data() -> Dict[str, Any]:
    path = get_demo_storage_path()
    if os.path.exists(path):
        os.remove(path)
    return {"status": "cleared", "message": "Demo data cleared successfully"}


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
            detail="Demo endpoints are only available in development mode",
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
    avg_roi = (
        sum(c.get("metrics", {}).get("roi", 0) for c in campaigns) / len(campaigns)
        if campaigns
        else 0
    )

    return {
        "stats": {
            "total_businesses": len(businesses),
            "total_campaigns": len(campaigns),
            "active_campaigns": active_campaigns,
            "total_reach": total_reach,
            "avg_roi": round(avg_roi, 2),
            "cities": ["jaipur", "surat", "mumbai", "lucknow"],
        },
        "businesses": businesses,
        "recent_campaigns": sorted(
            campaigns, key=lambda x: x.get("created_at", ""), reverse=True
        )[:5],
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
            detail="Demo endpoints are only available in development mode",
        )

    result = clear_demo_data()
    return result


@router.get("/health")
async def demo_health():
    """Health check for demo endpoints."""
    return {
        "status": "ok",
        "mode": "development" if is_development() else "production",
        "features": ["seed", "businesses", "campaigns", "dashboard", "clear"],
    }
