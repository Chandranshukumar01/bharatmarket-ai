"""
P4 SLA-Based Routing with Priority Queues

2026 P4: Enterprise-grade routing based on Service Level Agreements.
Different users get different performance guarantees and queue priorities.
"""

import logging
from typing import Dict, Any, Optional, List
from dataclasses import dataclass
from enum import Enum
import time
import json

logger = logging.getLogger(__name__)


class SLATier(Enum):
    """Service Level Agreement tiers."""
    BRONZE = "bronze"      # Free tier - best effort
    SILVER = "silver"      # Basic - 95th percentile < 30s
    GOLD = "gold"          # Pro - 95th percentile < 15s  
    PLATINUM = "platinum"  # Enterprise - 95th percentile < 5s


class QueuePriority(Enum):
    """Queue priority levels."""
    LOW = 1
    NORMAL = 2
    HIGH = 3
    CRITICAL = 4
    REALTIME = 5


@dataclass
class SLAConfig:
    """SLA configuration for each tier."""
    tier: SLATier
    max_response_time_p95: float  # seconds
    max_queue_time: float         # seconds in queue
    min_concurrency: int          # guaranteed workers
    max_concurrency: int          # maximum workers
    queue_priority: QueuePriority
    timeout_seconds: int          # request timeout
    retry_policy: str
    cost_multiplier: float        # cost factor vs base


# P4 SLA Configurations
SLA_CONFIGS = {
    SLATier.BRONZE: SLAConfig(
        tier=SLATier.BRONZE,
        max_response_time_p95=60.0,    # 1 minute
        max_queue_time=300.0,           # 5 minutes
        min_concurrency=0,
        max_concurrency=2,
        queue_priority=QueuePriority.LOW,
        timeout_seconds=600,            # 10 minutes
        retry_policy="exponential_backoff",
        cost_multiplier=0.5
    ),
    SLATier.SILVER: SLAConfig(
        tier=SLATier.SILVER,
        max_response_time_p95=30.0,    # 30 seconds
        max_queue_time=120.0,           # 2 minutes
        min_concurrency=1,
        max_concurrency=5,
        queue_priority=QueuePriority.NORMAL,
        timeout_seconds=300,            # 5 minutes
        retry_policy="exponential_backoff",
        cost_multiplier=1.0
    ),
    SLATier.GOLD: SLAConfig(
        tier=SLATier.GOLD,
        max_response_time_p95=15.0,    # 15 seconds
        max_queue_time=60.0,            # 1 minute
        min_concurrency=2,
        max_concurrency=10,
        queue_priority=QueuePriority.HIGH,
        timeout_seconds=180,            # 3 minutes
        retry_policy="linear_backoff",
        cost_multiplier=1.5
    ),
    SLATier.PLATINUM: SLAConfig(
        tier=SLATier.PLATINUM,
        max_response_time_p95=5.0,     # 5 seconds
        max_queue_time=30.0,            # 30 seconds
        min_concurrency=5,
        max_concurrency=20,
        queue_priority=QueuePriority.CRITICAL,
        timeout_seconds=60,             # 1 minute
        retry_policy="immediate",
        cost_multiplier=2.0
    ),
}


@dataclass
class RoutingDecision:
    """Routing decision for campaign request."""
    queue_name: str
    priority: int
    worker_pool: str
    timeout_seconds: int
    retry_count: int
    sla_tier: SLATier
    estimated_wait_time: float
    cost_multiplier: float


class SLARouter:
    """
    P4 SLA-based router for intelligent request routing.
    
    Makes routing decisions based on:
    - User SLA tier
    - Current system load
    - Queue depths
    - Performance requirements
    """
    
    def __init__(self, redis_client, tracer=None):
        self.redis_client = redis_client
        self.tracer = tracer
        self.sla_configs = SLA_CONFIGS
        
        # Queue mappings
        self.queue_mappings = {
            SLATier.BRONZE: {
                "campaigns": "campaigns_bronze",
                "validation": "validation_bronze", 
                "formatting": "formatting_bronze"
            },
            SLATier.SILVER: {
                "campaigns": "campaigns_silver",
                "validation": "validation_silver",
                "formatting": "formatting_silver"
            },
            SLATier.GOLD: {
                "campaigns": "campaigns_gold",
                "validation": "validation_gold",
                "formatting": "formatting_gold"
            },
            SLATier.PLATINUM: {
                "campaigns": "campaigns_platinum",
                "validation": "validation_platinum",
                "formatting": "formatting_platinum"
            }
        }
    
    async def determine_sla_tier(self, user_id: str, api_key: str = None, request_headers: Dict[str, str] = None) -> SLATier:
        """Determine SLA tier for user."""
        try:
            # Check API key patterns first
            if api_key:
                if "platinum" in api_key.lower() or "enterprise" in api_key.lower():
                    return SLATier.PLATINUM
                elif "gold" in api_key.lower() or "pro" in api_key.lower():
                    return SLATier.GOLD
                elif "silver" in api_key.lower() or "basic" in api_key.lower():
                    return SLATier.SILVER
            
            # Check request headers for SLA information
            if request_headers:
                sla_header = request_headers.get("X-SLA-Tier", "").lower()
                if sla_header in ["platinum", "gold", "silver", "bronze"]:
                    return SLATier(sla_header)
            
            # Check user preferences in Redis
            user_sla_key = f"sla:user:{user_id}"
            stored_tier = await self.redis_client.get(user_sla_key)
            if stored_tier:
                return SLATier(stored_tier)
            
            # Default to bronze
            return SLATier.BRONZE
            
        except Exception as e:
            logger.error(f"Error determining SLA tier: {e}")
            return SLATier.BRONZE
    
    async def route_campaign_request(
        self,
        user_id: str,
        campaign_data: Dict[str, Any],
        sla_tier: SLATier = None,
        api_key: str = None,
        request_headers: Dict[str, str] = None
    ) -> RoutingDecision:
        """Route campaign request based on SLA and system state."""
        
        if not sla_tier:
            sla_tier = await self.determine_sla_tier(user_id, api_key, request_headers)
        
        sla_config = self.sla_configs[sla_tier]
        
        if self.tracer:
            span = self.tracer.trace_campaign_generation(campaign_data)
            span.set_attribute("sla.tier", sla_tier.value)
            span.set_attribute("sla.priority", sla_config.queue_priority.value)
        
        try:
            # Check system load and adjust routing if needed
            system_load = await self._get_system_load()
            queue_depths = await self._get_queue_depths()
            
            # Determine optimal queue
            queue_name = await self._select_optimal_queue(
                sla_tier, "campaigns", queue_depths, system_load
            )
            
            # Calculate estimated wait time
            estimated_wait = await self._estimate_wait_time(queue_name, sla_config)
            
            # Check if SLA can be met
            if estimated_wait > sla_config.max_queue_time:
                logger.warning(f"SLA violation risk for {user_id}: wait {estimated_wait}s > limit {sla_config.max_queue_time}s")
                
                # Try to upgrade queue or warn user
                if sla_tier != SLATier.PLATINUM:
                    # Consider upgrading to higher tier queue
                    upgraded_tier = await self._consider_upgrade(sla_tier, queue_depths)
                    if upgraded_tier:
                        sla_tier = upgraded_tier
                        sla_config = self.sla_configs[sla_tier]
                        queue_name = await self._select_optimal_queue(
                            sla_tier, "campaigns", queue_depths, system_load
                        )
                        estimated_wait = await self._estimate_wait_time(queue_name, sla_config)
            
            # Create routing decision
            decision = RoutingDecision(
                queue_name=queue_name,
                priority=sla_config.queue_priority.value,
                worker_pool=f"{sla_tier.value}_workers",
                timeout_seconds=sla_config.timeout_seconds,
                retry_count=3 if sla_tier.value in ["gold", "platinum"] else 2,
                sla_tier=sla_tier,
                estimated_wait_time=estimated_wait,
                cost_multiplier=sla_config.cost_multiplier
            )
            
            # Track routing decision
            await self._track_routing_decision(user_id, decision)
            
            return decision
            
        except Exception as e:
            logger.error(f"Error routing campaign request: {e}")
            # Fallback to bronze routing
            return RoutingDecision(
                queue_name="campaigns_bronze",
                priority=QueuePriority.LOW.value,
                worker_pool="bronze_workers",
                timeout_seconds=600,
                retry_count=2,
                sla_tier=SLATier.BRONZE,
                estimated_wait_time=60.0,
                cost_multiplier=0.5
            )
    
    async def _select_optimal_queue(
        self,
        sla_tier: SLATier,
        task_type: str,
        queue_depths: Dict[str, int],
        system_load: float
    ) -> str:
        """Select optimal queue based on SLA and current load."""
        
        base_queue = self.queue_mappings[sla_tier][task_type]
        
        # If system is under low load, use dedicated queue
        if system_load < 0.7:
            return base_queue
        
        # Under high load, consider queue sharing for lower tiers
        if sla_tier in [SLATier.BRONZE, SLATier.SILVER] and system_load > 0.9:
            # Use shared queue to reduce resource fragmentation
            return f"{task_type}_shared"
        
        # Platinum and Gold always get dedicated queues
        return base_queue
    
    async def _estimate_wait_time(self, queue_name: str, sla_config: SLAConfig) -> float:
        """Estimate wait time for queue."""
        try:
            queue_depth = await self.redis_client.llen(queue_name)
            
            if queue_depth == 0:
                return 0.0
            
            # Simple estimation: average task time * queue position / workers
            avg_task_time = 15.0  # seconds (based on historical data)
            available_workers = max(1, sla_config.min_concurrency)
            
            estimated_wait = (queue_depth * avg_task_time) / available_workers
            return min(estimated_wait, sla_config.max_queue_time * 2)  # Cap at 2x SLA limit
            
        except Exception as e:
            logger.error(f"Error estimating wait time: {e}")
            return 30.0  # Conservative estimate
    
    async def _get_system_load(self) -> float:
        """Get current system load (0-1 scale)."""
        try:
            # Get CPU usage from Redis metrics
            cpu_key = "metrics:system:cpu_usage"
            cpu_usage = await self.redis_client.get(cpu_key)
            
            if cpu_usage:
                return float(cpu_usage) / 100.0
            
            # Fallback: estimate from queue depths
            queue_depths = await self._get_queue_depths()
            total_depth = sum(queue_depths.values())
            
            # Normalize to 0-1 scale (assuming 100 total tasks = high load)
            return min(total_depth / 100.0, 1.0)
            
        except Exception as e:
            logger.error(f"Error getting system load: {e}")
            return 0.5  # Assume medium load
    
    async def _get_queue_depths(self) -> Dict[str, int]:
        """Get current queue depths."""
        try:
            queue_names = [
                "campaigns_bronze", "campaigns_silver", "campaigns_gold", "campaigns_platinum",
                "validation_bronze", "validation_silver", "validation_gold", "validation_platinum",
                "formatting_bronze", "formatting_silver", "formatting_gold", "formatting_platinum"
            ]
            
            depths = {}
            for queue in queue_names:
                depth = await self.redis_client.llen(queue)
                depths[queue] = depth
            
            return depths
            
        except Exception as e:
            logger.error(f"Error getting queue depths: {e}")
            return {}
    
    async def _consider_upgrade(self, current_tier: SLATier, queue_depths: Dict[str, int]) -> Optional[SLATier]:
        """Consider upgrading to higher tier if SLA cannot be met."""
        try:
            # Check if higher tier queues have more capacity
            tier_order = [SLATier.BRONZE, SLATier.SILVER, SLATier.GOLD, SLATier.PLATINUM]
            current_index = tier_order.index(current_tier)
            
            for i in range(current_index + 1, len(tier_order)):
                candidate_tier = tier_order[i]
                candidate_queue = self.queue_mappings[candidate_tier]["campaigns"]
                
                if queue_depths.get(candidate_queue, 0) < queue_depths.get(self.queue_mappings[current_tier]["campaigns"], 0):
                    logger.info(f"Recommending upgrade from {current_tier.value} to {candidate_tier.value}")
                    return candidate_tier
            
            return None
            
        except Exception as e:
            logger.error(f"Error considering upgrade: {e}")
            return None
    
    async def _track_routing_decision(self, user_id: str, decision: RoutingDecision):
        """Track routing decision for analytics."""
        try:
            tracking_key = f"routing:decisions:{time.strftime('%Y-%m-%d')}"
            
            decision_data = {
                "user_id": user_id,
                "sla_tier": decision.sla_tier.value,
                "queue_name": decision.queue_name,
                "priority": decision.priority,
                "estimated_wait": decision.estimated_wait_time,
                "timestamp": time.time()
            }
            
            await self.redis_client.lpush(tracking_key, json.dumps(decision_data))
            await self.redis_client.expire(tracking_key, 7 * 24 * 3600)  # 7 days
            
        except Exception as e:
            logger.error(f"Error tracking routing decision: {e}")
    
    async def get_sla_metrics(self, sla_tier: SLATier, days: int = 7) -> Dict[str, Any]:
        """Get SLA performance metrics for tier."""
        try:
            # Get routing decisions for analysis
            tracking_key = f"routing:decisions:{time.strftime('%Y-%m-%d')}"
            decisions = await self.redis_client.lrange(tracking_key, 0, -1)
            
            tier_decisions = []
            for decision_json in decisions:
                try:
                    decision = json.loads(decision_json)
                    if decision.get("sla_tier") == sla_tier.value:
                        tier_decisions.append(decision)
                except:
                    continue
            
            if not tier_decisions:
                return {"error": "No data found"}
            
            # Calculate metrics
            total_requests = len(tier_decisions)
            avg_wait_time = sum(d["estimated_wait"] for d in tier_decisions) / total_requests
            
            sla_config = self.sla_configs[sla_tier]
            sla_met_pct = sum(1 for d in tier_decisions if d["estimated_wait"] <= sla_config.max_queue_time) / total_requests * 100
            
            return {
                "sla_tier": sla_tier.value,
                "total_requests": total_requests,
                "average_wait_time": avg_wait_time,
                "sla_target": sla_config.max_queue_time,
                "sla_met_percentage": sla_met_pct,
                "period_days": days
            }
            
        except Exception as e:
            logger.error(f"Error getting SLA metrics: {e}")
            return {"error": str(e)}
    
    async def update_user_sla(self, user_id: str, sla_tier: SLATier):
        """Update user's SLA tier."""
        try:
            user_sla_key = f"sla:user:{user_id}"
            await self.redis_client.setex(user_sla_key, 30 * 24 * 3600, sla_tier.value)  # 30 days
            logger.info(f"Updated SLA for user {user_id} to {sla_tier.value}")
            
        except Exception as e:
            logger.error(f"Error updating user SLA: {e}")


def create_sla_router(redis_client, tracer=None) -> SLARouter:
    """Create SLA router instance."""
    return SLARouter(redis_client, tracer)
