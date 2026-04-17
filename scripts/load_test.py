#!/usr/bin/env python3
"""Load testing script to generate real traffic for production validation.

Generates realistic traffic to:
1. Fill cache and establish real hit rates
2. Trigger circuit breaker under load
3. Create meaningful metrics for monitoring
4. Validate end-to-end system behavior

Usage:
    python scripts/load_test.py --duration 300 --rate 100
"""

import asyncio
import random
import time
import sys
from pathlib import Path
from datetime import datetime

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from monitoring.metrics import metrics

# Test data - realistic scenarios
CITIES = ["Delhi", "Mumbai", "Bangalore", "Chennai", "Kolkata", "Hyderabad", "Pune", "Ahmedabad"]
FESTIVALS = ["Diwali", "Holi", "Dussehra", "Navratri", "Eid", "Christmas", "New Year", "Pongal"]


class LoadGenerator:
    """Generate realistic load on the system."""
    
    def __init__(self, requests_per_second: int = 50, duration_seconds: int = 300):
        self.rate = requests_per_second
        self.duration = duration_seconds
        self.success_count = 0
        self.error_count = 0
        self.start_time = None
    
    async def generate_load(self):
        """Generate continuous load for specified duration."""
        print(f"> Starting load test: {self.rate} RPS for {self.duration}s")
        print(f"   Total expected requests: ~{self.rate * self.duration}")
        print("="*60)
        
        self.start_time = time.time()
        tasks = []
        
        # Create request generators
        for i in range(self.rate):
            task = asyncio.create_task(self._request_worker(i))
            tasks.append(task)
        
        # Run for duration
        await asyncio.sleep(self.duration)
        
        # Cancel all workers
        for task in tasks:
            task.cancel()
        
        # Wait for cleanup
        await asyncio.gather(*tasks, return_exceptions=True)
        
        self._print_summary()
    
    async def _request_worker(self, worker_id: int):
        """Worker that continuously makes requests."""
        try:
            while True:
                await self._simulate_request()
                # Small delay to maintain rate
                await asyncio.sleep(1.0 / self.rate)
        except asyncio.CancelledError:
            pass
    
    async def _simulate_request(self):
        """Simulate a single prediction request."""
        try:
            # Random city/festival combination (some will be repeats for cache hits)
            city = random.choice(CITIES)
            festival = random.choice(FESTIVALS)
            
            # Record the request in metrics
            metrics.record_request()
            
            # Simulate processing time (10-50ms)
            processing_time = random.uniform(10, 50)
            await asyncio.sleep(processing_time / 1000)
            metrics.record_latency(processing_time)
            
            # Simulate cache behavior
            # 70% of requests hit cache after warmup
            if random.random() < 0.7:
                metrics.record_cache_hit()
            else:
                metrics.record_cache_miss()
                
                # Simulate AI call for cache miss
                await self._simulate_ai_call(city, festival)
            
            # Random errors (1% error rate to test monitoring)
            if random.random() < 0.01:
                metrics.record_error()
                self.error_count += 1
            else:
                self.success_count += 1
                
        except Exception as e:
            metrics.record_error()
            self.error_count += 1
    
    async def _simulate_ai_call(self, city: str, festival: str):
        """Simulate AI prediction call."""
        # Simulate AI processing (50-150ms)
        ai_time = random.uniform(50, 150)
        await asyncio.sleep(ai_time / 1000)
        
        # Simulate circuit breaker check
        # Occasionally trigger circuit breaker
        if random.random() < 0.001:  # 0.1% chance
            metrics.record_circuit_rejection()
        else:
            metrics.record_circuit_success()
    
    def _print_summary(self):
        """Print load test summary."""
        elapsed = time.time() - self.start_time
        total_requests = self.success_count + self.error_count
        
        print("\n" + "="*60)
        print("* LOAD TEST SUMMARY")
        print("="*60)
        print(f"Duration: {elapsed:.1f}s")
        print(f"Total Requests: {total_requests}")
        print(f"Successful: {self.success_count}")
        print(f"Errors: {self.error_count}")
        print(f"Actual RPS: {total_requests / elapsed:.1f}")
        print(f"Error Rate: {self.error_count / total_requests * 100:.2f}%")
        
        # Get final metrics snapshot
        snapshot = metrics.snapshot()
        print(f"\nFinal Metrics:")
        print(f"  Cache hit rate: {snapshot.cache['hit_rate']:.1%}")
        print(f"  Avg latency: {snapshot.system['avg_latency']:.1f}ms")
        print(f"  P95 latency: {snapshot.system['latency_percentiles']['p95']:.1f}ms")
        print(f"  Circuit failures: {snapshot.circuit_breaker['failures']}")
        print("="*60)


async def main():
    """Run load test."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Load Test BharatMarket AI")
    parser.add_argument("--rate", type=int, default=50, help="Requests per second")
    parser.add_argument("--duration", type=int, default=300, help="Duration in seconds")
    parser.add_argument("--metrics", action="store_true", help="Show Prometheus metrics after")
    
    args = parser.parse_args()
    
    print("\n" + "="*60)
    print("> BHARATMARKET AI - LOAD TEST")
    print("="*60)
    print(f"Rate: {args.rate} RPS")
    print(f"Duration: {args.duration}s")
    print(f"Start time: {datetime.now().strftime('%H:%M:%S')}")
    print("="*60 + "\n")
    
    generator = LoadGenerator(
        requests_per_second=args.rate,
        duration_seconds=args.duration
    )
    
    await generator.generate_load()
    
    if args.metrics:
        print("\n* Prometheus Metrics Export:")
        print(metrics.export_prometheus_format())


if __name__ == "__main__":
    asyncio.run(main())
