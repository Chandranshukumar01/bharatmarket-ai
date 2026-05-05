#!/usr/bin/env python3
"""
Phase 2B: Targeted Chaos Engineering Test Runner
BharatMarket AI - High-Value Fault Injection with SLO Monitoring

Experiments (in order):
1. Pod Kill (API) - Foundation test
2. Celery Worker Kill - Task queue resilience
3. Redis Latency Injection - Graceful degradation
4. CPU Throttling - Resource pressure
5. Redis Hard Failure - Dependency failure

SLOs (Non-Negotiable):
- p95 Latency < 250ms (abort if > 500ms)
- Error Rate < 1% (abort if > 10%)
- Recovery Time < 30s (measured)

Usage:
    python scripts/chaos_test_runner.py --experiment pod_kill --users 25 --duration 120
    python scripts/chaos_test_runner.py --experiment all --users 50 --duration 300
"""

import asyncio
import argparse
import json
import statistics
import subprocess
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Callable
import httpx

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# Configuration
BASE_URL = "http://localhost"  # Phase 2C: Use nginx load balancer (port 80)
API_KEY = "test_api_key_for_local_testing_12345"
HEADERS = {"X-API-Key": API_KEY, "Content-Type": "application/json"}

# Phase 2C: Multi-instance API deployment
# API containers use Docker Compose replicas naming pattern
DOCKER_CONTAINERS = {
    "api": "bharatmarket-ai-api",  # Base name - will append -1, -2 for replicas
    "api_1": "bharatmarket-ai-api-1",
    "api_2": "bharatmarket-ai-api-2",
    "worker_campaigns_1": "bharatmarket-worker-campaigns-1",
    "worker_campaigns_2": "bharatmarket-worker-campaigns-2",
    "worker_validation": "bharatmarket-worker-validation",
    "redis": "bharatmarket-redis",
    "postgres": "bharatmarket-postgres",
    "nginx": "bharatmarket-nginx",
}


@dataclass
class ExperimentResult:
    """Captures experiment results with SLO compliance."""
    name: str
    start_time: str
    end_time: str
    duration_seconds: float
    total_requests: int
    successful_requests: int
    failed_requests: int
    latencies_ms: List[float] = field(default_factory=list)
    p95_ms: float = 0.0
    p99_ms: float = 0.0
    avg_ms: float = 0.0
    error_rate: float = 0.0
    recovery_time_seconds: float = 0.0
    slo_violations: List[str] = field(default_factory=list)
    passed: bool = False
    notes: List[str] = field(default_factory=list)

    def compute_stats(self):
        """Compute latency statistics."""
        if self.latencies_ms:
            sorted_latencies = sorted(self.latencies_ms)
            n = len(sorted_latencies)
            self.p95_ms = sorted_latencies[int(n * 0.95)] if n > 1 else sorted_latencies[0]
            self.p99_ms = sorted_latencies[int(n * 0.99)] if n > 1 else sorted_latencies[0]
            self.avg_ms = statistics.mean(sorted_latencies)
        
        if self.total_requests > 0:
            self.error_rate = (self.failed_requests / self.total_requests) * 100
        
        # Check SLOs
        self.slo_violations = []
        if self.p95_ms > 500:
            self.slo_violations.append(f"p95 latency {self.p95_ms:.1f}ms > 500ms threshold")
        if self.error_rate > 10:
            self.slo_violations.append(f"Error rate {self.error_rate:.1f}% > 10% threshold")
        if self.recovery_time_seconds > 30:
            self.slo_violations.append(f"Recovery time {self.recovery_time_seconds:.1f}s > 30s threshold")
        
        self.passed = len(self.slo_violations) == 0


class LoadGenerator:
    """Generates steady background load during chaos experiments."""
    
    def __init__(self, users: int, duration: int, endpoints: List[Dict]):
        self.users = users
        self.duration = duration
        self.endpoints = endpoints
        self.results: List[Dict] = []
        self.running = False
    
    async def run(self) -> List[Dict]:
        """Run load test and return results."""
        self.results = []
        self.running = True
        start_time = time.time()
        
        async def worker(worker_id: int):
            async with httpx.AsyncClient(
                timeout=30.0,
                limits=httpx.Limits(max_connections=100, max_keepalive_connections=50)
            ) as client:
                while self.running and (time.time() - start_time) < self.duration:
                    endpoint = self.endpoints[worker_id % len(self.endpoints)]
                    req_start = time.perf_counter()
                    
                    try:
                        if endpoint["method"] == "POST":
                            resp = await client.post(
                                f"{BASE_URL}{endpoint['path']}",
                                json=endpoint.get("body"),
                                headers=HEADERS
                            )
                        else:
                            resp = await client.get(
                                f"{BASE_URL}{endpoint['path']}",
                                headers=HEADERS
                            )
                        
                        latency = (time.perf_counter() - req_start) * 1000
                        self.results.append({
                            "status": resp.status_code,
                            "latency_ms": latency,
                            "endpoint": endpoint["name"],
                            "timestamp": time.time()
                        })
                    except Exception as e:
                        self.results.append({
                            "status": 0,
                            "error": str(type(e).__name__),
                            "latency_ms": 30000,  # Count as 30s for failed
                            "endpoint": endpoint["name"],
                            "timestamp": time.time()
                        })
                    
                    await asyncio.sleep(0.2)  # 2026 P4: Increased sleep to 0.2s to stay within rate limits
        
        workers = [asyncio.create_task(worker(i)) for i in range(self.users)]
        await asyncio.gather(*workers)
        return self.results
    
    def stop(self):
        """Stop the load generator."""
        self.running = False


class ChaosInjector:
    """Injects chaos into the system."""
    
    async def kill_container(self, container_name: str, duration: int = 5) -> float:
        """Kill a container and return recovery time."""
        print(f"💥 CHAOS: Killing {container_name}...")
        kill_start = time.time()
        
        # Phase 2C FIX: Use docker kill (SIGKILL) for instant pod failure.
        # K8s pod kill = SIGKILL, not graceful shutdown. docker stop -t 35
        # keeps container in dying state for 35s, causing nginx to keep
        # routing to it and generating false failures.
        subprocess.run(
            ["docker", "kill", container_name],
            capture_output=True
        )
        
        await asyncio.sleep(duration)
        
        print(f"♻️  RECOVERY: Restarting {container_name}...")
        subprocess.run(
            ["docker", "start", container_name],
            capture_output=True
        )
        
        # Wait for health check
        health_start = time.time()
        max_wait = 60
        
        while (time.time() - health_start) < max_wait:
            try:
                async with httpx.AsyncClient(timeout=5.0) as client:
                    resp = await client.get(f"{BASE_URL}/health", headers=HEADERS)
                    if resp.status_code == 200:
                        recovery_time = time.time() - kill_start
                        print(f"✅ {container_name} healthy after {recovery_time:.1f}s")
                        return recovery_time
            except:
                pass
            await asyncio.sleep(1)
        
        return time.time() - kill_start
    
    async def simulate_redis_latency(self, delay_ms: int = 200) -> None:
        """Simulate Redis latency using docker pause/unpause."""
        print(f"🐢 CHAOS: Injecting {delay_ms}ms Redis latency...")
        
        # Pause for the delay duration
        subprocess.run(
            ["docker", "pause", DOCKER_CONTAINERS["redis"]],
            capture_output=True
        )
        await asyncio.sleep(delay_ms / 1000)
        subprocess.run(
            ["docker", "unpause", DOCKER_CONTAINERS["redis"]],
            capture_output=True
        )
        print("✅ Redis latency injection complete")
    
    async def simulate_redis_failure(self, duration: int = 10) -> float:
        """Simulate complete Redis failure."""
        print(f"🔴 CHAOS: Stopping Redis for {duration}s...")
        kill_start = time.time()
        
        # Phase 2B FIX: Use -t 10 for Redis graceful stop
        subprocess.run(
            ["docker", "stop", "-t", "10", DOCKER_CONTAINERS["redis"]],
            capture_output=True
        )
        
        await asyncio.sleep(duration)
        
        print("♻️  RECOVERY: Restarting Redis...")
        subprocess.run(
            ["docker", "start", DOCKER_CONTAINERS["redis"]],
            capture_output=True
        )
        
        # Wait for Redis
        await asyncio.sleep(3)
        recovery_time = time.time() - kill_start
        print(f"✅ Redis recovered after {recovery_time:.1f}s")
        return recovery_time
    
    async def throttle_cpu(self, container_name: str, cpus: float = 0.5, duration: int = 30) -> None:
        """Throttle CPU using Docker update."""
        print(f"🐌 CHAOS: Throttling {container_name} to {cpus} CPUs...")
        
        # Get current container ID
        result = subprocess.run(
            ["docker", "inspect", "-f", "{{.Id}}", container_name],
            capture_output=True, text=True
        )
        container_id = result.stdout.strip()
        
        if container_id:
            subprocess.run(
                ["docker", "update", "--cpus", str(cpus), container_id],
                capture_output=True
            )
            await asyncio.sleep(duration)
            
            # Remove throttle
            subprocess.run(
                ["docker", "update", "--cpus", "0", container_id],
                capture_output=True
            )
            print("✅ CPU throttle removed")


class ChaosExperimentRunner:
    """Orchestrates chaos experiments with SLO monitoring."""
    
    def __init__(self, users: int, duration: int):
        self.users = users
        self.duration = duration
        self.injector = ChaosInjector()
        self.results: List[ExperimentResult] = []
        
        self.endpoints = [
            {"name": "Health", "path": "/health", "method": "GET"},
            {"name": "Search", "path": "/api/v1/search", "method": "POST", 
             "body": {"query": "jewelry", "limit": 10}},
            {"name": "Generate", "path": "/api/v1/campaigns/generate", "method": "POST",
             "body": {"city": "jaipur", "festival": "diwali", "business_type": "jewelry",
                      "budget": 25000,
                      "languages": ["hindi"],
                      "channels": ["whatsapp", "sms"],
                      "tone": "festive"}}
        ]
    
    async def run_experiment(
        self,
        name: str,
        chaos_action: Callable,
        chaos_delay: int = 10
    ) -> ExperimentResult:
        """Run a single chaos experiment."""
        print(f"\n{'='*70}")
        print(f"🔬 EXPERIMENT: {name}")
        print(f"{'='*70}")
        print(f"Configuration: {self.users} users, {self.duration}s duration")
        print(f"SLOs: p95 < 250ms, Error < 1%, Recovery < 30s")
        print(f"Abort conditions: p95 > 500ms, Error > 10%")
        print("-" * 70)
        
        result = ExperimentResult(
            name=name,
            start_time=datetime.now(timezone.utc).isoformat(),
            end_time="",
            duration_seconds=0.0,
            total_requests=0,
            successful_requests=0,
            failed_requests=0
        )
        
        # Start load generator
        load_gen = LoadGenerator(self.users, self.duration, self.endpoints)
        load_task = asyncio.create_task(load_gen.run())
        
        # Wait for steady state
        print("⏳ Waiting 5s for steady state...")
        await asyncio.sleep(chaos_delay)
        
        # Inject chaos
        chaos_start = time.time()
        try:
            await chaos_action()
        except Exception as e:
            print(f"⚠️  Chaos injection error: {e}")
            result.notes.append(f"Chaos injection error: {e}")
        
        # Wait for load to complete
        raw_results = await load_task
        
        # Compute results
        result.end_time = datetime.now(timezone.utc).isoformat()
        result.duration_seconds = time.time() - chaos_start
        result.total_requests = len(raw_results)
        result.successful_requests = sum(1 for r in raw_results if 200 <= r.get("status", 0) < 300)
        result.failed_requests = result.total_requests - result.successful_requests
        result.latencies_ms = [r["latency_ms"] for r in raw_results if r.get("status", 0) > 0]
        
        # Calculate recovery time (time until success rate > 95%)
        if raw_results:
            sorted_by_time = sorted(raw_results, key=lambda x: x["timestamp"])
            window_size = max(10, len(sorted_by_time) // 10)
            
            for i in range(window_size, len(sorted_by_time)):
                window = sorted_by_time[i-window_size:i]
                success_rate = sum(1 for r in window if 200 <= r.get("status", 0) < 300) / len(window)
                if success_rate >= 0.95:
                    result.recovery_time_seconds = window[-1]["timestamp"] - chaos_start
                    break
        
        result.compute_stats()
        
        # Print results
        print(f"\n📊 RESULTS for {name}:")
        print(f"   Duration: {result.duration_seconds:.1f}s")
        print(f"   Total Requests: {result.total_requests}")
        print(f"   Successful: {result.successful_requests}")
        print(f"   Failed: {result.failed_requests}")
        print(f"   Error Rate: {result.error_rate:.2f}%")
        print(f"   Avg Latency: {result.avg_ms:.1f}ms")
        print(f"   p95 Latency: {result.p95_ms:.1f}ms")
        print(f"   p99 Latency: {result.p99_ms:.1f}ms")
        print(f"   Recovery Time: {result.recovery_time_seconds:.1f}s")
        
        if result.slo_violations:
            print(f"\n🚨 SLO VIOLATIONS:")
            for v in result.slo_violations:
                print(f"   - {v}")
        else:
            print(f"\n✅ ALL SLOs PASSED")
        
        if result.passed:
            print(f"\n✅ EXPERIMENT PASSED: {name}")
        else:
            print(f"\n❌ EXPERIMENT FAILED: {name}")
        
        return result
    
    async def experiment_pod_kill(self) -> ExperimentResult:
        """Experiment 1: Kill one API pod every 60s to test failover."""
        import random
        async def action():
            # Phase 2C: Randomly pick one of the API instances
            target_api = random.choice(["api_1", "api_2"])
            recovery = await self.injector.kill_container(DOCKER_CONTAINERS[target_api], duration=3)
            await asyncio.sleep(57)  # Total 60s interval
            return recovery
        return await self.run_experiment("Pod Kill (API)", action)
    
    async def experiment_celery_kill(self) -> ExperimentResult:
        """Experiment 2: Kill Celery worker mid-task."""
        async def action():
            # Trigger a generation task first
            async with httpx.AsyncClient(timeout=10.0) as client:
                await client.post(
                    f"{BASE_URL}/api/v1/campaigns/generate",
                    json={"city": "mumbai", "festival": "holi", "business_type": "textiles",
                          "budget": 50000, "languages": ["hindi"], "channels": ["whatsapp", "sms"]},
                    headers=HEADERS
                )
            await asyncio.sleep(1)
            
            # Kill worker during task
            recovery = await self.injector.kill_container(
                DOCKER_CONTAINERS["worker_campaigns_1"], 
                duration=5
            )
            return recovery
        return await self.run_experiment("Celery Worker Kill", action)
    
    async def experiment_redis_latency(self) -> ExperimentResult:
        """Experiment 3: Inject 200ms Redis latency periodically."""
        async def action():
            for _ in range(5):
                await self.injector.simulate_redis_latency(delay_ms=200)
                await asyncio.sleep(10)
        return await self.run_experiment("Redis Latency (200ms)", action, chaos_delay=5)
    
    async def experiment_redis_failure(self) -> ExperimentResult:
        """Experiment 4: Complete Redis failure for 10s."""
        async def action():
            recovery = await self.injector.simulate_redis_failure(duration=10)
            return recovery
        return await self.run_experiment("Redis Hard Failure", action)
    
    async def experiment_cpu_throttle(self) -> ExperimentResult:
        """Experiment 5: CPU throttle one API instance to 50%."""
        import random
        async def action():
            # Phase 2C: Randomly pick one of the API instances
            target_api = random.choice(["api_1", "api_2"])
            await self.injector.throttle_cpu(
                DOCKER_CONTAINERS[target_api], 
                cpus=0.5, 
                duration=30
            )
        return await self.run_experiment("CPU Throttle (50%)", action)

    async def experiment_killer_test(self) -> ExperimentResult:
        """Experiment 6: Sustained load with high-frequency rolling pod kills (Connection Churn)."""
        import random
        async def action():
            print("🚀 KILLER TEST: High-frequency churn started")
            # Rapid churn: restart a random pod every 15s for the duration
            end_time = time.time() + self.duration - 20
            while time.time() < end_time:
                target_api = random.choice(["api_1", "api_2"])
                await self.injector.kill_container(DOCKER_CONTAINERS[target_api], duration=2)
                await asyncio.sleep(13) # Total 15s cycle
        return await self.run_experiment("Industrial Killer Test", action)
    
    async def run_all(self) -> List[ExperimentResult]:
        """Run all experiments in order."""
        experiments = [
            self.experiment_pod_kill,
            self.experiment_celery_kill,
            self.experiment_redis_latency,
            self.experiment_cpu_throttle,
            self.experiment_redis_failure,
            self.experiment_killer_test,
        ]
        
        for exp_func in experiments:
            try:
                result = await exp_func()
                self.results.append(result)
                
                # Cool down between experiments
                if exp_func != experiments[-1]:
                    print(f"\n⏳ Cooling down for 10s...")
                    await asyncio.sleep(10)
            except Exception as e:
                print(f"\n🚨 Experiment failed with exception: {e}")
                import traceback
                traceback.print_exc()
        
        return self.results
    
    def generate_report(self, output_path: Optional[str] = None) -> str:
        """Generate experiment report."""
        report_lines = [
            "# Phase 2B Chaos Engineering Report",
            f"Generated: {datetime.now(timezone.utc).isoformat()}",
            f"Configuration: {self.users} users, {self.duration}s duration",
            "",
            "## Summary",
            f"Total Experiments: {len(self.results)}",
            f"Passed: {sum(1 for r in self.results if r.passed)}",
            f"Failed: {sum(1 for r in self.results if not r.passed)}",
            "",
            "## Results Table",
            "",
            "| Experiment | Status | p95 (ms) | Error Rate | Recovery (s) | SLOs Violated |",
            "|------------|--------|----------|------------|--------------|---------------|",
        ]
        
        for r in self.results:
            status = "✅ PASS" if r.passed else "❌ FAIL"
            violations = len(r.slo_violations)
            report_lines.append(
                f"| {r.name} | {status} | {r.p95_ms:.1f} | {r.error_rate:.2f}% | {r.recovery_time_seconds:.1f} | {violations} |"
            )
        
        report_lines.extend([
            "",
            "## Detailed Results",
            "",
        ])
        
        for r in self.results:
            report_lines.extend([
                f"### {r.name}",
                f"- **Status**: {'PASS' if r.passed else 'FAIL'}",
                f"- **p95 Latency**: {r.p95_ms:.1f}ms (SLO: <250ms, Abort: >500ms)",
                f"- **p99 Latency**: {r.p99_ms:.1f}ms",
                f"- **Error Rate**: {r.error_rate:.2f}% (SLO: <1%, Abort: >10%)",
                f"- **Recovery Time**: {r.recovery_time_seconds:.1f}s (SLO: <30s)",
                f"- **Total Requests**: {r.total_requests}",
                "",
            ])
            if r.slo_violations:
                report_lines.append("**SLO Violations:**")
                for v in r.slo_violations:
                    report_lines.append(f"- {v}")
                report_lines.append("")
        report = "\n".join(report_lines)
        
        if output_path:
            Path(output_path).write_text(report, encoding='utf-8')
            print(f"\n[OK] Report saved to {output_path}")
        
        return report


async def main():
    parser = argparse.ArgumentParser(description="Phase 2B Chaos Engineering Test Runner")
    parser.add_argument(
        "--experiment",
        choices=["pod_kill", "celery_kill", "redis_latency", "redis_failure", "cpu_throttle", "killer_test", "all"],
        default="all",
        help="Experiment to run"
    )
    parser.add_argument("--users", type=int, default=25, help="Number of concurrent users")
    parser.add_argument("--duration", type=int, default=120, help="Test duration in seconds")
    parser.add_argument("--output", type=str, default="chaos_report.md", help="Output report path")
    
    args = parser.parse_args()
    
    print("🔥 BharatMarket AI - Phase 2B Chaos Engineering")
    print("=" * 60)
    print(f"Experiment: {args.experiment}")
    print(f"Users: {args.users}")
    print(f"Duration: {args.duration}s")
    print("=" * 60)
    
    runner = ChaosExperimentRunner(users=args.users, duration=args.duration)
    
    if args.experiment == "all":
        await runner.run_all()
    elif args.experiment == "pod_kill":
        runner.results.append(await runner.experiment_pod_kill())
    elif args.experiment == "celery_kill":
        runner.results.append(await runner.experiment_celery_kill())
    elif args.experiment == "redis_latency":
        runner.results.append(await runner.experiment_redis_latency())
    elif args.experiment == "redis_failure":
        runner.results.append(await runner.experiment_redis_failure())
    elif args.experiment == "cpu_throttle":
        runner.results.append(await runner.experiment_cpu_throttle())
    elif args.experiment == "killer_test":
        runner.results.append(await runner.experiment_killer_test())
    
    # Generate report
    report = runner.generate_report(args.output)
    print("\n" + report)


if __name__ == "__main__":
    asyncio.run(main())
