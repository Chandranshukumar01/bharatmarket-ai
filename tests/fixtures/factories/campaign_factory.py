"""Campaign factory for easy test data creation.

Provides simple, readable test data factories following @testing-strategist patterns.
Usage:
    def test_campaign(campaign_factory):
        campaign = campaign_factory.create(city="jaipur", budget=100000)
        response = client.post("/api/v1/campaigns/generate", json=campaign)
"""
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
from datetime import datetime


@dataclass
class CampaignData:
    """Test data for campaign generation requests."""
    city: str = "jaipur"
    business_type: str = "jewelry"
    festival: str = "diwali"
    budget: float = 50000
    languages: List[str] = field(default_factory=lambda: ["hindi"])
    channels: List[str] = field(default_factory=lambda: ["whatsapp"])
    tone: str = "traditional"
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "city": self.city,
            "business_type": self.business_type,
            "festival": self.festival,
            "budget": self.budget,
            "languages": self.languages,
            "channels": self.channels,
            "tone": self.tone,
        }
    
    def with_budget(self, budget: float) -> "CampaignData":
        """Fluent API for changing budget."""
        return CampaignData(
            city=self.city,
            business_type=self.business_type,
            festival=self.festival,
            budget=budget,
            languages=self.languages,
            channels=self.channels,
            tone=self.tone,
        )
    
    def for_city(self, city: str) -> "CampaignData":
        """Fluent API for changing city."""
        return CampaignData(
            city=city,
            business_type=self.business_type,
            festival=self.festival,
            budget=self.budget,
            languages=self.languages,
            channels=self.channels,
            tone=self.tone,
        )


class CampaignFactory:
    """Factory for creating campaign test data.
    
    Reduces test boilerplate and makes tests more readable.
    """
    
    @staticmethod
    def create(
        city: str = "jaipur",
        business_type: str = "jewelry",
        festival: str = "diwali",
        budget: float = 50000,
        languages: Optional[List[str]] = None,
        channels: Optional[List[str]] = None,
        tone: str = "traditional",
    ) -> Dict[str, Any]:
        """Create a campaign request dict with sensible defaults."""
        return {
            "city": city,
            "business_type": business_type,
            "festival": festival,
            "budget": budget,
            "languages": languages or ["hindi"],
            "channels": channels or ["whatsapp"],
            "tone": tone,
        }
    
    @staticmethod
    def jaipur_retail(festival: str = "diwali", budget: float = 50000) -> Dict[str, Any]:
        """Pre-configured for Jaipur retail scenario."""
        return CampaignFactory.create(
            city="jaipur",
            business_type="retail",
            festival=festival,
            budget=budget,
        )
    
    @staticmethod
    def mumbai_food(festival: str = "ganesh_chaturthi", budget: float = 75000) -> Dict[str, Any]:
        """Pre-configured for Mumbai food business scenario."""
        return CampaignFactory.create(
            city="mumbai",
            business_type="food",
            festival=festival,
            budget=budget,
            languages=["hindi", "marathi"],
        )
    
    @staticmethod
    def delhi_electronics(festival: str = "diwali", budget: float = 100000) -> Dict[str, Any]:
        """Pre-configured for Delhi electronics scenario."""
        return CampaignFactory.create(
            city="delhi",
            business_type="electronics",
            festival=festival,
            budget=budget,
            languages=["hindi", "english"],
            channels=["whatsapp", "sms", "email"],
        )


# Backward compatibility - expose as functions too
def make_campaign(
    city: str = "jaipur",
    business_type: str = "jewelry",
    festival: str = "diwali",
    budget: float = 50000,
) -> Dict[str, Any]:
    """Simple function to create campaign test data."""
    return CampaignFactory.create(city, business_type, festival, budget)


def make_invalid_campaign() -> Dict[str, Any]:
    """Create an invalid campaign for negative testing."""
    return {
        "city": "invalid-city-xyz",
        "business_type": "unknown",
        "festival": "invalid",
        "budget": -1000,
        "languages": [],
    }
