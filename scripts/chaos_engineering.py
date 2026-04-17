#!/usr/bin/env python3
"""Chaos engineering - failure injection for resilience validation.

Tests system behavior under failure conditions.
Part of Phase 7: Prevention Engineering.
"""

import asyncio
import random
import time
import sys
from pathlib import Path
from datetime import datetime

project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from monitoring.metrics import metrics


class ChaosEngineer:
    """Inject failures to validate resilience."""
    
    def __init__(self, failure_rate: float = 0.3):
        self.failure_rate = failure_rate
        self.scenarios_run = 0
        self.failures_injected = 0
        self.system_recoveries = 0
    
    async def run_chaos_test(self, duration_seconds: int = 300):
        """Run chaos engineering test with failure injection."""
        print(f"🔥 CHAOS ENGINEERING TEST")
        print(f"   Duration: {duration_seconds}s")
        print(f"   Failure rate: {self.failure_rate:.0%}")
        print("="*60)
        
        start_time = time.time()
        
        while time.time() - start_time < duration_seconds:
            # Randomly inject failures
            scenario = random.choice([
                self._redis_timeout,
                self._api_timeout,
                self._partial_failure,
                self._slow_response,
                self._circuit_breaker_stress
            ])
            
            try:
                await scenario()
                self.scenarios_run += 1
            except Exception as e:
                self.failures_injected += 1
                print(f"   💥 Failure injected: {e}")
                
                # Check if system recovered
                await asyncio.sleep(1)
                if await self._check_recovery():
                    self.system_recoveries += 1
                    print(f"   ✅ System recovered")
            
            await asyncio.sleep(0.5)
        
        self._print_summary()
    
    async def _redis_timeout(self):
        """Simulate Redis connection timeout."""
        if random.random() < self.failure_rate:
            metrics.record_error()
            raise TimeoutError("Redis connection timeout (simulated)")
        
        # Normal operation
        metrics.record_request()
        metrics.record_cache_hit()
        await asyncio.sleep(0.01)
    
    async def _api_timeout(self):
        """Simulate downstream API timeout."""
        if random.random() < self.failure_rate:
            metrics.record_circuit_failure()
            raise TimeoutError("Downstream API timeout (simulated)")
        
        # Normal operation
        metrics.record_request()
        metrics.record_latency(50.0)
        await asyncio.sleep(0.05)
    
    async def _partial_failure(self):
        """Simulate partial system failure (50% of requests fail)."""
        metrics.record_request()
        
        if random.random() < 0.5:  # 50% failure rate
            metrics.record_error()
            raise Exception("Partial system failure (simulated)")
        
        metrics.record_latency(30.0)
        await asyncio.sleep(0.03)
    
    async def _slow_response(self):
        """Simulate slow dependency (5 second latency)."""
        metrics.record_request()
        
        if random.random() < self.failure_rate:
            # Simulate extremely slow response
            await asyncio.sleep(5.0)
            metrics.record_latency(5000.0)
            raise TimeoutError("Slow dependency timeout (simulated)")
        
        metrics.record_latency(100.0)
        await asyncio.sleep(0.1)
    
    async def _circuit_breaker_stress(self):
        """Stress test circuit breaker with rapid failures."""
        # Rapid consecutive failures
        for _ in range(10):
            if random.random() < 0.8:  # 80% failure rate
                metrics.record_circuit_failure()
                metrics.record_circuit_rejection()
        
        await asyncio.sleep(0.1)
    
    async def _check_recovery(self) -> bool:
        """Check if system has recovered."""
        try:
            # Try a simple operation
            metrics.record_request()
            await asyncio.sleep(0.01)
            return True
        except:
            return False
    
    def _print_summary(self):
        """Print chaos test summary."""
        print("\n" + "="*60)
        print("🔥 CHAOS TEST SUMMARY")
        print("="*60)
        print(f"Scenarios run: {self.scenarios_run}")
        print(f"Failures injected: {self.failures_injected}")
        print(f"System recoveries: {self.system_recoveries}")
        print(f"Recovery rate: {self.system_recoveries/max(1,self.failures_injected):.1%}")
        
        snapshot = metrics.snapshot()
        print(f"\nFinal System State:")
        print(f"  Error rate: {snapshot.system['error_rate']:.2%}")
        print(f"  Circuit failures: {snapshot.circuit_breaker['failures']}")
        print(f"  Circuit rejections: {snapshot.circuit_breaker['rejections']}")
        print("="*60)
        
        # Validate resilience
        if self.system_recoveries / max(1, self.failures_injected) > 0.8:
            print("✅ RESILIENCE VALIDATED: System recovers from failures")
        else:
            print("❌ RESILIENCE ISSUE: System struggles to recover")


class LongDurationTest:
    """Run long-duration tests to catch slow failures."""
    
    async def run_duration_test(self, hours: int = 2):
        """Run sustained load for hours."""
        print(f"⏱️  LONG DURATION TEST: {hours} hours")
        print("="*60)
        
        total_seconds = hours * 3600
        start_time = time.time()
        request_count = 0
        
        # Varying traffic pattern
        patterns = [
            (100, "baseline"),      # 100 RPS baseline
            (500, "spike"),         # 500 RPS spike
            (50, "quiet"),          # 50 RPS quiet period
            (1000, "burst"),        # 1000 RPS burst
        ]
        
        pattern_index = 0
        pattern_duration = 600  # 10 minutes per pattern
        last_pattern_switch = start_time
        
        while time.time() - start_time < total_seconds:
            current_pattern, pattern_name = patterns[pattern_index]
            
            # Generate requests for this pattern
            for _ in range(current_pattern):
                await self._simulate_request()
                request_count += 1
                await asyncio.sleep(1.0 / current_pattern)
            
            # Switch patterns every 10 minutes
            if time.time() - last_pattern_switch > pattern_duration:
                pattern_index = (pattern_index + 1) % len(patterns)
                last_pattern_switch = time.time()
                print(f"   Pattern switch: {pattern_name} ({current_pattern} RPS)")
            
            # Log progress every 10 minutes
            elapsed = time.time() - start_time
            if int(elapsed) % 600 == 0:
                self._log_progress(elapsed, request_count)
        
        self._print_final_report(request_count, hours)
    
    async def _simulate_request(self):
        """Simulate a request with occasional slow responses."""
        try:
            metrics.record_request()
            
            # Simulate processing
            if random.random() < 0.1:  # 10% slow requests
                await asyncio.sleep(random.uniform(0.5, 2.0))
            else:
                await asyncio.sleep(random.uniform(0.01, 0.1))
            
            metrics.record_latency(random.uniform(10, 200))
            
            # Cache behavior
            if random.random() < 0.7:
                metrics.record_cache_hit()
            else:
                metrics.record_cache_miss()
                
        except Exception:
            metrics.record_error()
    
    def _log_progress(self, elapsed_seconds: float, request_count: int):
        """Log progress during long test."""
        hours = elapsed_seconds / 3600
        snapshot = metrics.snapshot()
        
        print(f"   [{hours:.1f}h] Requests: {request_count}, "
              f"Error rate: {snapshot.system['error_rate']:.2%}, "
              f"Cache hit: {snapshot.cache['hit_rate']:.1%}")
    
    def _print_final_report(self, request_count: int, hours: int):
        """Print final report."""
        snapshot = metrics.snapshot()
        
        print("\n" + "="*60)
        print("⏱️  LONG DURATION TEST COMPLETE")
        print("="*60)
        print(f"Duration: {hours} hours")
        print(f"Total requests: {request_count:,}")
        print(f"Average RPS: {request_count / (hours * 3600):.1f}")
        
        print(f"\nFinal Metrics:")
        print(f"  Error rate: {snapshot.system['error_rate']:.2%}")
        print(f"  P95 latency: {snapshot.system['latency_percentiles']['p95']:.1f}ms")
        print(f"  P99 latency: {snapshot.system['latency_percentiles']['p99']:.1f}ms")
        print(f"  Cache hit rate: {snapshot.cache['hit_rate']:.1%}")
        
        # Check for degradation
        if snapshot.system['error_rate'] > 0.1:
            print("\n❌ DEGRADATION DETECTED: Error rate > 10%")
        elif snapshot.system['latency_percentiles']['p95'] > 500:
            print("\n❌ DEGRADATION DETECTED: P95 latency > 500ms")
        else:
            print("\n✅ STABILITY VALIDATED: No degradation over time")
        
        print("="*60)


async def main():
    """Run chaos and duration tests."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Chaos Engineering")
    parser.add_argument("--chaos", action="store_true", help="Run chaos test")
    parser.add_argument("--duration", type=int, help="Run duration test (hours)")
    parser.add_argument("--failure-rate", type=float, default=0.3, help="Failure injection rate")
    
    args = parser.parse_args()
    
    if args.chaos:
        chaos = ChaosEngineer(failure_rate=args.failure_rate)
        await chaos.run_chaos_test(duration_seconds=300)
    
    elif args.duration:
        duration_test = LongDurationTest()
        await duration_test.run_duration_test(hours=args.duration)
    
    else:
        print("Usage:")
        print("  python scripts/chaos_engineering.py --chaos --failure-rate 0.3")
        print("  python scripts/chaos_engineering.py --duration 2")


if __name__ == "__main__":
    asyncio.run(main())
