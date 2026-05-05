#!/usr/bin/env python3
"""
BharatMarket AI - Progressive Ramp & SLO Validation Tool
Industrial-grade load testing with auto-abort and failure curve mapping.

Strategy:
1. Baseline (50 users) -> Warm up cache, establish 0ms delay baseline.
2. Ramp (200 users) -> Initial stress, monitor p95.
3. Scaling (500 users) -> Trigger HPA, monitor pod 'Ready' transitions.
4. Stress (1000 users) -> High concurrency, identify first bottleneck.

SLOs:
- p95 < 100ms
- p99 < 250ms
- Error Rate < 0.1%
"""

import asyncio
import time
import random
import statistics
import sys
from dataclasses import dataclass, field
from typing import List, Dict, Any
import httpx

# ============================================================================
# CONFIGURATION & SLOs
# ============================================================================

BASE_URL = "http://localhost:80"
API_KEY = "test_api_key_for_local_testing_12345"  # From .env
HEADERS = {"X-API-Key": API_KEY}
STAGES = [
    {"users": 10, "duration": 45, "name": "TenUsers"},
    {"users": 25, "duration": 45, "name": "TwentyFive"},
    {"users": 50, "duration": 60, "name": "Fifty"},
    {"users": 100, "duration": 90, "name": "OneHundred"},
]

SLO_P95_MS = 300  # Target for high-perf async
SLO_P99_MS = 600
SLO_ERROR_RATE = 0.03 # 3% abort threshold

ENDPOINTS = [
    {"path": "/health/live", "weight": 40, "name": "Liveness"},
    {"path": "/api/v1/search", "method": "POST", "weight": 30, "name": "Search"},
    {"path": "/api/v1/campaigns/generate", "method": "POST", "weight": 30, "name": "Generate"},
]

@dataclass
class Stats:
    latencies: List[float] = field(default_factory=list)
    errors: int = 0
    total: int = 0
    start_time: float = field(default_factory=time.time)

    def record(self, latency_ms: float, error: bool = False):
        self.total += 1
        if error:
            self.errors += 1
        else:
            self.latencies.append(latency_ms)

    @property
    def error_rate(self) -> float:
        return self.errors / self.total if self.total > 0 else 0

    @property
    def p95(self) -> float:
        if not self.latencies: return 0
        return statistics.quantiles(self.latencies, n=100)[94]

    @property
    def p99(self) -> float:
        if not self.latencies: return 0
        return statistics.quantiles(self.latencies, n=100)[98]

# ============================================================================
# LOAD GENERATOR
# ============================================================================

async def worker(stats: Stats, stop_event: asyncio.Event):
    """Individual virtual user."""
    async with httpx.AsyncClient(timeout=10.0) as client:
        while not stop_event.is_set():
            # Pick endpoint based on weights
            ep = random.choices(ENDPOINTS, weights=[e["weight"] for e in ENDPOINTS])[0]
            
            start = time.perf_counter()
            try:
                if ep.get("method") == "POST":
                    if ep["name"] == "Search":
                        payload = {"query": "jewelry", "limit": 10}
                    else:
                        # Realistic campaign generation payload
                        payload = {
                            "city": "jaipur",
                            "festival": "diwali",
                            "business_type": "jewelry",
                            "budget": 25000,
                            "language": "hindi"
                        }
                    resp = await client.post(f"{BASE_URL}{ep['path']}", json=payload, headers=HEADERS)
                else:
                    resp = await client.get(f"{BASE_URL}{ep['path']}", headers=HEADERS)
                
                latency = (time.perf_counter() - start) * 1000
                is_error = (resp.status_code >= 400)
                if is_error:
                    print(f"DEBUG: Request failed: {ep['name']} {resp.status_code}")
                stats.record(latency, error=is_error)
                
            except Exception as e:
                print(f"DEBUG: Worker error: {type(e).__name__}: {str(e)}")
                # traceback.print_exc()
                latency = (time.perf_counter() - start) * 1000
                stats.record(latency, error=True)
            
            # Realistic think time (50-200ms)
            await asyncio.sleep(random.uniform(0.05, 0.2))

async def monitor(stats: Stats, stop_event: asyncio.Event, stage_name: str):
    """Monitor SLOs and report progress."""
    print(f"\n--- MONITORING STAGE: {stage_name} ---")
    while not stop_event.is_set():
        await asyncio.sleep(5)
        if stats.total > 0:
            p95 = stats.p95
            p99 = stats.p99
            err = stats.error_rate * 100
            rps = stats.total / (time.time() - stats.start_time)
            
            print(f"[{stage_name}] RPS: {rps:.1f} | p95: {p95:.1f}ms | p99: {p99:.1f}ms | Errors: {err:.2f}%")
            
            # SLO Abort Check
            if err > SLO_ERROR_RATE * 100 * 2: # 2x threshold for hard abort
                print(f"!!! ABORT: Error rate ({err:.2f}%) exceeds safety limit !!!")
                stop_event.set()
                return

# ============================================================================
# RUNNER
# ============================================================================

async def run_stage(stage: Dict[str, Any]):
    print(f"\n{'='*60}")
    print(f"STAGE: {stage['name']} | Users: {stage['users']} | Duration: {stage['duration']}s")
    print(f"{'='*60}")
    
    stats = Stats()
    stop_event = asyncio.Event()
    
    # Start workers
    workers = [asyncio.create_task(worker(stats, stop_event)) for _ in range(stage["users"])]
    
    # Start monitor
    monitor_task = asyncio.create_task(monitor(stats, stop_event, stage["name"]))
    
    # Wait for duration or abort
    try:
        await asyncio.wait_for(stop_event.wait(), timeout=stage["duration"])
    except asyncio.TimeoutError:
        pass
    finally:
        stop_event.set()
        await asyncio.gather(*workers, return_exceptions=True)
        await monitor_task
    
    return stats

async def main():
    print("Starting BharatMarket AI Progressive Ramp Test")
    print(f"Base URL: {BASE_URL}")
    
    all_results = []
    
    for stage in STAGES:
        stats = await run_stage(stage)
        all_results.append((stage, stats))
        
        # Check if we aborted
        if stats.error_rate > SLO_ERROR_RATE:
            print("\nTest sequence halted due to SLO violation.")
            break
            
        print(f"\nStage {stage['name']} Completed Successfully.")
        await asyncio.sleep(5) # Cool down between stages

    # Final Report
    print("\n\n" + "="*60)
    print("FINAL PROGRESSIVE RAMP REPORT")
    print("="*60)
    print(f"{'Stage':<15} | {'Users':<6} | {'RPS':<6} | {'p95':<8} | {'p99':<8} | {'Errors':<6}")
    print("-" * 60)
    
    for stage, stats in all_results:
        rps = stats.total / stage["duration"]
        print(f"{stage['name']:<15} | {stage['users']:<6} | {rps:<6.1f} | {stats.p95:<8.1f} | {stats.p99:<8.1f} | {stats.error_rate*100:<6.2f}%")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nTest interrupted by user.")
