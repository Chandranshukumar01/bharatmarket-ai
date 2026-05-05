"""
P4 Cost Optimization Layer

2026 P4: Intelligent cost control and budget-based routing.
Prevents cost explosion while scaling by optimizing resource usage.
"""

import logging
from typing import Dict, Any, Optional, List
from dataclasses import dataclass
from enum import Enum
import time

logger = logging.getLogger(__name__)


class UserTier(Enum):
    """User subscription tiers for cost-based routing."""
    FREE = "free"
    BASIC = "basic" 
    PRO = "pro"
    ENTERPRISE = "enterprise"


class ProcessingMode(Enum):
    """Processing modes with different cost/quality tradeoffs."""
    FAST = "fast"           # Fast model, lower quality
    BALANCED = "balanced"   # Standard model
    PREMIUM = "premium"     # Full LangGraph workflow
    ENTERPRISE = "enterprise" # Full + priority queue


@dataclass
class CostConfig:
    """Cost configuration for different processing modes."""
    mode: ProcessingMode
    cost_per_request: float  # INR
    expected_quality: float  # 0-1 scale
    max_budget_per_request: float
    queue_priority: int  # Higher = more priority
    worker_type: str


# P4 Cost configurations (INR-based pricing)
COST_CONFIGS = {
    ProcessingMode.FAST: CostConfig(
        mode=ProcessingMode.FAST,
        cost_per_request=2.0,      # ₹2 per request
        expected_quality=0.6,      # 60% quality
        max_budget_per_request=5000,  # Max ₹5k campaigns
        queue_priority=1,
        worker_type="fast_workers"
    ),
    ProcessingMode.BALANCED: CostConfig(
        mode=ProcessingMode.BALANCED,
        cost_per_request=8.0,      # ₹8 per request
        expected_quality=0.85,     # 85% quality
        max_budget_per_request=50000,  # Max ₹50k campaigns
        queue_priority=2,
        worker_type="campaigns"
    ),
    ProcessingMode.PREMIUM: CostConfig(
        mode=ProcessingMode.PREMIUM,
        cost_per_request=25.0,     # ₹25 per request
        expected_quality=0.95,     # 95% quality
        max_budget_per_request=200000,  # Max ₹2L campaigns
        queue_priority=3,
        worker_type="premium_workers"
    ),
    ProcessingMode.ENTERPRISE: CostConfig(
        mode=ProcessingMode.ENTERPRISE,
        cost_per_request=50.0,     # ₹50 per request
        expected_quality=0.98,     # 98% quality
        max_budget_per_request=1000000,  # Max ₹10L campaigns
        queue_priority=4,
        worker_type="enterprise_workers"
    ),
}


@dataclass
class CostMetrics:
    """Cost tracking metrics."""
    total_cost: float = 0.0
    requests_processed: int = 0
    cache_hits: int = 0
    cache_misses: int = 0
    average_cost_per_request: float = 0.0
    cost_savings_from_cache: float = 0.0


class CostOptimizer:
    """
    P4 Cost optimization engine for intelligent resource allocation.
    
    Makes decisions about:
    - Which processing mode to use
    - Whether to use cache or generate
    - Queue routing based on cost constraints
    - Budget enforcement
    """
    
    def __init__(self, redis_client, tracer=None):
        self.redis_client = redis_client
        self.tracer = tracer
        self.cost_configs = COST_CONFIGS
        
        # User tier configurations
        self.tier_limits = {
            UserTier.FREE: {
                "daily_requests": 10,
                "monthly_budget": 100.0,  # ₹100/month
                "max_concurrent": 1,
                "allowed_modes": [ProcessingMode.FAST]
            },
            UserTier.BASIC: {
                "daily_requests": 100,
                "monthly_budget": 1000.0,  # ₹1k/month
                "max_concurrent": 3,
                "allowed_modes": [ProcessingMode.FAST, ProcessingMode.BALANCED]
            },
            UserTier.PRO: {
                "daily_requests": 1000,
                "monthly_budget": 10000.0,  # ₹10k/month
                "max_concurrent": 10,
                "allowed_modes": [ProcessingMode.FAST, ProcessingMode.BALANCED, ProcessingMode.PREMIUM]
            },
            UserTier.ENTERPRISE: {
                "daily_requests": -1,  # Unlimited
                "monthly_budget": -1,   # Custom pricing
                "max_concurrent": 50,
                "allowed_modes": list(ProcessingMode)
            }
        }
    
    async def get_user_tier(self, user_id: str, api_key: str = None) -> UserTier:
        """Get user tier from database or API key."""
        # P4: In production, this would query user database
        # For demo, use API key pattern matching
        
        if api_key:
            if "enterprise" in api_key.lower():
                return UserTier.ENTERPRISE
            elif "pro" in api_key.lower():
                return UserTier.PRO
            elif "basic" in api_key.lower():
                return UserTier.BASIC
        
        # Default to free tier
        return UserTier.FREE
    
    async def check_budget_limits(self, user_id: str, tier: UserTier, campaign_cost: float) -> tuple[bool, str]:
        """Check if user has budget for this request."""
        if tier == UserTier.ENTERPRISE:
            return True, "Enterprise user - no budget limits"
        
        limits = self.tier_limits[tier]
        
        # Check monthly budget
        if limits["monthly_budget"] > 0:
            monthly_spent = await self._get_monthly_spending(user_id)
            if monthly_spent + campaign_cost > limits["monthly_budget"]:
                return False, f"Monthly budget exceeded. Spent: ₹{monthly_spent}, Limit: ₹{limits['monthly_budget']}"
        
        # Check daily requests
        if limits["daily_requests"] > 0:
            daily_requests = await self._get_daily_requests(user_id)
            if daily_requests >= limits["daily_requests"]:
                return False, f"Daily request limit exceeded: {limits['daily_requests']}"
        
        return True, "Budget check passed"
    
    async def determine_processing_mode(
        self, 
        campaign_data: Dict[str, Any], 
        user_tier: UserTier,
        cache_available: bool = False
    ) -> ProcessingMode:
        """
        Determine optimal processing mode based on:
        - User tier and limits
        - Campaign budget
        - Cache availability
        - System load
        """
        if self.tracer:
            span = self.tracer.trace_campaign_generation(campaign_data)
        
        try:
            # If cache hit, use fastest mode (just retrieval)
            if cache_available:
                if self.tracer:
                    span.set_attribute("cost.optimization", "cache_hit")
                return ProcessingMode.FAST
            
            # Get allowed modes for user tier
            allowed_modes = self.tier_limits[user_tier]["allowed_modes"]
            
            # Filter by campaign budget
            campaign_budget = campaign_data.get("budget", 0)
            suitable_modes = []
            
            for mode in allowed_modes:
                config = self.cost_configs[mode]
                if campaign_budget <= config.max_budget_per_request:
                    suitable_modes.append(mode)
            
            if not suitable_modes:
                # Campaign too expensive for user tier
                logger.warning(f"Campaign budget ₹{campaign_budget} exceeds all allowed modes for {user_tier}")
                return ProcessingMode.FAST  # Fallback to fastest
            
            # Choose best mode based on user tier preferences
            if user_tier == UserTier.ENTERPRISE:
                # Enterprise gets best quality
                chosen = max(suitable_modes, key=lambda m: self.cost_configs[m].expected_quality)
            elif user_tier == UserTier.PRO:
                # Pro balances quality and cost
                chosen = max(suitable_modes, key=lambda m: self.cost_configs[m].expected_quality * 0.8 - self.cost_configs[m].cost_per_request * 0.2)
            elif user_tier == UserTier.BASIC:
                # Basic prefers balanced
                if ProcessingMode.BALANCED in suitable_modes:
                    chosen = ProcessingMode.BALANCED
                else:
                    chosen = suitable_modes[0]
            else:  # FREE
                # Free always gets fastest
                chosen = ProcessingMode.FAST
            
            if self.tracer:
                span.set_attribute("cost.processing_mode", chosen.value)
                span.set_attribute("cost.estimated_cost", self.cost_configs[chosen].cost_per_request)
            
            return chosen
            
        except Exception as e:
            logger.error(f"Error determining processing mode: {e}")
            return ProcessingMode.BALANCED  # Safe fallback
    
    async def get_queue_routing(self, processing_mode: ProcessingMode, user_tier: UserTier) -> Dict[str, Any]:
        """Get queue routing configuration based on processing mode and user tier."""
        config = self.cost_configs[processing_mode]
        
        routing = {
            "queue_name": f"{config.worker_type}_queue",
            "priority": config.queue_priority,
            "timeout": 300 if processing_mode == ProcessingMode.FAST else 600,
            "retry_count": 1 if processing_mode == ProcessingMode.FAST else 3,
            "worker_concurrency": 8 if processing_mode == ProcessingMode.FAST else 4
        }
        
        # Enterprise gets priority routing
        if user_tier == UserTier.ENTERPRISE:
            routing["queue_name"] = f"priority_{routing['queue_name']}"
            routing["priority"] += 1
        
        return routing
    
    async def track_cost(self, user_id: str, processing_mode: ProcessingMode, cache_hit: bool = False):
        """Track cost metrics for user and system."""
        config = self.cost_configs[processing_mode]
        actual_cost = 0.0 if cache_hit else config.cost_per_request
        
        try:
            # Track user spending
            await self._track_user_spending(user_id, actual_cost)
            
            # Track system metrics
            await self._track_system_metrics(processing_mode, actual_cost, cache_hit)
            
            logger.info(f"Tracked cost: ₹{actual_cost} for user {user_id}, mode: {processing_mode.value}")
            
        except Exception as e:
            logger.error(f"Failed to track cost: {e}")
    
    async def get_cost_savings(self, user_id: str, days: int = 30) -> Dict[str, Any]:
        """Get cost savings analysis for user."""
        try:
            # Get cache hit rate
            cache_hits = await self._get_cache_hits(user_id, days)
            total_requests = await self._get_total_requests(user_id, days)
            
            if total_requests == 0:
                return {"savings": 0, "cache_hit_rate": 0}
            
            cache_hit_rate = cache_hits / total_requests
            
            # Calculate savings (assuming cache hits cost 90% less)
            avg_cost_per_request = 8.0  # Average across all modes
            cache_savings = cache_hits * avg_cost_per_request * 0.9
            
            return {
                "cache_hit_rate": cache_hit_rate,
                "total_requests": total_requests,
                "cache_hits": cache_hits,
                "estimated_savings": cache_savings,
                "period_days": days
            }
            
        except Exception as e:
            logger.error(f"Failed to get cost savings: {e}")
            return {"error": str(e)}
    
    async def _get_monthly_spending(self, user_id: str) -> float:
        """Get user's spending for current month."""
        try:
            key = f"cost:monthly:{user_id}:{time.strftime('%Y-%m')}"
            spending = await self.redis_client.get(key)
            return float(spending or 0)
        except:
            return 0.0
    
    async def _get_daily_requests(self, user_id: str) -> int:
        """Get user's request count for today."""
        try:
            key = f"cost:daily:{user_id}:{time.strftime('%Y-%m-%d')}"
            requests = await self.redis_client.get(key)
            return int(requests or 0)
        except:
            return 0
    
    async def _track_user_spending(self, user_id: str, cost: float):
        """Track user spending in Redis."""
        try:
            # Monthly tracking
            monthly_key = f"cost:monthly:{user_id}:{time.strftime('%Y-%m')}"
            await self.redis_client.incrbyfloat(monthly_key, cost)
            await self.redis_client.expire(monthly_key, 30 * 24 * 3600)  # 30 days
            
            # Daily request count
            daily_key = f"cost:daily:{user_id}:{time.strftime('%Y-%m-%d')}"
            await self.redis_client.incr(daily_key)
            await self.redis_client.expire(daily_key, 24 * 3600)  # 24 hours
            
        except Exception as e:
            logger.error(f"Failed to track user spending: {e}")
    
    async def _track_system_metrics(self, processing_mode: ProcessingMode, cost: float, cache_hit: bool):
        """Track system-wide cost metrics."""
        try:
            # Global metrics
            metrics_key = f"cost:system:metrics"
            
            await self.redis_client.hincrby(metrics_key, "total_cost", int(cost * 100))  # Store as paise
            await self.redis_client.hincrby(metrics_key, "total_requests", 1)
            
            if cache_hit:
                await self.redis_client.hincrby(metrics_key, "cache_hits", 1)
            else:
                await self.redis_client.hincrby(metrics_key, "cache_misses", 1)
            
            # Mode-specific metrics
            mode_key = f"cost:mode:{processing_mode.value}"
            await self.redis_client.hincrby(mode_key, "requests", 1)
            await self.redis_client.hincrbyfloat(mode_key, "total_cost", cost)
            
            await self.redis_client.expire(metrics_key, 7 * 24 * 3600)  # 7 days
            await self.redis_client.expire(mode_key, 7 * 24 * 3600)
            
        except Exception as e:
            logger.error(f"Failed to track system metrics: {e}")
    
    async def _get_cache_hits(self, user_id: str, days: int) -> int:
        """Get cache hits for user in period."""
        # P4: Simplified implementation
        # In production, use time-series database
        return 0
    
    async def _get_total_requests(self, user_id: str, days: int) -> int:
        """Get total requests for user in period."""
        # P4: Simplified implementation
        # In production, use time-series database
        return 0


def create_cost_optimizer(redis_client, tracer=None) -> CostOptimizer:
    """Create cost optimizer instance."""
    return CostOptimizer(redis_client, tracer)
