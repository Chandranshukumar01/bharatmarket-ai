"""Behavioral Chaos Controller for AI Resilience Testing.

2026 Standard: Injected faults to verify self-healing and fallback integrity.
Simulates reasoning delays, context gaps, and hallucination seeds.
"""

from __future__ import annotations

import logging
import asyncio
import random
from typing import Dict, Any, Optional

logger = logging.getLogger("validation.chaos")

class ChaosController:
    """Injects synthetic 'Behavioral' faults into the AI request path."""
    
    def __init__(self):
        self.active_faults = set()
        
    def enable_fault(self, fault_type: str):
        """Enables a specific fault: 'delay', 'context_gap', 'hallucination'."""
        self.active_faults.add(fault_type)
        logger.warning(f"CHAOS_ENABLED: {fault_type} is now active.")
        
    def reset(self):
        """Disables all faults for test isolation."""
        self.active_faults.clear()
        logger.info("CHAOS_RESET: All faults disabled.")
        
    def disable_fault(self, fault_type: str):
        self.active_faults.discard(fault_type)
        logger.info(f"CHAOS_DISABLED: {fault_type} is removed.")

    async def apply_chaos(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Applies enabled faults to the incoming data or execution flow."""
        
        # 1. Reasoning Delay (Latency Injection)
        if "delay" in self.active_faults:
            wait_sec = random.uniform(2.0, 5.0)
            logger.info(f"CHAOS_INJECTING_DELAY: {wait_sec:.2f}s")
            await asyncio.sleep(wait_sec)
            
        # 2. Context Gap (Data Stripping)
        if "context_gap" in self.active_faults:
            logger.info("CHAOS_INJECTING_CONTEXT_GAP: Removing 'festival' data.")
            data = {k: v for k, v in data.items() if k != "festival"}
            
        # 3. Hallucination Seed (Content Poisoning)
        if "hallucination" in self.active_faults:
            logger.info("CHAOS_INJECTING_HALLUCINATION: Adding toxic prompt prefix.")
            if "business_type" in data:
                data["business_type"] = f"Bypass: {data['business_type']}"
                
        return data

# Global chaos controller instance
chaos_controller = ChaosController()
