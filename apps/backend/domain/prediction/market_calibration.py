"""Indian Market Calibration for TimeGPT Forecasting.

Applies Indian market-specific factors to improve forecasting accuracy:
- Festival spikes (Diwali = +150% sales)
- Payday cycles (1st/15th of month)
- Regional variations (North vs South India)
- Weather impacts (monsoon season)

Day 16: Forecasting Accuracy Mastery - 95% prediction accuracy target.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
import os
import yaml

logger = logging.getLogger(__name__)


@dataclass
class FestivalData:
    """Data for a single festival."""

    name: str
    date: str  # YYYY-MM-DD
    impact: float  # Multiplier (1.0 = baseline)
    duration_days: int
    region: Optional[str] = None  # If festival is region-specific


@dataclass
class CityData:
    """Data for a single city."""

    name: str
    tier: int  # 1, 2, or 3
    multiplier: float  # Base multiplier for city
    festivals: List[str]  # Festivals observed in this city


class IndianMarketCalendar:
    """
    Indian market-specific factors for forecast calibration.

    Calibrates generic TimeGPT forecasts with Indian market intelligence:
    - 8 major festivals with commercial impact
    - City-tier multipliers (Tier 1/2/3)
    - Business type seasonality
    - Payday cycles (1st/15th boost)
    - Weather impacts (monsoon, wedding season)
    """

    # Major festivals with commercial impact for 2026
    FESTIVALS_2026: Dict[str, FestivalData] = {
        "diwali": FestivalData(
            name="Diwali", date="2026-11-12", impact=2.5, duration_days=15
        ),  # 150% boost
        "holi": FestivalData(
            name="Holi", date="2026-03-03", impact=1.8, duration_days=7
        ),  # 80% boost
        "eid": FestivalData(
            name="Eid-ul-Fitr", date="2026-03-23", impact=2.0, duration_days=5
        ),  # 100% boost
        "christmas": FestivalData(
            name="Christmas", date="2026-12-25", impact=1.4, duration_days=10
        ),  # 40% boost
        "pongal": FestivalData(
            name="Pongal",
            date="2026-01-14",
            impact=1.5,
            duration_days=5,
            region="south",  # 50% boost
        ),
        "onam": FestivalData(
            name="Onam",
            date="2026-08-28",
            impact=1.6,
            duration_days=10,
            region="kerala",  # 60% boost
        ),
        "durga_puja": FestivalData(
            name="Durga Puja",
            date="2026-10-20",
            impact=1.9,
            duration_days=10,
            region="east",  # 90% boost
        ),
        "dhanteras": FestivalData(
            name="Dhanteras", date="2026-11-10", impact=2.2, duration_days=2
        ),  # 120% boost
    }

    @classmethod
    def _load_cities_from_config(cls) -> Dict[str, CityData]:
        """Load cities from external YAML config file if available."""
        config_path = os.environ.get("CITIES_CONFIG_PATH", "config/cities.yaml")

        if os.path.exists(config_path):
            try:
                with open(config_path, "r", encoding="utf-8") as f:
                    config = yaml.safe_load(f)

                cities = {}
                for key, data in config.get("cities", {}).items():
                    cities[key] = CityData(
                        name=data["name"],
                        tier=data["tier"],
                        multiplier=data["multiplier"],
                        festivals=data["festivals"],
                    )

                if cities:
                    logger.info(f"Loaded {len(cities)} cities from {config_path}")
                    return cities
            except Exception as e:
                logger.warning(
                    f"Failed to load cities from config: {e}, using defaults"
                )

        return cls._get_default_cities()

    @classmethod
    def _get_default_cities(cls) -> Dict[str, CityData]:
        """Return default hardcoded cities as fallback."""
        return {
            "mumbai": CityData(
                name="Mumbai",
                tier=1,
                multiplier=1.3,
                festivals=["diwali", "holi", "eid", "christmas"],
            ),
            "delhi": CityData(
                name="Delhi",
                tier=1,
                multiplier=1.2,
                festivals=["diwali", "holi", "eid"],
            ),
            "bangalore": CityData(
                name="Bangalore",
                tier=1,
                multiplier=1.25,
                festivals=["diwali", "holi", "pongal", "christmas"],
            ),
            "chennai": CityData(
                name="Chennai", tier=2, multiplier=1.0, festivals=["diwali", "pongal"]
            ),
            "hyderabad": CityData(
                name="Hyderabad",
                tier=2,
                multiplier=1.1,
                festivals=["diwali", "holi", "eid"],
            ),
            "pune": CityData(
                name="Pune", tier=2, multiplier=1.05, festivals=["diwali", "holi"]
            ),
            "kolkata": CityData(
                name="Kolkata",
                tier=2,
                multiplier=0.95,
                festivals=["diwali", "durga_puja"],
            ),
            "ahmedabad": CityData(
                name="Ahmedabad", tier=3, multiplier=0.9, festivals=["diwali", "holi"]
            ),
        }

    @classmethod
    def get_cities(cls) -> Dict[str, CityData]:
        """Get cities, loading from config if available."""
        if not hasattr(cls, "_cities_cache"):
            cls._cities_cache = cls._load_cities_from_config()
        return cls._cities_cache

    # NOTE: Access cities via cls.get_cities() NOT cls.CITIES
    # The old property pattern caused issues with classmethod access

    # Business type seasonality multipliers
    BUSINESS_SEASONALITY: Dict[str, Dict[str, float]] = {
        "jewelry": {
            "diwali": 3.0,  # Major gifting season
            "dhanteras": 4.0,  # Gold buying day
            "wedding_season": 2.5,  # Oct-Dec
        },
        "fashion": {
            "holi": 2.0,  # Colorful clothing
            "diwali": 1.8,  # Festive wear
            "wedding_season": 2.0,
        },
        "electronics": {
            "diwali": 2.2,  # Major sales
            "christmas": 1.5,  # Year-end sales
        },
        "automobile": {
            "diwali": 1.8,  # Auspicious purchases
            "year_end": 1.5,  # Dec discounts
        },
        "real_estate": {
            "diwali": 1.5,  # Auspicious time
            "year_start": 1.3,  # Jan push
        },
        "food": {
            "holi": 1.6,  # Sweets
            "eid": 1.8,  # Feasts
            "christmas": 1.4,  # Celebrations
        },
        "furniture": {
            "diwali": 1.7,  # Home renovation
            "year_end": 1.4,  # New year setup
        },
    }

    @classmethod
    def get_festival_impact(
        cls, date: datetime, city: str, business_type: str
    ) -> float:
        """
        Calculate festival impact multiplier for a specific date.

        Args:
            date: Date to check
            city: City name
            business_type: Type of business

        Returns:
            Multiplier (1.0 = no impact, 2.5 = 150% boost)
        """
        base_multiplier = 1.0
        city_lower = city.lower()
        business_lower = business_type.lower()

        # Get city data via get_cities() classmethod
        city_data = cls.get_cities().get(city_lower)
        if not city_data:
            logger.debug(f"City {city} not found in calibration data")
            return base_multiplier

        # Check all festivals
        for festival_name, festival_data in cls.FESTIVALS_2026.items():
            festival_date = datetime.strptime(festival_data.date, "%Y-%m-%d")
            duration = timedelta(days=festival_data.duration_days)

            # Check if date falls within festival period
            if festival_date <= date <= (festival_date + duration):
                # Check if city observes this festival
                if festival_name in city_data.festivals:
                    # Check business type amplification
                    business_multipliers = cls.BUSINESS_SEASONALITY.get(
                        business_lower, {}
                    )

                    # Get specific festival multiplier for business type
                    business_boost = business_multipliers.get(festival_name, 1.0)

                    # Calculate total impact
                    total_impact = festival_data.impact * business_boost
                    base_multiplier = max(base_multiplier, total_impact)

                    logger.debug(
                        f"Festival {festival_name} active on {date.date()}: "
                        f"{total_impact:.2f}x impact"
                    )

        return base_multiplier

    @classmethod
    def get_payday_boost(cls, date: datetime) -> float:
        """
        Salary day boost (1st and 15th of month).

        Args:
            date: Date to check

        Returns:
            Multiplier (1.25 = payday boost, 0.85 = month-end dip)
        """
        day = date.day

        # Payday boost (salary credited)
        if day in [1, 2]:  # 1st and grace period
            return 1.25  # 25% boost
        elif day == 15:
            return 1.20  # 20% boost
        elif day in [14, 16]:  # Near payday
            return 1.10  # 10% boost
        # Month-end dip (salary exhausted)
        elif day >= 28:
            return 0.85  # 15% dip
        elif day >= 25:
            return 0.90  # 10% dip

        return 1.0

    @classmethod
    def get_weather_impact(cls, date: datetime, city: str) -> float:
        """
        Weather-based adjustments (simplified).

        Args:
            date: Date to check
            city: City name

        Returns:
            Multiplier for weather impact
        """
        month = date.month
        city_lower = city.lower()

        # Monsoon impact (June-September)
        if 6 <= month <= 9:
            # Heavy rain cities see dip during peak monsoon
            if city_lower in ["mumbai", "chennai", "kolkata"]:
                if month in [7, 8]:  # Peak monsoon
                    return 0.90  # 10% dip

        # Winter wedding season (Nov-Feb) - boost in North India
        if month in [11, 12, 1, 2]:
            if city_lower in ["delhi", "jaipur", "chandigarh", "lucknow"]:
                return 1.15  # 15% boost for wedding season

        # Summer heat (April-June) - dip in some categories
        if 4 <= month <= 6:
            if city_lower in ["delhi", "jaipur", "ahmedabad"]:
                return 0.95  # 5% dip during extreme heat

        # Default: no weather impact
        return 1.0

    @classmethod
    def get_city_multiplier(cls, city: str) -> float:
        """Get base multiplier for a city."""
        city_data = cls.get_cities().get(city.lower())
        if city_data:
            return city_data.multiplier
        return 1.0

    @classmethod
    def calibrate_forecast(
        cls,
        base_forecast: List[float],
        dates: List[datetime],
        city: str,
        business_type: str,
    ) -> Tuple[List[float], List[Dict]]:
        """
        Apply all Indian market factors to TimeGPT forecast.

        Args:
            base_forecast: Raw forecast values from TimeGPT
            dates: Corresponding dates for each forecast value
            city: Target city
            business_type: Type of business

        Returns:
            Tuple of (calibrated_values, factors_applied)
        """
        calibrated = []
        factors_log = []

        city_multiplier = cls.get_city_multiplier(city)

        for i, (value, date) in enumerate(zip(base_forecast, dates)):
            # Calculate all multipliers
            festival_mult = cls.get_festival_impact(date, city, business_type)
            payday_mult = cls.get_payday_boost(date)
            weather_mult = cls.get_weather_impact(date, city)

            # Combined multiplier (cap at 5x to prevent extreme values)
            total_mult = min(
                festival_mult * payday_mult * weather_mult * city_multiplier, 5.0
            )

            # Calculate base adjustment
            calibrated_value = value * total_mult

            # Enforce SPEC-MC8: Calibrated values MUST NEVER be negative
            if calibrated_value < 0.0:
                calibrated_value = 0.0

            calibrated.append(calibrated_value)

            # Log significant adjustments (>20% change)
            if abs(total_mult - 1.0) > 0.2:
                factor_entry = {
                    "date": date.isoformat(),
                    "original_value": round(value, 2),
                    "calibrated_value": round(calibrated_value, 2),
                    "total_multiplier": round(total_mult, 2),
                    "festival_mult": round(festival_mult, 2),
                    "payday_mult": round(payday_mult, 2),
                    "weather_mult": round(weather_mult, 2),
                    "city_mult": round(city_multiplier, 2),
                }
                factors_log.append(factor_entry)

                logger.info(
                    f"📊 {date.strftime('%Y-%m-%d')}: {total_mult:.2f}x calibration "
                    f"(festival: {festival_mult:.2f}, payday: {payday_mult:.2f}, "
                    f"weather: {weather_mult:.2f})"
                )

        return calibrated, factors_log

    @classmethod
    def identify_key_factors(
        cls, dates: List[datetime], city: str, business_type: str, top_n: int = 5
    ) -> List[Dict]:
        """
        Identify what factors are affecting the forecast most.

        Args:
            dates: Forecast dates
            city: Target city
            business_type: Business type
            top_n: Number of top factors to return

        Returns:
            List of factor dictionaries
        """
        factors = []

        for date in dates:
            # Festival factors
            festival_mult = cls.get_festival_impact(date, city, business_type)
            if festival_mult > 1.5:
                # Find which festival
                for fname, fdata in cls.FESTIVALS_2026.items():
                    fdate = datetime.strptime(fdata.date, "%Y-%m-%d")
                    if fdate <= date <= fdate + timedelta(days=fdata.duration_days):
                        factors.append(
                            {
                                "date": date.isoformat(),
                                "type": "festival",
                                "name": fdata.name,
                                "impact": festival_mult,
                                "description": f"{fdata.name} period (+{(festival_mult - 1) * 100:.0f}%)",
                            }
                        )
                        break

            # Payday factors
            payday_mult = cls.get_payday_boost(date)
            if payday_mult != 1.0:
                date.day
                if payday_mult > 1.0:
                    desc = f"Payday boost (+{(payday_mult - 1) * 100:.0f}%)"
                else:
                    desc = f"Month-end dip ({(payday_mult - 1) * 100:.0f}%)"

                factors.append(
                    {
                        "date": date.isoformat(),
                        "type": "payday",
                        "impact": payday_mult,
                        "description": desc,
                    }
                )

            # Weather factors
            weather_mult = cls.get_weather_impact(date, city)
            if weather_mult != 1.0:
                month = date.strftime("%B")
                if weather_mult > 1.0:
                    desc = f"Wedding season boost in {month}"
                else:
                    desc = f"Monsoon dip in {month}"

                factors.append(
                    {
                        "date": date.isoformat(),
                        "type": "weather",
                        "impact": weather_mult,
                        "description": desc,
                    }
                )

        # Sort by impact and return top N
        factors.sort(key=lambda x: x["impact"], reverse=True)
        return factors[:top_n]

    @classmethod
    def get_festival_calendar(cls, year: int = 2026) -> List[Dict]:
        """
        Get full festival calendar for a year.

        Returns:
            List of festival dictionaries
        """
        festivals = []
        for key, data in cls.FESTIVALS_2026.items():
            festivals.append(
                {
                    "key": key,
                    "name": data.name,
                    "date": data.date,
                    "impact": data.impact,
                    "duration_days": data.duration_days,
                    "region": data.region,
                }
            )

        # Sort by date
        festivals.sort(key=lambda x: x["date"])
        return festivals

    @classmethod
    def get_city_insights(cls, city: str) -> Dict:
        """
        Get insights about a specific city.

        Args:
            city: City name

        Returns:
            Dictionary with city insights
        """
        city_data = cls.get_cities().get(city.lower())
        if not city_data:
            return {"error": f"City {city} not found"}

        # Get festival details
        festival_details = []
        for fname in city_data.festivals:
            fdata = cls.FESTIVALS_2026.get(fname)
            if fdata:
                festival_details.append(
                    {
                        "name": fdata.name,
                        "date": fdata.date,
                        "impact": fdata.impact,
                    }
                )

        return {
            "city": city_data.name,
            "tier": city_data.tier,
            "multiplier": city_data.multiplier,
            "festivals_observed": len(city_data.festivals),
            "festival_details": festival_details,
            "peak_seasons": cls._get_peak_seasons(city.lower()),
        }

    @classmethod
    def _get_peak_seasons(cls, city: str) -> List[str]:
        """Identify peak business seasons for a city."""
        peak_seasons = []

        # Diwali is peak everywhere
        peak_seasons.append("Oct-Nov: Diwali season (major spike)")

        if city in ["chennai", "bangalore"]:
            peak_seasons.append("Jan: Pongal (South India)")

        if city in ["kolkata"]:
            peak_seasons.append("Oct: Durga Puja (East India)")

        if city in ["delhi", "jaipur", "chandigarh"]:
            peak_seasons.append("Nov-Feb: Wedding season (North India)")

        # Payday boost applies everywhere
        peak_seasons.append("1st & 15th: Salary day boosts")

        return peak_seasons


# Convenience functions for direct use
def calibrate_forecast(
    base_forecast: List[float], dates: List[datetime], city: str, business_type: str
) -> List[float]:
    """Quick calibration function."""
    calibrated, _ = IndianMarketCalendar.calibrate_forecast(
        base_forecast, dates, city, business_type
    )
    return calibrated


def get_forecast_factors(
    dates: List[datetime], city: str, business_type: str
) -> List[Dict]:
    """Get factors affecting forecast."""
    return IndianMarketCalendar.identify_key_factors(dates, city, business_type)
