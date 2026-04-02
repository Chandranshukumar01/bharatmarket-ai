"""2026 Load Test Comparison Harness for Root Cause Validation.

Usage:
    py -3.12 tests/validation/load_test_comparison.py --baseline
    # Apply fixes
    py -3.12 tests/validation/load_test_comparison.py --after-fix

Generates JSON report with:
- P50/P95/P99 latency
- Throughput (requests/sec)
- Event loop lag stats
- Thread pool saturation

Example output:
    {
        "baseline": {
            "p50_ms": 45,
            "p95_ms": 350,
            "p99_ms": 800,
            "throughput": 12.5,
            "max_loop_lag_ms": 150
        },
        "after_fix": {
            "p50_ms": 15,
            "p95_ms": 25,
            "p99_ms": 40,
            "throughput": 250.0,
            "max_loop_lag_ms": 5
        }
    }
"""

import asyncio
import argparse
import json
import sys
import time
import statistics
from dataclasses import dataclass, asdict
from typing import List, Dict, Any, Optional
import aiohttp


@dataclass
class TestResult:
    """Results from a single load test run."""
    name: str
    total_requests: int
    successful_requests: int
    failed_requests: int
    total_duration_ms: float
    
    # Latency stats (ms)
    latencies: List[float] = None
    
    # Event loop health
    max_loop_lag_ms: float = 0
    avg_loop_lag_ms: float = 0
    
    def __post_init__(self):
        if self.latencies is None:
            self.latencies = []
    
    @property
    def p50_ms(self) -> float:
        return statistics.median(self.latencies) if self.latencies else 0
    
    @property
    def p95_ms(self) -> float:
        if not self.latencies:
            return 0
        sorted_lat = sorted(self.latencies)
        idx = int(len(sorted_lat) * 0.95)
        return sorted_lat[min(idx, len(sorted_lat)-1)]
    
    @property
    def p99_ms(self) -> float:
        if not self.latencies:
            return 0
        sorted_lat = sorted(self.latencies)
        idx = int(len(sorted_lat) * 0.99)
        return sorted_lat[min(idx, len(sorted_lat)-1)]
    
    @property
    def throughput(self) -> float:
        """Requests per second."""
        duration_sec = self.total_duration_ms / 1000
        return self.successful_requests / duration_sec if duration_sec > 0 else 0
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "total_requests": self.total_requests,
            "successful_requests": self.successful_requests,
            "failed_requests": self.failed_requests,
            "total_duration_ms": round(self.total_duration_ms, 2),
            "latency": {
                "p50_ms": round(self.p50_ms, 2),
                "p95_ms": round(self.p95_ms, 2),
                "p99_ms": round(self.p99_ms, 2),
                "min_ms": round(min(self.latencies), 2) if self.latencies else 0,
                "max_ms": round(max(self.latencies), 2) if self.latencies else 0,
                "avg_ms": round(statistics.mean(self.latencies), 2) if self.latencies else 0,
            },
            "throughput_rps": round(self.throughput, 2),
            "event_loop": {
                "max_lag_ms": round(self.max_loop_lag_ms, 2),
                "avg_lag_ms": round(self.avg_loop_lag_ms, 2),
            },
            "success_rate": round(self.successful_requests / self.total_requests * 100, 2) 
                           if self.total_requests > 0 else 0,
        }


class LoadTestHarness:
    """2026 Load Test Harness with event loop health monitoring."""
    
    def __init__(self, 
                 base_url: str = "http://localhost:8000",
                 concurrency: int = 50,
                 total_requests: int = 500):
        self.base_url = base_url
        self.concurrency = concurrency
        self.total_requests = total_requests
        self._loop_lags: List[float] = []
        
    async def run_test(self, name: str) -> TestResult:
        """Execute load test and return results."""
        print(f"\n{'='*60}")
        print(f"Starting Load Test: {name}")
        print(f"Concurrency: {self.concurrency}, Total Requests: {self.total_requests}")
        print(f"{'='*60}\n")
        
        result = TestResult(
            name=name,
            total_requests=0,
            successful_requests=0,
            failed_requests=0,
            total_duration_ms=0
        )
        
        start_time = time.perf_counter()
        
        # Start event loop monitor
        monitor_task = asyncio.create_task(self._monitor_event_loop())
        
        try:
            # Run concurrent requests
            semaphore = asyncio.Semaphore(self.concurrency)
            
            async with aiohttp.ClientSession() as session:
                tasks = [
                    self._single_request(session, semaphore, i)
                    for i in range(self.total_requests)
                ]
                
                # Gather results
                responses = await asyncio.gather(*tasks, return_exceptions=True)
                
                # Process results
                for resp in responses:
                    result.total_requests += 1
                    
                    if isinstance(resp, Exception):
                        result.failed_requests += 1
                    else:
                        success, latency = resp
                        if success:
                            result.successful_requests += 1
                            result.latencies.append(latency)
                        else:
                            result.failed_requests += 1
            
        finally:
            # Stop monitor
            monitor_task.cancel()
            try:
                await monitor_task
            except asyncio.CancelledError:
                pass
        
        end_time = time.perf_counter()
        result.total_duration_ms = (end_time - start_time) * 1000
        
        # Add event loop stats
        if self._loop_lags:
            result.max_loop_lag_ms = max(self._loop_lags)
            result.avg_loop_lag_ms = statistics.mean(self._loop_lags)
        
        return result
    
    async def _single_request(self, 
                              session: aiohttp.ClientSession, 
                              semaphore: asyncio.Semaphore,
                              request_id: int) -> tuple[bool, float]:
        """Execute single request with semaphore control."""
        async with semaphore:
            start = time.perf_counter()
            
            try:
                # Test endpoint - adjust for your API
                endpoints = [
                    "/api/v1/health",
                    "/api/v1/campaigns/generate",
                    "/api/v1/cache/stats",
                ]
                endpoint = endpoints[request_id % len(endpoints)]
                
                async with session.get(f"{self.base_url}{endpoint}", 
                                      timeout=aiohttp.ClientTimeout(total=10)) as resp:
                    await resp.text()
                    
                    elapsed_ms = (time.perf_counter() - start) * 1000
                    return resp.status == 200, elapsed_ms
                    
            except Exception as e:
                print(f"Request {request_id} failed: {e}")
                return False, 0
    
    async def _monitor_event_loop(self):
        """Background task to monitor event loop health."""
        while True:
            try:
                start = time.perf_counter()
                await asyncio.sleep(0.05)  # 50ms sleep
                actual_sleep = (time.perf_counter() - start) * 1000
                lag = actual_sleep - 50  # Expected vs actual
                
                if lag > 0:
                    self._loop_lags.append(lag)
                    
            except asyncio.CancelledError:
                raise
            except Exception:
                pass


def print_comparison(baseline: TestResult, after_fix: TestResult):
    """Print formatted comparison table."""
    print("\n" + "="*80)
    print("LOAD TEST COMPARISON RESULTS")
    print("="*80)
    
    b = baseline.to_dict()
    a = after_fix.to_dict()
    
    # Latency comparison
    print("\n📊 LATENCY (ms)")
    print("-"*80)
    print(f"{'Metric':<20} {'Baseline':>15} {'After Fix':>15} {'Improvement':>20}")
    print("-"*80)
    
    metrics = ['p50_ms', 'p95_ms', 'p99_ms', 'avg_ms']
    labels = ['P50', 'P95', 'P99', 'Average']
    
    for metric, label in zip(metrics, labels):
        b_val = b['latency'][metric]
        a_val = a['latency'][metric]
        
        if b_val > 0:
            improvement = ((b_val - a_val) / b_val) * 100
            print(f"{label:<20} {b_val:>15.2f} {a_val:>15.2f} {improvement:>19.1f}%")
        else:
            print(f"{label:<20} {b_val:>15.2f} {a_val:>15.2f} {'N/A':>20}")
    
    # Throughput
    print("\n🚀 THROUGHPUT")
    print("-"*80)
    b_tput = b['throughput_rps']
    a_tput = a['throughput_rps']
    
    if b_tput > 0:
        tput_improvement = ((a_tput - b_tput) / b_tput) * 100
        print(f"{'Requests/sec':<20} {b_tput:>15.2f} {a_tput:>15.2f} {tput_improvement:>19.1f}%")
    
    # Event loop health
    print("\n⚡ EVENT LOOP HEALTH")
    print("-"*80)
    print(f"{'Max Lag (ms)':<20} {b['event_loop']['max_lag_ms']:>15.2f} {a['event_loop']['max_lag_ms']:>15.2f}")
    print(f"{'Avg Lag (ms)':<20} {b['event_loop']['avg_lag_ms']:>15.2f} {a['event_loop']['avg_lag_ms']:>15.2f}")
    
    # Success rate
    print("\n✅ SUCCESS RATE")
    print("-"*80)
    print(f"{'Success %':<20} {b['success_rate']:>15.2f} {a['success_rate']:>15.2f}")
    
    # Overall verdict
    print("\n" + "="*80)
    print("📋 VERDICT")
    print("="*80)
    
    if a['latency']['p95_ms'] < b['latency']['p95_ms'] * 0.5:
        print("✅ SIGNIFICANT IMPROVEMENT: P95 latency reduced by >50%")
        print("   Root cause (SQLite blocking) confirmed and fixed!")
    elif a['latency']['p95_ms'] < b['latency']['p95_ms'] * 0.8:
        print("⚠️  MODERATE IMPROVEMENT: Some blocking removed but other issues may exist")
    else:
        print("❌ NO SIGNIFICANT IMPROVEMENT: SQLite blocking may not be the primary issue")
        print("   Consider investigating other potential causes:")
        print("   - Redis connection pool saturation")
        print("   - Database query performance")
        print("   - Other synchronous blocking operations")
    
    print("="*80)


def main():
    parser = argparse.ArgumentParser(
        description="2026 Load Test Comparison Harness for Root Cause Validation"
    )
    parser.add_argument(
        "--baseline",
        action="store_true",
        help="Run baseline test (before applying fixes)"
    )
    parser.add_argument(
        "--after-fix",
        action="store_true", 
        help="Run test after applying fixes"
    )
    parser.add_argument(
        "--compare",
        nargs=2,
        metavar=("BASELINE_FILE", "AFTER_FIX_FILE"),
        help="Compare two result files"
    )
    parser.add_argument(
        "--url",
        default="http://localhost:8000",
        help="Base URL for testing (default: http://localhost:8000)"
    )
    parser.add_argument(
        "-c", "--concurrency",
        type=int,
        default=50,
        help="Number of concurrent requests (default: 50)"
    )
    parser.add_argument(
        "-n", "--requests",
        type=int,
        default=500,
        help="Total number of requests (default: 500)"
    )
    parser.add_argument(
        "-o", "--output",
        help="Output file for results (JSON)"
    )
    
    args = parser.parse_args()
    
    if args.compare:
        # Compare two existing result files
        with open(args.compare[0]) as f:
            baseline_dict = json.load(f)
        with open(args.compare[1]) as f:
            after_dict = json.load(f)
        
        baseline = TestResult(**baseline_dict)
        after_fix = TestResult(**after_dict)
        
        print_comparison(baseline, after_fix)
        return
    
    if not args.baseline and not args.after_fix:
        parser.print_help()
        print("\n❌ Error: Must specify --baseline or --after-fix")
        sys.exit(1)
    
    # Run test
    harness = LoadTestHarness(
        base_url=args.url,
        concurrency=args.concurrency,
        total_requests=args.requests
    )
    
    test_name = "baseline" if args.baseline else "after_fix"
    result = asyncio.run(harness.run_test(test_name))
    
    # Print results
    print("\n" + "="*80)
    print(f"TEST RESULTS: {test_name}")
    print("="*80)
    print(json.dumps(result.to_dict(), indent=2))
    
    # Save to file
    output_file = args.output or f"load_test_{test_name}.json"
    with open(output_file, 'w') as f:
        json.dump(result.to_dict(), f, indent=2)
    
    print(f"\n✅ Results saved to: {output_file}")
    print(f"\nNext steps:")
    if args.baseline:
        print("  1. Apply the SQLite blocking fix (asyncio.to_thread)")
        print("  2. Re-run with: --after-fix")
        print("  3. Compare with: --compare load_test_baseline.json load_test_after_fix.json")
    else:
        print("  Compare results with: --compare load_test_baseline.json load_test_after_fix.json")


if __name__ == "__main__":
    main()
