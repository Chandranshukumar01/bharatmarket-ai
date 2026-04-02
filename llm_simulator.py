#!/usr/bin/env python3
"""
REALISTIC LLM SIMULATOR
Simulates production LLM behavior with:
- Variable latency (2-30s)
- 10% timeout rate
- 5% malformed responses
- Variable output quality
"""

import asyncio
import random
import time
from dataclasses import dataclass
from typing import Optional
import logging

logger = logging.getLogger(__name__)

@dataclass
class SimulatedCampaignOutput:
    """Simulated LLM output with quality metrics."""
    whatsapp_text: str
    sms_text: str
    offer: str
    cta: str
    disclaimer: str = ""
    quality_score: float = 0.0  # 0-1
    latency: float = 0.0
    

class RealisticLLMSimulator:
    """
    Simulates real LLM behavior for production testing.
    
    Configuration based on typical production patterns:
    - Gemini 1.5 Flash: 2-8s typical, 30s timeout
    - GPT-4o-mini: 1-5s typical, 30s timeout
    - Failure modes: timeout, malformed JSON, partial output
    """
    
    def __init__(
        self,
        timeout_rate: float = 0.10,      # 10% timeout
        malformed_rate: float = 0.05,    # 5% malformed
        slow_rate: float = 0.15,          # 15% slow (10-20s)
        fast_rate: float = 0.30,          # 30% fast (1-3s)
        # Remaining 50% normal (3-8s)
    ):
        self.timeout_rate = timeout_rate
        self.malformed_rate = malformed_rate
        self.slow_rate = slow_rate
        self.fast_rate = fast_rate
        
        self.request_count = 0
        self.timeout_count = 0
        self.malformed_count = 0
        
    def with_structured_output(self, schema, method=None):
        """Mock the LangChain interface."""
        return self
    
    async def ainvoke(self, prompt: str) -> Optional[SimulatedCampaignOutput]:
        """
        Simulate LLM invocation with realistic behavior.
        """
        self.request_count += 1
        request_id = self.request_count
        
        start = time.time()
        
        # Determine behavior type
        roll = random.random()
        behavior = "normal"
        
        if roll < self.timeout_rate:
            behavior = "timeout"
        elif roll < self.timeout_rate + self.malformed_rate:
            behavior = "malformed"
        elif roll < self.timeout_rate + self.malformed_rate + self.slow_rate:
            behavior = "slow"
        elif roll < self.timeout_rate + self.malformed_rate + self.slow_rate + self.fast_rate:
            behavior = "fast"
        
        logger.info(f"Request #{request_id}: {behavior} behavior triggered")
        
        if behavior == "timeout":
            # Simulate hanging then timeout
            await asyncio.sleep(35)  # Longer than 30s timeout
            self.timeout_count += 1
            raise asyncio.TimeoutError(f"Simulated LLM timeout (35s)")
        
        elif behavior == "malformed":
            # Return malformed data
            self.malformed_count += 1
            await asyncio.sleep(random.uniform(2, 5))
            # Return object missing required fields
            return SimulatedCampaignOutput(
                whatsapp_text="",  # Empty = malformed
                sms_text="short", 
                offer="",  # Missing
                cta="Click",
                quality_score=0.1
            )
        
        elif behavior == "slow":
            # Slow but successful (10-20s)
            latency = random.uniform(10, 20)
            await asyncio.sleep(latency)
            
        elif behavior == "fast":
            # Fast (1-3s)
            latency = random.uniform(1, 3)
            await asyncio.sleep(latency)
            
        else:  # normal
            # Normal latency (3-8s)
            latency = random.uniform(3, 8)
            await asyncio.sleep(latency)
        
        actual_latency = time.time() - start
        
        # Generate realistic output
        output = self._generate_realistic_output(prompt, actual_latency)
        return output
    
    def _generate_realistic_output(self, prompt: str, latency: float) -> SimulatedCampaignOutput:
        """Generate realistic campaign content based on prompt."""
        
        # Parse prompt for context
        city = self._extract_from_prompt(prompt, ["Mumbai", "Delhi", "Bangalore", "Jaipur"]) or "City"
        festival = self._extract_from_prompt(prompt, ["Diwali", "Holi", "Eid", "Christmas"]) or "Festival"
        business = self._extract_from_prompt(prompt, ["Restaurant", "Jewelry", "Clothing", "Electronics"]) or "Store"
        
        # Quality varies with latency (slower sometimes = better, but not always)
        base_quality = 0.6 + (latency / 30) * 0.3 + random.uniform(-0.1, 0.1)
        quality_score = max(0.3, min(0.95, base_quality))
        
        # Generate content
        offer_templates = [
            f"🎉 {festival} Mega Sale! Up to 50% OFF",
            f"Exclusive {festival} Offer: Buy 1 Get 1 Free",
            f"{festival} Special: Flat 30% Discount",
            f"Celebrate {festival} with Special Deals!"
        ]
        
        offer = random.choice(offer_templates)
        
        whatsapp = (
            f"🎊 {festival} Sale at {business} in {city}!\n\n"
            f"{offer}\n\n"
            f"✨ Limited time offer\n"
            f"📞 Call now or visit us\n"
            f"Hurry! Offer valid till stocks last! 🛍️"
        )
        
        sms = f"{business}: {offer[:50]}. Visit us in {city}. T&C apply."
        
        return SimulatedCampaignOutput(
            whatsapp_text=whatsapp,
            sms_text=sms,
            offer=offer,
            cta="Shop Now" if random.random() > 0.3 else "Call Today",
            disclaimer="T&C apply. Valid till offer period.",
            quality_score=quality_score,
            latency=latency
        )
    
    def _extract_from_prompt(self, prompt: str, options: list) -> Optional[str]:
        """Extract keywords from prompt."""
        prompt_lower = prompt.lower()
        for option in options:
            if option.lower() in prompt_lower:
                return option
        return None
    
    def get_stats(self) -> dict:
        """Get simulation statistics."""
        if self.request_count == 0:
            return {}
        return {
            "total_requests": self.request_count,
            "timeouts": self.timeout_count,
            "malformed": self.malformed_count,
            "timeout_rate": self.timeout_count / self.request_count,
            "malformed_rate": self.malformed_count / self.request_count
        }


# Export for use in other tests
__all__ = ['RealisticLLMSimulator', 'SimulatedCampaignOutput']
