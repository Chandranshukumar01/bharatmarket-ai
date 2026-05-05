"""Predictive ROI Engine.
Calculates expected campaign ROI based on festival uplift, business type, and budget.
"""

import logging
from typing import Dict, Any

logger = logging.getLogger(__name__)

class ROIEngine:
    """Predictive ROI Engine for campaign generation."""

    def calculate_expected_roi(
        self,
        budget: float,
        festival_uplift_percent: float,
        business_type: str,
        city_tier: int = 1
    ) -> float:
        """
        Calculate expected ROI based on multiple factors.
        
        Formula: ROI = (Base ROI * Business Multiplier * City Multiplier * Diminishing Returns Factor)
        """
        # Base ROI derived from festival uplift (e.g. 100% uplift -> 2.0 base ROI)
        base_roi = 1.0 + (festival_uplift_percent / 100.0)
        
        # Business type multipliers
        business_multipliers = {
            "retail": 1.2,
            "grocery": 1.1,
            "jewelry": 1.5,
            "electronics": 1.3,
            "pharmacy": 1.0,
            "clothing": 1.4,
            "restaurant": 1.2,
        }
        business_key = business_type.lower()
        biz_mult = business_multipliers.get(business_key, 1.0)
        
        # City tier multipliers (Tier 1 has higher competition, slightly lower ROI)
        city_multipliers = {1: 0.9, 2: 1.0, 3: 1.1}
        city_mult = city_multipliers.get(city_tier, 1.0)
        
        # Diminishing returns based on budget
        # For small SMB budgets, ROI is higher. As budget grows, efficiency drops.
        # Threshold: 50,000 INR
        if budget > 50000:
            diminishing_factor = 1.0 - (min(budget, 500000) / 1000000.0)
        else:
            diminishing_factor = 1.0
            
        expected_roi = base_roi * biz_mult * city_mult * diminishing_factor
        
        # Clamp ROI between 0.5 and 10.0
        return float(round(max(0.5, min(10.0, expected_roi)), 2))

def get_roi_engine() -> ROIEngine:
    return ROIEngine()
