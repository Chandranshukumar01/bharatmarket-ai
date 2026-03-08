"""Demo data seeding script for BharatMarket AI.

This script creates sample businesses and campaigns for demo purposes.
Run with: python scripts/seed_demo_data.py
"""

import asyncio
import json
import os
import sys
from datetime import datetime, timedelta
from typing import Dict, List, Any

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Sample demo businesses
DEMO_BUSINESSES = [
    {
        "id": "biz_001",
        "name": "Sharma Kirana Store",
        "type": "retail",
        "city": "jaipur",
        "address": "123 Johari Bazaar, Jaipur",
        "contact": "+91-9876543210",
        "description": "Traditional neighborhood grocery serving local families for 15 years"
    },
    {
        "id": "biz_002", 
        "name": "Patel Jewellers",
        "type": "jewelry",
        "city": "jaipur",
        "address": "45 MI Road, Jaipur",
        "contact": "+91-9876543211",
        "description": "Authentic Rajasthani gold and silver jewelry specialists"
    },
    {
        "id": "biz_003",
        "name": "Ramesh Textiles",
        "type": "textiles",
        "city": "surat",
        "address": "78 Ring Road, Surat",
        "contact": "+91-9876543212",
        "description": "Premium saree and fabric wholesale retailer"
    },
    {
        "id": "biz_004",
        "name": "Modern Electronics",
        "type": "electronics",
        "city": "mumbai",
        "address": "90 Lamington Road, Mumbai",
        "contact": "+91-9876543213",
        "description": "Consumer electronics and mobile accessories store"
    },
    {
        "id": "biz_005",
        "name": "Lucknow Chikan House",
        "type": "textiles",
        "city": "lucknow",
        "address": "22 Hazratganj, Lucknow",
        "contact": "+91-9876543214",
        "description": "Authentic Lucknowi chikan embroidery specialists"
    }
]

# Sample demo campaigns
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
            "sms": "Sharma Kirana Diwali Offer! 20% OFF on all items + Free delivery above Rs.500. Visit Johari Bazaar or call 9876543210. Valid till Diwali!"
        },
        "metrics": {
            "reach": 1250,
            "engagement": 340,
            "conversions": 89,
            "roi": 2.4
        }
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
            "sms": "Patel Jewellers Akshaya Tritiya Offer! Gold @ Rs.58,500/10g + 50% OFF making charges. Visit MI Road or call 9876543211. Limited time!"
        },
        "metrics": {
            "reach": 2800,
            "engagement": 890,
            "conversions": 156,
            "roi": 3.1
        }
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
            "sms": "Ramesh Textiles Navratri Offer! Chaniya Choli Rs.999+, Silk Sarees 30% OFF, Buy 1 Get 1 on Lehengas. Visit Ring Road, Surat. Call 9876543212!"
        },
        "metrics": {
            "reach": 1850,
            "engagement": 520,
            "conversions": 134,
            "roi": 2.8
        }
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
            "sms": "Modern Electronics Republic Day Sale! iPhone 15 Rs.5000 OFF, Laptops 30% OFF, Headphones BOGO. Use code REPUBLIC10. Call 9876543213!"
        },
        "metrics": {
            "reach": 0,
            "engagement": 0,
            "conversions": 0,
            "roi": 0
        }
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
            "sms": "Lucknow Chikan House Eid Collection! Premium Kurtas 25% OFF, Custom Bridal Lehengas. Visit Hazratganj or call 9876543214. Eid Mubarak!"
        },
        "metrics": {
            "reach": 980,
            "engagement": 280,
            "conversions": 67,
            "roi": 2.1
        }
    }
]


def get_in_memory_storage_path() -> str:
    """Get path for in-memory storage file."""
    data_dir = os.path.join(os.path.dirname(__file__), "..", "data")
    os.makedirs(data_dir, exist_ok=True)
    return os.path.join(data_dir, "demo_data.json")


def load_demo_data() -> Dict[str, List[Dict]]:
    """Load existing demo data from file."""
    path = get_in_memory_storage_path()
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"businesses": [], "campaigns": []}


def save_demo_data(data: Dict[str, List[Dict]]) -> None:
    """Save demo data to file."""
    path = get_in_memory_storage_path()
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def seed_demo_data(force: bool = False) -> Dict[str, Any]:
    """Seed demo businesses and campaigns.
    
    Args:
        force: If True, overwrite existing data
        
    Returns:
        Dict with seeded counts and status
    """
    existing = load_demo_data()
    
    # Check if already seeded
    if existing["businesses"] and not force:
        return {
            "status": "already_seeded",
            "businesses_count": len(existing["businesses"]),
            "campaigns_count": len(existing["campaigns"]),
            "message": "Demo data already exists. Use force=True to re-seed."
        }
    
    # Prepare data
    data = {
        "businesses": DEMO_BUSINESSES,
        "campaigns": DEMO_CAMPAIGNS,
        "seeded_at": datetime.now().isoformat(),
        "version": "1.0"
    }
    
    # Save to file
    save_demo_data(data)
    
    return {
        "status": "success",
        "businesses_count": len(DEMO_BUSINESSES),
        "campaigns_count": len(DEMO_CAMPAIGNS),
        "message": "Demo data seeded successfully",
        "data_file": get_in_memory_storage_path()
    }


def get_demo_businesses() -> List[Dict]:
    """Get all demo businesses."""
    return load_demo_data().get("businesses", [])


def get_demo_campaigns() -> List[Dict]:
    """Get all demo campaigns."""
    return load_demo_data().get("campaigns", [])


def clear_demo_data() -> Dict[str, Any]:
    """Clear all demo data."""
    path = get_in_memory_storage_path()
    if os.path.exists(path):
        os.remove(path)
    return {
        "status": "cleared",
        "message": "Demo data cleared successfully"
    }


async def main():
    """Main entry point for CLI usage."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Seed demo data for BharatMarket AI")
    parser.add_argument("--force", action="store_true", help="Force re-seed even if data exists")
    parser.add_argument("--clear", action="store_true", help="Clear all demo data")
    parser.add_argument("--json", action="store_true", help="Output as JSON")
    
    args = parser.parse_args()
    
    if args.clear:
        result = clear_demo_data()
    else:
        result = seed_demo_data(force=args.force)
    
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"\n{'='*60}")
        print(f"Status: {result['status']}")
        print(f"{'='*60}")
        if 'businesses_count' in result:
            print(f"Businesses: {result['businesses_count']}")
            print(f"Campaigns: {result['campaigns_count']}")
        print(f"\n{result['message']}")
        if 'data_file' in result:
            print(f"\nData stored at: {result['data_file']}")
        print(f"{'='*60}\n")
    
    return result


if __name__ == "__main__":
    result = asyncio.run(main())
    sys.exit(0 if result["status"] in ["success", "already_seeded", "cleared"] else 1)
