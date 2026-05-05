from typing import Dict, Any

class PredictionEngine:
    """
    Primitive 1: Produce a recommendation.
    No explanations. No meta-analysis. No noise.
    """
    async def predict_inventory(self, historical_sales: float, multiplier: float = 1.5) -> float:
        return historical_sales * multiplier

# Singleton
engine = PredictionEngine()
