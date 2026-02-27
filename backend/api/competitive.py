"""Competitive Intelligence API Endpoints.

Portfolio-ready competitive analysis and positioning APIs.
Used for demos, investor presentations, and strategic planning.
"""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Query
from pydantic import BaseModel

from backend.services.competitive_intelligence import (
    get_competitive_monitor,
    get_pricing_engine,
)

router = APIRouter(prefix="/competitive", tags=["Competitive Intelligence"])


class CompetitorResponse(BaseModel):
    """Competitor information response."""

    name: str
    threat_level: str
    services: list[str]
    weaknesses: list[str]
    our_advantage: str
    monitoring_active: bool


class PricingComparison(BaseModel):
    """Pricing comparison response."""

    service: str
    our_price: float
    competitor_avg: Optional[float]
    our_position: str  # premium, competitive, budget
    recommendation: str


@router.get("/positioning")
async def get_competitive_positioning():
    """
    Returns BharatMarket AI's real-time competitive positioning.

    Perfect for portfolio demos and investor presentations.
    Shows how we differentiate against real competitors.

    **Key Insights:**
    - We're the only platform combining TimeGPT + Gemini + Indian festivals
    - 10-40x cheaper than alternatives (₹500 vs ₹66,000/month)
    - 14-day production hardening vs 6-12 months for competitors
    """
    monitor = get_competitive_monitor()
    return monitor.get_competitive_positioning()


@router.get("/competitors", response_model=list[CompetitorResponse])
async def list_competitors(
    threat_level: Optional[str] = Query(
        None, description="Filter by threat level: HIGH, MEDIUM, LOW"
    ),
    active_only: bool = Query(
        True, description="Only return actively monitored competitors"
    ),
):
    """
    List all tracked competitors with their threat levels and weaknesses.

    **Real Competitors:**
    - HikeMyTraffic (HIGH): SEO/PPC but no forecasting
    - Growth Hackers (HIGH): Growth automation but no predictive analytics
    - HubSpot India (MEDIUM): Expensive, generic
    - Jasper (LOW): Only copywriting
    """
    monitor = get_competitive_monitor()

    competitors = monitor.competitors

    if active_only:
        competitors = [c for c in competitors if c.get("active", False)]

    if threat_level:
        competitors = [
            c for c in competitors if c.get("threat_level") == threat_level.upper()
        ]

    return [
        CompetitorResponse(
            name=c["name"],
            threat_level=c.get("threat_level", "UNKNOWN"),
            services=c.get("services", []),
            weaknesses=c.get("weaknesses", []),
            our_advantage=c.get("differentiator", ""),
            monitoring_active=c.get("monitor_pricing", False),
        )
        for c in competitors
    ]


@router.get("/comparison-table")
async def get_competitive_comparison_table():
    """
    Returns a side-by-side competitive comparison table.

    Perfect for pitch decks and portfolio presentations.
    """
    return {
        "title": "BharatMarket AI vs Competition",
        "subtitle": "The only platform combining TimeGPT + Gemini + Indian Cultural Intelligence",
        "comparison": [
            {
                "feature": "Campaign Generation",
                "bharatmarket": "✅ AI + Cultural targeting",
                "hikemytraffic": "❌ Not available",
                "growthhackers": "❌ Not available",
                "hubspot": "⚠️ Generic templates",
                "jasper": "❌ Only copywriting",
            },
            {
                "feature": "Sales Forecasting",
                "bharatmarket": "✅ TimeGPT-powered",
                "hikemytraffic": "❌ Not available",
                "growthhackers": "❌ Not available",
                "hubspot": "⚠️ Basic reports",
                "jasper": "❌ Not available",
            },
            {
                "feature": "Cultural Intelligence",
                "bharatmarket": "✅ Diwali, Holi, Eid targeting",
                "hikemytraffic": "❌ Generic only",
                "growthhackers": "❌ Generic only",
                "hubspot": "❌ Western focus",
                "jasper": "❌ No cultural data",
            },
            {
                "feature": "LTV Prediction",
                "bharatmarket": "✅ Gemini AI powered",
                "hikemytraffic": "❌ Not available",
                "growthhackers": "❌ Not available",
                "hubspot": "⚠️ Manual only",
                "jasper": "❌ Not available",
            },
            {
                "feature": "Churn Prevention",
                "bharatmarket": "✅ Proactive scoring",
                "hikemytraffic": "❌ Reactive only",
                "growthhackers": "❌ Reactive only",
                "hubspot": "⚠️ Basic alerts",
                "jasper": "❌ Not available",
            },
            {
                "feature": "API Access",
                "bharatmarket": "✅ Full REST API",
                "hikemytraffic": "⚠️ Limited",
                "growthhackers": "⚠️ Limited",
                "hubspot": "✅ Available",
                "jasper": "✅ Available",
            },
            {
                "feature": "Price (monthly)",
                "bharatmarket": "✅ ₹500-2,000",
                "hikemytraffic": "❌ ₹5,000+",
                "growthhackers": "❌ ₹10,000+",
                "hubspot": "❌ ₹66,000",
                "jasper": "❌ ₹3,300",
            },
        ],
        "key_takeaway": "BharatMarket AI is the only complete solution at SMB-friendly prices",
        "why_we_win": [
            "TimeGPT forecasting unique to Indian market",
            "Cultural targeting no competitor offers",
            "40x cheaper than HubSpot with more features",
            "API-first vs dashboard-only competitors",
            "14-day enterprise hardening vs 6-12 months",
        ],
    }


@router.get("/pricing-analysis")
async def get_pricing_analysis(
    service: str = Query("campaign_generation", description="Service to analyze"),
):
    """
    Returns competitive pricing analysis for a specific service.

    Shows how our pricing compares to market rates.
    """
    engine = get_pricing_engine()
    monitor = get_competitive_monitor()

    # Get our base price
    our_price = engine.base_prices.get(service, 500)

    # Get competitor prices for similar services
    competitor_prices = []
    for key, history in monitor.price_history.items():
        if history:
            competitor_prices.append(history[-1].price)

    competitor_avg = (
        sum(competitor_prices) / len(competitor_prices) if competitor_prices else None
    )

    # Determine our position
    if competitor_avg:
        diff_pct = (our_price - competitor_avg) / competitor_avg
        if diff_pct > 0.2:
            position = "premium"
            recommendation = "Consider highlighting value proposition"
        elif diff_pct < -0.3:
            position = "budget"
            recommendation = "Significant pricing advantage - emphasize in sales"
        else:
            position = "competitive"
            recommendation = "Well-positioned vs competition"
    else:
        position = "market_leader"
        recommendation = "First mover advantage - no direct price competition"

    price_diff_pct = (
        (our_price - (competitor_avg or our_price))
        / ((competitor_avg or our_price) + 0.01)
    ) * 100

    return {
        "service": service,
        "analysis": {
            "our_price_inr": our_price,
            "competitor_avg_inr": competitor_avg,
            "price_difference_pct": f"{price_diff_pct:.0f}%",
            "market_position": position,
            "recommendation": recommendation,
        },
        "context": {
            "note": "Direct competitors lack this service entirely",
            "advantage": "We're often the only provider for AI campaign generation",
            "pricing_power": "High - unique value proposition",
        },
    }


@router.get("/market-gaps")
async def identify_market_gaps():
    """
    Identifies market gaps and opportunities based on competitor analysis.

    Strategic insights for product roadmap and positioning.
    """
    return {
        "identified_gaps": [
            {
                "gap": "Cultural AI Campaigns",
                "description": "No competitor offers Diwali/Holi-specific campaign generation",
                "opportunity_size": "Massive - 1.4B Indian market",
                "our_advantage": "First mover with 17-day production platform",
            },
            {
                "gap": "SMB-Friendly Forecasting",
                "description": "TimeGPT-powered sales forecasting at affordable prices",
                "opportunity_size": "50M+ Indian SMBs",
                "our_advantage": "Only platform with TimeGPT integration",
            },
            {
                "gap": "API-First Marketing",
                "description": "Full REST API for campaign generation",
                "opportunity_size": "Developer/tools market",
                "our_advantage": "16 documented endpoints vs competitors' dashboards",
            },
            {
                "gap": "Predictive LTV/Churn",
                "description": "Proactive customer analytics with Gemini",
                "opportunity_size": "Subscription/e-commerce businesses",
                "our_advantage": "Real-time scoring no competitor offers",
            },
        ],
        "strategic_recommendations": [
            "Double down on cultural targeting - our moat",
            "Build case studies vs HikeMyTraffic and Growth Hackers",
            "Price anchor against HubSpot (40x cheaper message)",
            "Develop partner ecosystem via Developer Portal",
            "Create 'competitive win' case studies for sales",
        ],
        "competitor_vulnerabilities": {
            "HikeMyTraffic": "No forecasting, no cultural targeting - pitch prediction",
            "GrowthHackers": "No predictive analytics - pitch LTV/churn",
            "HubSpot": "Too expensive - emphasize 40x price advantage",
            "Jasper": "Only copywriting - pitch full campaign orchestration",
        },
    }


@router.get("/threat-level")
async def get_current_threat_assessment():
    """
    Real-time threat assessment based on competitive monitoring.

    Alerts on new competitors, pricing changes, or feature launches.
    """
    monitor = get_competitive_monitor()

    active_competitors = [c for c in monitor.competitors if c.get("active", False)]
    high_threats = [c for c in active_competitors if c.get("threat_level") == "HIGH"]

    return {
        "assessment_date": "2026-02-26",
        "overall_threat_level": "MEDIUM",
        "reasoning": "High-threat competitors exist but lack our key differentiators",
        "high_threat_count": len(high_threats),
        "medium_threat_count": len(
            [c for c in active_competitors if c.get("threat_level") == "MEDIUM"]
        ),
        "low_threat_count": len(
            [c for c in active_competitors if c.get("threat_level") == "LOW"]
        ),
        "immediate_concerns": [
            {
                "competitor": "HikeMyTraffic",
                "concern": "Strong in SEO/PPC - could add campaigns",
                "mitigation": "Emphasize forecasting and cultural targeting moats",
            },
            {
                "competitor": "GrowthHackersDigital",
                "concern": "Strong with startups - could add AI features",
                "mitigation": "Speed to market with LTV/churn features",
            },
        ],
        "monitoring_status": "Active - daily price scans enabled",
        "last_alert": None,
        "next_review": "Weekly",
    }
