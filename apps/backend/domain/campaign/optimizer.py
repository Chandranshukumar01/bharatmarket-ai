"""Campaign optimizer module - re-exports from canonical auto_optimizer.

All classes are defined in backend.domain.analytics.auto_optimizer.
This module provides backward-compatible imports.
"""

from backend.domain.analytics.auto_optimizer import (
    CampaignPerformance,
    CampaignPerformanceAnalyzer,
    OptimizationRecommendation,
    OptimizationResult,
    AutoOptimizer,
)


# Factory function for creating auto-optimizer instances
def get_auto_optimizer() -> AutoOptimizer:
    """Get an instance of AutoOptimizer."""
    return AutoOptimizer()
