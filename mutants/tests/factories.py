"""Test data factories - reduce fragile raw dicts with typed dataclasses.

Uses: @deep-thinker, @senior-backend-dev, @test-runner-validator
"""

from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional


@dataclass
class SearchResult:
    """Factory for semantic search results."""

    text: str = "Diwali celebrations in Mumbai"
    score: float = 0.95
    metadata: Dict[str, Any] = field(
        default_factory=lambda: {
            "city": "mumbai",
            "festival": "diwali",
            "type": "festival",
        }
    )
    distance: Optional[float] = 0.05

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for compatibility with existing code."""
        return {
            "text": self.text,
            "score": self.score,
            "metadata": self.metadata,
            "distance": self.distance,
        }


@dataclass
class VectorDocument:
    """Factory for vector documents."""

    id: str = "doc_001"
    text: str = "Diwali festival celebration in Mumbai"
    metadata: Dict[str, Any] = field(
        default_factory=lambda: {
            "city": "mumbai",
            "festival": "diwali",
            "type": "festival",
        }
    )
    embedding: Optional[List[float]] = None

    def __post_init__(self):
        if self.embedding is None:
            # 768-dim Gemini embedding mock
            self.embedding = [0.1] * 768

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "text": self.text,
            "metadata": self.metadata,
            "embedding": self.embedding,
        }


@dataclass
class CampaignData:
    """Factory for campaign generation requests."""

    city: str = "mumbai"
    festival: str = "diwali"
    business_type: str = "jewelry"
    budget: float = 50000
    language: str = "hindi"
    tone: str = "balanced"
    channels: List[str] = field(default_factory=lambda: ["whatsapp", "sms"])

    def to_dict(self) -> Dict[str, Any]:
        return {
            "city": self.city,
            "festival": self.festival,
            "business_type": self.business_type,
            "budget": self.budget,
            "language": self.language,
            "tone": self.tone,
            "channels": self.channels,
        }


@dataclass
class CampaignResult:
    """Factory for campaign generation results."""

    headlines: List[str] = field(
        default_factory=lambda: [
            "Celebrate Diwali with Exquisite Jewelry",
            "Light Up Your Diwali with Our Special Collection",
        ]
    )
    ad_copy: str = (
        "This Diwali, adorn yourself with our exclusive jewelry collection..."
    )
    call_to_action: str = "Visit our store today!"
    cultural_elements: List[str] = field(
        default_factory=lambda: [
            "traditional_diya",
            "rangoli_patterns",
            "family_gathering",
        ]
    )
    target_audience: str = "women aged 25-45 in Mumbai"
    key_messaging: str = "Tradition meets elegance"
    expected_roi: float = 2.5
    cultural_score: float = 0.92

    def to_dict(self) -> Dict[str, Any]:
        return {
            "headlines": self.headlines,
            "ad_copy": self.ad_copy,
            "call_to_action": self.call_to_action,
            "cultural_elements": self.cultural_elements,
            "target_audience": self.target_audience,
            "key_messaging": self.key_messaging,
            "expected_roi": self.expected_roi,
            "cultural_score": self.cultural_score,
        }


@dataclass
class ContentBlock:
    """Factory for multi-modal content blocks."""

    text: Optional[str] = None
    whatsapp: Optional[str] = None
    sms: Optional[str] = None
    voice_script: Optional[str] = None
    email_subject: Optional[str] = None
    email_body: Optional[str] = None
    social_caption: Optional[str] = None

    def __post_init__(self):
        if self.text is None:
            self.text = "Mock campaign text"
        if self.whatsapp is None:
            self.whatsapp = "Mock WhatsApp version"
        if self.sms is None:
            self.sms = "Mock SMS version"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "text": self.text,
            "whatsapp": self.whatsapp,
            "sms": self.sms,
            "voice_script": self.voice_script,
            "email_subject": self.email_subject,
            "email_body": self.email_body,
            "social_caption": self.social_caption,
        }


@dataclass
class GraphContext:
    """Factory for Neo4j graph context results."""

    city: str = "mumbai"
    festival: str = "diwali"
    avg_uplift_percent: float = 25.0
    demand_multiplier: float = 1.5
    key_products: List[str] = field(
        default_factory=lambda: ["jewelry", "electronics", "sweets"]
    )
    peak_window: str = "2 weeks before festival"
    messaging_angle: str = "Celebrate with tradition and elegance"
    summary: str = "High demand expected for jewelry during Diwali"
    is_simulated: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "city": self.city,
            "festival": self.festival,
            "avg_uplift_percent": self.avg_uplift_percent,
            "demand_multiplier": self.demand_multiplier,
            "key_products": self.key_products,
            "peak_window": self.peak_window,
            "messaging_angle": self.messaging_angle,
            "summary": self.summary,
            "is_simulated": self.is_simulated,
        }


@dataclass
class ForecastData:
    """Factory for time series forecast results."""

    dates: List[str] = field(
        default_factory=lambda: [
            "2026-01-01",
            "2026-01-02",
            "2026-01-03",
            "2026-01-04",
            "2026-01-05",
            "2026-01-06",
            "2026-01-07",
        ]
    )
    values: List[float] = field(
        default_factory=lambda: [100.0, 110.0, 105.0, 120.0, 115.0, 130.0, 125.0]
    )
    lower_bound: List[float] = field(
        default_factory=lambda: [90.0, 100.0, 95.0, 110.0, 105.0, 120.0, 115.0]
    )
    upper_bound: List[float] = field(
        default_factory=lambda: [110.0, 120.0, 115.0, 130.0, 125.0, 140.0, 135.0]
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "dates": self.dates,
            "values": self.values,
            "lower_bound": self.lower_bound,
            "upper_bound": self.upper_bound,
        }


@dataclass
class CityConfig:
    """Factory for city configuration data."""

    name: str = "mumbai"
    state: str = "maharashtra"
    region: str = "west"
    tier: int = 1
    primary_language: str = "marathi"
    key_festivals: List[str] = field(
        default_factory=lambda: ["diwali", "ganesh_chaturthi", "navratri"]
    )
    key_sectors: List[str] = field(
        default_factory=lambda: ["finance", "entertainment", "textiles"]
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "state": self.state,
            "region": self.region,
            "tier": self.tier,
            "primary_language": self.primary_language,
            "key_festivals": self.key_festivals,
            "key_sectors": self.key_sectors,
        }


@dataclass
class ValidationResult:
    """Factory for campaign validation results."""

    is_valid: bool = True
    cultural_score: float = 0.92
    checks_passed: List[str] = field(
        default_factory=lambda: [
            "language_appropriate",
            "festival_relevance",
            "cultural_sensitivity",
        ]
    )
    warnings: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "is_valid": self.is_valid,
            "cultural_score": self.cultural_score,
            "checks_passed": self.checks_passed,
            "warnings": self.warnings,
            "errors": self.errors,
        }


# Helper functions for common test scenarios
def make_search_results(
    count: int = 3, city: str = "mumbai", festival: str = "diwali"
) -> List[Dict[str, Any]]:
    """Generate multiple search results."""
    results = []
    for i in range(count):
        score = 0.95 - (i * 0.05)
        result = SearchResult(
            text=f"{festival.title()} celebration in {city.title()} - result {i+1}",
            score=max(score, 0.5),
            metadata={"city": city, "festival": festival, "index": i},
        )
        results.append(result.to_dict())
    return results


def make_campaign_batch(
    cities: List[str], festival: str = "diwali"
) -> List[CampaignData]:
    """Generate campaign data for multiple cities."""
    campaigns = []
    for city in cities:
        campaigns.append(CampaignData(city=city, festival=festival))
    return campaigns


def make_vector_documents(count: int = 5) -> List[Dict[str, Any]]:
    """Generate multiple vector documents."""
    docs = []
    festivals = ["diwali", "holi", "navratri", "ganesh_chaturthi", "dussehra"]
    cities = ["mumbai", "delhi", "jaipur", "chennai", "kolkata"]

    for i in range(min(count, len(festivals))):
        doc = VectorDocument(
            id=f"doc_{i+1:03d}",
            text=f"{festivals[i].title()} festival in {cities[i].title()}",
            metadata={"city": cities[i], "festival": festivals[i], "type": "festival"},
        )
        docs.append(doc.to_dict())
    return docs
