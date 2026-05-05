"""Competitive Intelligence & Dynamic Pricing Engine.

Monitors competitor activities, analyzes market trends, and adjusts
pricing dynamically based on competitive landscape.

Day 16: Competitive Moat - Market awareness and dynamic pricing.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Set, Callable, Protocol
from urllib.parse import urlparse

logger = logging.getLogger(__name__)

try:
    from bs4 import BeautifulSoup
except ImportError:
    BeautifulSoup = None  # type: ignore
    logger.warning("BeautifulSoup not installed - web scraping features disabled")


@dataclass
class CompetitiveIntelligenceConfig:
    """Configuration for competitive intelligence - enables DI for testing."""

    # Competitor definitions
    default_competitors: List[Dict[str, Any]] = field(
        default_factory=lambda: [
            {
                "name": "HubSpotIndia",
                "url": "https://hubspot.com/pricing",
                "services": ["crm", "marketing_automation"],
                "monitor_pricing": True,
                "threat_level": "MEDIUM",
                "differentiator": "40x cheaper, India-specific cultural targeting",
                "weaknesses": [
                    "Expensive (₹66K/month)",
                    "Generic (not India-specific)",
                ],
                "active": True,
            },
            {
                "name": "Jasper",
                "url": "https://jasper.ai/pricing",
                "services": ["ai_copywriting"],
                "monitor_pricing": True,
                "threat_level": "LOW",
                "differentiator": "End-to-end campaign generation vs just copywriting",
                "weaknesses": ["Only content", "No campaigns", "No forecasting"],
                "active": True,
            },
        ]
    )

    # HTTP client settings
    http_timeout: float = 10.0
    max_response_bytes: int = 2 * 1024 * 1024  # 2 MB
    user_agent: str = "BharatMarket-Research-Bot/1.0 (Research purposes)"

    # Monitoring settings
    scan_interval_seconds: int = 86400  # 24 hours
    price_history_days: int = 30

    # Slack settings
    slack_webhook_url: Optional[str] = None

    # Test mode - disables real HTTP calls
    test_mode: bool = False

    # Injected dependencies (for testing)
    http_client_factory: Optional[Callable[[], Any]] = None
    settings_provider: Optional[Callable[[], Any]] = None


@dataclass
class CompetitorPricePoint:
    """A single price observation from a competitor."""

    competitor: str
    service: str  # campaign_generation, forecasting, analytics
    price: float
    currency: str
    unit: str  # per_campaign, per_month, per_request
    timestamp: datetime
    source_url: str


@dataclass
class MarketTrend:
    """Detected market trend."""

    trend_type: str  # price_change, new_service, promotion
    description: str = ""  # Human-readable description
    competitor: str = ""  # Which competitor this trend relates to
    direction: str = ""  # up, down, stable
    magnitude: float = 0.0  # Percentage change
    affected_services: List[str] = None
    confidence: float = 0.0
    detected_at: datetime = None

    def __post_init__(self):
        if self.affected_services is None:
            self.affected_services = []
        if self.detected_at is None:
            self.detected_at = datetime.now()


class HttpClientProtocol(Protocol):
    """Protocol for HTTP client - enables injection of real or fake clients."""

    async def get(
        self, url: str, headers: Optional[Dict] = None, timeout: Optional[float] = None
    ) -> Any: ...

    async def post(
        self, url: str, json: Optional[Dict] = None, headers: Optional[Dict] = None
    ) -> Any: ...


class CompetitiveMonitor:
    """
    Monitor competitor activities and market trends.

    Features:
    - Price tracking across competitors
    - Market trend detection
    - Alert system for significant changes
    - Historical price analysis

    2026 REFACTOR: Now supports Dependency Injection for testability.
    """

    def __init__(self, config: Optional[CompetitiveIntelligenceConfig] = None):
        self.config = config or CompetitiveIntelligenceConfig()

        self.competitors: List[Dict[str, Any]] = []
        self.price_history: Dict[str, List[CompetitorPricePoint]] = {}
        self.market_trends: List[MarketTrend] = []
        self.running = False
        self._task: Optional[asyncio.Task] = None

        # Use Set for type-safe competitor deduplication
        self._monitored_domains: Set[str] = set()

        # Load competitors from config
        self._load_competitors()

        # HTTP client (injected or created)
        self._http_client: Optional[HttpClientProtocol] = None

    def _get_http_client(self) -> HttpClientProtocol:
        """Get or create HTTP client with DI support."""
        if self._http_client is None:
            if self.config.http_client_factory:
                self._http_client = self.config.http_client_factory()
            else:
                # Default real client
                import httpx

                self._http_client = httpx.AsyncClient(timeout=self.config.http_timeout)
        return self._http_client

    def _get_settings(self) -> Any:
        """Get settings with DI support."""
        if self.config.settings_provider:
            return self.config.settings_provider()
        from backend.core.config.settings import get_settings

        return get_settings()

    def set_http_client(self, client: HttpClientProtocol) -> None:
        """Inject HTTP client for testing."""
        self._http_client = client

    def _validate_and_extract_domain(self, url: str) -> str:
        """Validate URL and extract domain using urlparse."""
        parsed = urlparse(url)
        if not parsed.netloc:
            raise ValueError(f"Invalid URL: {url}")
        return parsed.netloc.lower()

    def add_competitor(self, name: str, url: str, **metadata) -> bool:
        """
        Add competitor with URL validation and Set-based deduplication.

        Returns True if added, False if duplicate domain.
        """
        domain = self._validate_and_extract_domain(url)

        # Set-based duplicate detection
        if domain in self._monitored_domains:
            logger.warning(f"Domain {domain} already monitored")
            return False

        self._monitored_domains.add(domain)
        self.competitors.append(
            {"name": name, "url": url, "domain": domain, **metadata}
        )
        logger.info(f"Added competitor: {name} ({domain})")
        return True

    def get_monitored_domains(self) -> Set[str]:
        """Get all monitored competitor domains (Set for O(1) lookup)."""
        return self._monitored_domains.copy()

    def remove_competitor(self, name: str) -> bool:
        """Remove competitor and update Set."""
        for i, comp in enumerate(self.competitors):
            if comp["name"] == name:
                domain = comp.get("domain")
                if domain in self._monitored_domains:
                    self._monitored_domains.remove(domain)
                self.competitors.pop(i)
                logger.info(f"Removed competitor: {name}")
                return True
        return False

    def _load_competitors(self):
        """Load competitors from configuration."""
        self.competitors = list(self.config.default_competitors)
        for comp in self.competitors:
            domain = comp.get("domain") or self._validate_and_extract_domain(
                comp["url"]
            )
            comp["domain"] = domain
            self._monitored_domains.add(domain)

    async def start(self):
        """Start the competitive monitoring loop."""
        if self.running:
            return

        self.running = True
        # 2026 FIX: Use direct asyncio.create_task - CompetitiveMonitor manages its own task lifecycle
        self._task = asyncio.create_task(
            self._monitoring_loop(), name="competitive_monitor_loop"
        )
        logger.info("Competitive Monitor started (tracked)")

    async def stop(self):
        """Stop the competitive monitor."""
        self.running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        logger.info("Competitive Monitor stopped")

    async def _monitoring_loop(self):
        """Main monitoring loop."""
        while self.running:
            try:
                await self.scan_competitors()
                await asyncio.sleep(self.config.scan_interval_seconds)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Competitive monitoring error: {e}")
                await asyncio.sleep(3600)  # 1 hour retry

    async def scan_competitors(self):
        """Scan all active competitors for price and service changes."""
        for competitor in self.competitors:
            if not competitor.get("active", False):
                continue

            try:
                data = await self._scrape_competitor(competitor)
                await self._analyze_and_store(competitor["name"], data)
            except Exception as e:
                logger.warning(f"Failed to scan {competitor['name']}: {e}")

    async def _scrape_competitor(self, competitor: Dict[str, Any]) -> Dict[str, Any]:
        """Scrape competitor website for pricing and service info."""
        if BeautifulSoup is None:
            logger.info(
                "Competitive intelligence disabled - BeautifulSoup not installed"
            )
            return {
                "timestamp": datetime.now(),
                "html_hash": 0,
                "pricing": [],
                "services": [],
                "promotions": [],
            }

        # SSRF Protection: Validate URL and Host IP before connecting
        import urllib.parse
        import socket
        import ipaddress

        try:
            parsed_url = urllib.parse.urlparse(competitor["url"])
            if parsed_url.scheme not in ("http", "https"):
                raise ValueError(f"Invalid scheme: {parsed_url.scheme}")

            # Note: A real-world production app needs continuous DNS pinning, but IP restriction prevents basic SSRF
            try:
                ip_addr = socket.gethostbyname(parsed_url.hostname)
                ip = ipaddress.ip_address(ip_addr)
                if ip.is_private or ip.is_loopback or ip.is_link_local:
                    logger.warning(
                        f"SSRF Attempt blocked: {competitor['url']} resolved to {ip_addr}"
                    )
                    return {"error": "Invalid URL destination"}
            except socket.gaierror:
                pass  # Unresolvable, client will fail safely below
        except Exception as e:
            logger.warning(f"Invalid competitor URL {competitor.get('url')}: {e}")
            return {"error": "Invalid URL"}

        async with self._get_http_client() as client:
            max_bytes = self.config.max_response_bytes
            text_content = ""

            try:
                async with client.stream(
                    "GET",
                    competitor["url"],
                    headers={"User-Agent": self.config.user_agent},
                ) as response:
                    # Guard Content-Length header
                    content_length = response.headers.get("Content-Length")
                    if content_length and int(content_length) > max_bytes:
                        logger.warning(
                            f"Target payload size exceeds limit: {competitor['url']}"
                        )
                        return {"error": "Payload too large"}

                    async for chunk in response.aiter_text():
                        text_content += chunk
                        if len(text_content.encode("utf-8")) > max_bytes:
                            logger.warning(
                                f"Truncated large response from {competitor['url']}"
                            )
                            break
            except Exception as e:
                logger.warning(f"Failed to scrape {competitor['url']}: {e}")
                return {"error": str(e)}

            soup = BeautifulSoup(text_content, "html.parser")

            import hashlib

            html_hash = hashlib.md5(
                text_content.encode("utf-8"), usedforsecurity=False
            ).hexdigest()[:8]

            return {
                "timestamp": datetime.now(),
                "html_hash": html_hash,  # Deterministic hash to detect changes
                "pricing": self._extract_pricing(soup),
                "services": self._extract_services(soup),
                "promotions": self._extract_promotions(soup),
            }

    def _extract_pricing(self, soup: BeautifulSoup) -> List[Dict[str, Any]]:
        """Extract pricing information from HTML."""
        prices = []

        # Common price selectors
        price_selectors = [
            ".price",
            ".cost",
            ".amount",
            ".pricing-amount",
            '[class*="price"]',
            '[class*="cost"]',
            ".plan-price",
            ".subscription-price",
        ]

        for selector in price_selectors:
            for element in soup.select(selector):
                try:
                    price_text = element.get_text().strip()
                    # Extract numeric value and currency
                    price_data = self._parse_price_text(price_text)
                    if price_data:
                        prices.append(price_data)
                except Exception:
                    continue

        return prices

    def _parse_price_text(self, text: str) -> Optional[Dict[str, Any]]:
        """Parse price text into structured data."""
        import re

        # Match patterns like "₹500", "$10", "INR 1000", etc.
        patterns = [
            r"[₹$€£]\s*(\d+(?:,\d{3})*(?:\.\d{2})?)",
            r"(\d+(?:,\d{3})*(?:\.\d{2})?)\s*(INR|USD|EUR|GBP)",
            r"(?:Rs\.?|INR)\s*(\d+(?:,\d{3})*)",
        ]

        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                amount_str = match.group(1).replace(",", "")
                try:
                    return {
                        "raw": text,
                        "amount": float(amount_str),
                        "currency": self._detect_currency(text),
                        "unit": self._detect_unit(text),
                    }
                except ValueError:
                    continue

        return None

    def _detect_currency(self, text: str) -> str:
        """Detect currency from text."""
        text_upper = text.upper()
        if "₹" in text or "INR" in text_upper or "RS" in text_upper:
            return "INR"
        elif "$" in text or "USD" in text_upper:
            return "USD"
        elif "€" in text or "EUR" in text_upper:
            return "EUR"
        elif "£" in text or "GBP" in text_upper:
            return "GBP"
        return "INR"  # Default for BharatMarket

    def _detect_unit(self, text: str) -> str:
        """Detect pricing unit from text."""
        text_lower = text.lower()
        if any(x in text_lower for x in ["/month", "monthly", "per month", "/mo"]):
            return "per_month"
        elif any(x in text_lower for x in ["/year", "yearly", "annual", "per year"]):
            return "per_year"
        elif any(x in text_lower for x in ["campaign", "generation"]):
            return "per_campaign"
        elif any(x in text_lower for x in ["request", "api call"]):
            return "per_request"
        return "per_campaign"

    def _extract_services(self, soup: BeautifulSoup) -> List[str]:
        """Extract service offerings from HTML."""
        services = []

        # Look for feature lists
        feature_selectors = [
            ".feature",
            ".service",
            ".capability",
            '[class*="feature"]',
            '[class*="service"]',
        ]

        for selector in feature_selectors:
            for element in soup.select(selector):
                text = element.get_text().strip().lower()
                if any(
                    x in text
                    for x in ["campaign", "marketing", "analytics", "forecast"]
                ):
                    services.append(text[:50])  # Truncate long text

        return list(set(services))[:10]  # Limit to 10 unique services

    def _extract_promotions(self, soup: BeautifulSoup) -> List[Dict[str, Any]]:
        """Extract promotional offers."""
        promotions = []

        promo_keywords = ["discount", "offer", "sale", "promo", "deal", "save"]

        for element in soup.find_all(text=True):
            text = element.strip().lower()
            if any(keyword in text for keyword in promo_keywords):
                if len(text) < 200:  # Keep only reasonably sized text
                    promotions.append({"text": text, "type": "promotion"})

        return promotions[:5]  # Limit to 5 promos

    async def _analyze_and_store(self, competitor_name: str, data: Dict[str, Any]):
        """Analyze scraped data and store price points."""
        # Store price points
        for price_data in data.get("pricing", []):
            price_point = CompetitorPricePoint(
                competitor=competitor_name,
                service="unknown",  # Would be mapped based on context
                price=price_data["amount"],
                currency=price_data["currency"],
                unit=price_data["unit"],
                timestamp=data["timestamp"],
                source_url="",
            )

            key = f"{competitor_name}_{price_data['unit']}"
            if key not in self.price_history:
                self.price_history[key] = []

            self.price_history[key].append(price_point)

            # Keep only last N days from config
            cutoff = datetime.now() - timedelta(days=self.config.price_history_days)
            self.price_history[key] = [
                p for p in self.price_history[key] if p.timestamp > cutoff
            ]

        # Detect price changes
        await self._detect_price_changes(competitor_name)

    async def _detect_price_changes(self, competitor_name: str):
        """Detect significant price changes."""
        for key, history in self.price_history.items():
            if not key.startswith(competitor_name) or len(history) < 2:
                continue

            # Compare latest to average of previous
            latest = history[-1]
            previous_avg = sum(p.price for p in history[:-1]) / (len(history) - 1)

            change_pct = (latest.price - previous_avg) / (previous_avg + 0.01)

            if abs(change_pct) > 0.20:  # 20%+ change
                trend = MarketTrend(
                    trend_type="price_change",
                    direction="up" if change_pct > 0 else "down",
                    magnitude=abs(change_pct),
                    affected_services=[latest.service],
                    confidence=0.8,
                    detected_at=datetime.now(),
                )

                self.market_trends.append(trend)

                # Alert on significant changes
                if abs(change_pct) > 0.30:  # 30%+ change
                    await self._send_alert(
                        f"ALERT: {competitor_name} changed prices by {change_pct:.0%}!"
                    )

    async def _send_alert(self, message: str):
        """Send alert via Slack or other channels."""
        logger.warning(f"COMPETITIVE ALERT: {message}")

    async def _send_compliance_alert(self, message: str, level: str = "INFO"):
        """Internal helper to send Slack alerts to the DPO/GRO."""
        import aiohttp

        settings = self._get_settings()
        webhook_url = self.config.slack_webhook_url or (
            settings.slack_webhook_url
            if hasattr(settings, "slack_webhook_url")
            else None
        )
        if not webhook_url or webhook_url == "https://hooks.slack.com/services/STUB":
            logger.debug(f"Slack stub: [{level}] {message}")
            return

        try:
            payload = {
                "text": f"*[{level}] DPDP Compliance Alert*",
                "attachments": [
                    {
                        "text": message,
                        "color": "danger" if level == "CRITICAL" else "warning",
                    }
                ],
            }
            async with aiohttp.ClientSession() as session:
                async with session.post(webhook_url, json=payload) as resp:
                    if resp.status != 200:
                        logger.error(f"Slack webhook failed: {resp.status}")
        except Exception as e:
            logger.error(f"Failed to send Slack alert: {e}")

    async def alert_dpo_high_risk(
        self, campaign_id: int, reason: str, risk_score: float
    ):
        """Standard alert for high-risk AI optimizations."""
        msg = f"High-risk AI optimization detected for campaign {campaign_id}.\nReason: {reason}\nRisk Score: {risk_score}"
        await self._send_compliance_alert(
            msg, level="CRITICAL" if risk_score > 0.8 else "WARNING"
        )

    async def alert_gro_grievance(self, ticket_id: str, category: str):
        """Standard alert for new regulatory grievances."""
        msg = f"New Data Principal Grievance [{category}] received.\nTicket ID: {ticket_id}\nSLA: 7 Working Days"
        await self._send_compliance_alert(msg, level="CRITICAL")
        # slack_webhook = os.getenv("SLACK_WEBHOOK_URL")
        # if slack_webhook:
        #     async with httpx.AsyncClient() as client:
        #         await client.post(slack_webhook, json={"text": message})

    def get_competitor_summary(self) -> Dict[str, Any]:
        """Get summary of competitive landscape."""
        summaries = {}

        for key, history in self.price_history.items():
            if not history:
                continue

            competitor = key.split("_")[0]
            latest = history[-1]

            if competitor not in summaries:
                summaries[competitor] = {"latest_prices": [], "price_trends": []}

            summaries[competitor]["latest_prices"].append(
                {
                    "service": latest.service,
                    "price": latest.price,
                    "currency": latest.currency,
                    "unit": latest.unit,
                    "updated": latest.timestamp.isoformat(),
                }
            )

        return {
            "competitors_tracked": len(summaries),
            "data_points": sum(len(h) for h in self.price_history.values()),
            "latest_trends": [
                {
                    "type": t.trend_type,
                    "direction": t.direction,
                    "magnitude": f"{t.magnitude:.0%}",
                    "detected": t.detected_at.isoformat(),
                }
                for t in self.market_trends[-5:]
            ],
            "competitor_details": summaries,
        }

    def get_competitive_positioning(self) -> Dict[str, Any]:
        """
        Returns BharatMarket AI's competitive positioning analysis.
        Used for portfolio demos and investor presentations.
        """
        # Active competitors with their threat levels
        active_competitors = [c for c in self.competitors if c.get("active", False)]

        # Calculate our advantages
        our_unique_features = [
            "TimeGPT forecasting (unique in India market)",
            "Cultural festival targeting (Diwali, Holi, Eid)",
            "LTV prediction with Gemini AI",
            "Churn prevention with real-time scoring",
            "API-first architecture",
            "Self-healing infrastructure",
            "40x cheaper than HubSpot",
        ]

        # Competitor weakness summary
        competitor_weaknesses = {}
        for c in self.competitors:
            competitor_weaknesses[c["name"]] = {
                "threat_level": c.get("threat_level", "UNKNOWN"),
                "weaknesses": c.get("weaknesses", []),
                "our_advantage": c.get("differentiator", ""),
            }

        return {
            "market_position": "Only AI campaign platform with cultural + forecasting in India",
            "tagline": "TimeGPT + Gemini + Indian Cultural Intelligence",
            "total_competitors": len(self.competitors),
            "high_threat_competitors": len(
                [c for c in active_competitors if c.get("threat_level") == "HIGH"]
            ),
            "unique_differentiators": our_unique_features,
            "pricing_advantage": {
                "our_range": "₹500-2,000/month",
                "competitor_range": "₹3,300-66,000/month",
                "advantage": "10-40x cheaper than alternatives",
            },
            "competitor_analysis": competitor_weaknesses,
            "direct_threats": [
                {
                    "name": c["name"],
                    "threat_level": c["threat_level"],
                    "why": c.get("differentiator", ""),
                }
                for c in active_competitors
                if c.get("threat_level") in ["HIGH", "MEDIUM"]
            ],
            "key_insights": [
                "CompetitorA lacks forecasting and cultural targeting",
                "CompetitorB lacks predictive analytics and LTV prediction",
                "HubSpot is 40x more expensive and not India-specific",
                "Jasper only does copywriting, not full campaign generation",
                "None combine TimeGPT + Gemini + Indian festivals",
            ],
            "technical_moat": {
                "production_hardening": "14 days (competitors take 6-12 months)",
                "resilience_layers": 4,
                "uptime_sla": "99.9% with auto-recovery",
                "cost_tracking": "Real-time usage-based optimization",
            },
            "last_updated": datetime.now().isoformat(),
        }


class DynamicPricingEngine:
    """
    Dynamic pricing engine that adjusts prices based on:
    - Competitor pricing
    - Local demand (by city)
    - Time of day/week
    - User segment

    Ensures competitive positioning while maximizing revenue.
    """

    def __init__(self, competitive_monitor: Optional[CompetitiveMonitor] = None):
        self.monitor = competitive_monitor or CompetitiveMonitor()

        # Base prices in INR
        self.base_prices = {
            "campaign_generation": 500,
            "cultural_validation": 200,
            "forecasting": 300,
            "analytics_report": 100,
            "bulk_campaign_10": 4000,  # 20% discount
            "subscription_monthly": 2000,
            "subscription_annual": 18000,  # 25% discount
        }

        # Multipliers by city tier
        self.city_multipliers = {
            "tier1": 1.2,  # Mumbai, Delhi, Bangalore
            "tier2": 1.0,  # Pune, Hyderabad, Chennai
            "tier3": 0.8,  # Smaller cities
        }

        # Time-based multipliers
        self.time_multipliers = {
            "business_hours": 1.0,  # 9 AM - 6 PM
            "evening": 0.9,  # 6 PM - 10 PM
            "night": 0.8,  # 10 PM - 9 AM
            "weekend": 0.85,  # Sat-Sun
            "festival_season": 1.3,  # Diwali, etc.
        }

    async def get_optimal_price(
        self, service: str, city: str, user_segment: str = "standard"
    ) -> Dict[str, Any]:
        """
        Calculate optimal price for a service.

        Args:
            service: Service identifier
            city: Target city
            user_segment: User tier (basic, standard, enterprise)

        Returns:
            Price breakdown with reasoning
        """
        base = self.base_prices.get(service, 100)

        # 1. Competitor-based adjustment
        competitor_avg = await self._get_competitor_avg(service)
        competitor_adjustment = self._calculate_competitor_adjustment(
            base, competitor_avg
        )

        # 2. City-based adjustment
        city_tier = self._get_city_tier(city)
        city_mult = self.city_multipliers.get(city_tier, 1.0)

        # 3. Time-based adjustment
        time_mult = self._get_time_multiplier()

        # 4. Segment-based adjustment
        segment_mult = self._get_segment_multiplier(user_segment)

        # Calculate final price
        adjusted_base = base * (1 + competitor_adjustment)
        final_price = adjusted_base * city_mult * time_mult * segment_mult

        # Round to nearest 10 for INR
        final_price = round(final_price / 10) * 10

        return {
            "service": service,
            "city": city,
            "user_segment": user_segment,
            "price": final_price,
            "currency": "INR",
            "breakdown": {
                "base_price": base,
                "competitor_adjustment": f"{competitor_adjustment:+.0%}",
                "city_multiplier": f"{city_mult:.1f}x",
                "time_multiplier": f"{time_mult:.1f}x",
                "segment_multiplier": f"{time_mult:.1f}x",
            },
            "competitor_intelligence": {
                "market_avg": competitor_avg,
                "price_position": "competitive"
                if competitor_adjustment <= 0
                else "premium",
                "confidence": 0.7 if competitor_avg else 0.3,
            },
            "valid_until": (datetime.now() + timedelta(hours=1)).isoformat(),
        }

    async def _get_competitor_avg(self, service: str) -> Optional[float]:
        """Get average competitor price for a service."""
        relevant_prices = []

        for key, history in self.monitor.price_history.items():
            if history:
                # Use most recent price
                relevant_prices.append(history[-1].price)

        if relevant_prices:
            return sum(relevant_prices) / len(relevant_prices)

        return None

    def _calculate_competitor_adjustment(
        self, base: float, competitor_avg: Optional[float]
    ) -> float:
        """Calculate price adjustment based on competitor pricing."""
        if competitor_avg is None:
            return 0.0  # No data, no adjustment

        diff_pct = (base - competitor_avg) / competitor_avg

        if diff_pct > 0.3:
            # We're 30%+ more expensive - reduce slightly
            return -0.10
        elif diff_pct < -0.2:
            # We're 20%+ cheaper - can increase slightly
            return 0.10

        return 0.0  # Already competitive

    def _get_city_tier(self, city: str) -> str:
        """Determine city tier."""
        tier1_cities = {
            "mumbai",
            "delhi",
            "bangalore",
            "hyderabad",
            "chennai",
            "kolkata",
            "pune",
        }
        tier2_cities = {
            "ahmedabad",
            "jaipur",
            "lucknow",
            "kanpur",
            "nagpur",
            "indore",
            "thane",
        }

        city_lower = city.lower()
        if city_lower in tier1_cities:
            return "tier1"
        elif city_lower in tier2_cities:
            return "tier2"
        return "tier3"

    def _get_time_multiplier(self) -> float:
        """Get multiplier based on current time."""
        now = datetime.now()
        hour = now.hour
        is_weekend = now.weekday() >= 5

        if is_weekend:
            return self.time_multipliers["weekend"]

        if 9 <= hour < 18:
            return self.time_multipliers["business_hours"]
        elif 18 <= hour < 22:
            return self.time_multipliers["evening"]
        else:
            return self.time_multipliers["night"]

    def _get_segment_multiplier(self, segment: str) -> float:
        """Get multiplier based on user segment."""
        multipliers = {
            "basic": 1.0,
            "standard": 1.0,
            "premium": 0.9,  # 10% discount for premium
            "enterprise": 0.8,  # 20% discount for enterprise
        }
        return multipliers.get(segment, 1.0)

    def get_pricing_dashboard(self) -> Dict[str, Any]:
        """Get pricing intelligence dashboard."""
        return {
            "base_prices": self.base_prices,
            "city_tiers": self.city_multipliers,
            "time_multipliers": self.time_multipliers,
            "competitive_summary": self.monitor.get_competitor_summary()
            if self.monitor
            else None,
            "last_updated": datetime.now().isoformat(),
        }

    def calculate_price(self, base_price: float, competitor_factor: float = 1.0, demand_factor: float = 1.0) -> float:
        """Calculate final price with adjustments.

        Args:
            base_price: Starting price
            competitor_factor: Adjustment based on competitor pricing
            demand_factor: Adjustment based on demand

        Returns:
            Final calculated price
        """
        return base_price * competitor_factor * demand_factor

    def get_city_multiplier(self, city_tier: str) -> float:
        """Get price multiplier for a city tier.

        Args:
            city_tier: City tier (tier1, tier2, tier3)

        Returns:
            Price multiplier for the tier
        """
        return self.city_multipliers.get(city_tier, 1.0)


# Global instances
_competitive_monitor: Optional[CompetitiveMonitor] = None
_pricing_engine: Optional[DynamicPricingEngine] = None


def get_competitive_monitor() -> CompetitiveMonitor:
    """Get or create the global competitive monitor."""
    global _competitive_monitor
    if _competitive_monitor is None:
        _competitive_monitor = CompetitiveMonitor()
    return _competitive_monitor


def get_pricing_engine() -> DynamicPricingEngine:
    """Get or create the global pricing engine."""
    global _pricing_engine
    if _pricing_engine is None:
        _pricing_engine = DynamicPricingEngine(get_competitive_monitor())
    return _pricing_engine


async def start_competitive_intelligence():
    """Start competitive intelligence monitoring."""
    monitor = get_competitive_monitor()
    await monitor.start()


async def stop_competitive_intelligence():
    """Stop competitive intelligence monitoring."""
    monitor = get_competitive_monitor()
    await monitor.stop()
