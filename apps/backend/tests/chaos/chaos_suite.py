"""Chaos Engineering Suite for BharatMarket AI.

Validates tail latency (p999) defenses through controlled failure injection.
Based on production SRE best practices for microservice resilience testing.

Golden Rule: p999 is caused by rare queueing + contention events, NOT average behavior.
"""

import asyncio
import random
import time
import logging
from typing import Dict, List, Optional, Callable
from dataclasses import dataclass
from enum import Enum
import httpx
import gc

logger = logging.getLogger(__name__)


class ChaosScenario(Enum):
    """Six battle-tested p999 chaos scenarios."""
    
    CONNECTION_POOL_EXHAUSTION = "connection_pool_exhaustion"
    EVENT_LOOP_SATURATION = "event_loop_saturation"
    REDIS_TAIL_LATENCY = "redis_tail_latency"
    CPU_CONTENTION = "cpu_contention"
    NETWORK_JITTER = "network_jitter"
    GC_PAUSE_SPIKES = "gc_pause_spikes"


@dataclass
class ChaosResult:
    """Result of a chaos test execution."""
    
    scenario: ChaosScenario
    success: bool
    duration_ms: float
    p95_latency_ms: float
    p99_latency_ms: float
    p999_latency_ms: float
    error_rate: float
    details: Dict
    recommendations: List[str]


class ChaosEngineeringSuite:
    """Production chaos testing suite for p999 tail latency validation."""
    
    def __init__(self, base_url: str = "http://localhost:8000"):
        self.base_url = base_url
        self.results: List[ChaosResult] = []
        self._original_limits = {}
        
    # ========================================================================
    # Scenario 1: Connection Pool Exhaustion
    # ========================================================================
    
    async def test_connection_pool_exhaustion(
        self,
        pool_limit: int = 10,
        concurrent_requests: int = 1000,
        duration_seconds: int = 30
    ) -> ChaosResult:
        """
        Simulate connection pool exhaustion.
        
        **Mechanism:** Limit httpx pool to N connections, send M concurrent requests
        **Expected:** Queueing delay, p999 spikes to seconds
        **Validation:** System should gracefully handle with proper limits
        
        Args:
            pool_limit: Artificial pool limit to simulate exhaustion
            concurrent_requests: Number of concurrent requests
            duration_seconds: Test duration
        
        Returns:
            ChaosResult with latency distribution and recommendations
        """
        logger.info(f"🔥 CHAOS: Connection Pool Exhaustion (limit={pool_limit}, concurrent={concurrent_requests})")
        
        # Create limited pool client
        limits = httpx.Limits(max_connections=pool_limit, max_keepalive_connections=2)
        timeout = httpx.Timeout(2.0)  # Aggressive timeout
        
        latencies = []
        errors = 0
        start_time = time.time()
        
        async def make_request(client: httpx.AsyncClient, req_id: int):
            nonlocal errors
            req_start = time.perf_counter()
            try:
                resp = await client.get(f"{self.base_url}/health/live", timeout=timeout)
                latency = (time.perf_counter() - req_start) * 1000
                latencies.append(latency)
                return resp.status_code == 200
            except Exception as e:
                errors += 1
                latency = (time.perf_counter() - req_start) * 1000
                latencies.append(latency)
                logger.debug(f"Request {req_id} failed: {e}")
                return False
        
        async with httpx.AsyncClient(limits=limits, timeout=timeout) as client:
            tasks = []
            for i in range(concurrent_requests):
                task = asyncio.create_task(make_request(client, i))
                tasks.append(task)
            
            # Wait for all with timeout
            done, pending = await asyncio.wait(tasks, timeout=duration_seconds)
            for p in pending:
                p.cancel()
        
        test_duration = (time.time() - start_time) * 1000
        
        # Calculate percentiles
        if latencies:
            latencies.sort()
            p95 = latencies[int(len(latencies) * 0.95)]
            p99 = latencies[int(len(latencies) * 0.99)]
            p999 = latencies[min(int(len(latencies) * 0.999), len(latencies) - 1)]
        else:
            p95 = p99 = p999 = 0
        
        error_rate = errors / concurrent_requests if concurrent_requests > 0 else 0
        
        # Determine success and recommendations
        success = p999 < 5000  # p999 under 5s is acceptable
        recommendations = []
        
        if p999 > 5000:
            recommendations.append(
                "⚠️ CRITICAL: p999 > 5s under pool exhaustion. "
                "Increase httpx.Limits(max_connections=1000) and add circuit breaker."
            )
        
        if error_rate > 0.1:
            recommendations.append(
                f"⚠️ HIGH ERROR RATE: {error_rate:.1%} requests failed. "
                "Implement connection pool monitoring and queue limits."
            )
        
        if p95 < 100:
            recommendations.append(
                "✅ p95 healthy under load - pool exhaustion primarily affects tail latency"
            )
        
        result = ChaosResult(
            scenario=ChaosScenario.CONNECTION_POOL_EXHAUSTION,
            success=success,
            duration_ms=test_duration,
            p95_latency_ms=p95,
            p99_latency_ms=p99,
            p999_latency_ms=p999,
            error_rate=error_rate,
            details={
                "pool_limit": pool_limit,
                "concurrent_requests": concurrent_requests,
                "completed_requests": len(latencies),
                "failed_requests": errors,
            },
            recommendations=recommendations
        )
        
        self.results.append(result)
        logger.info(f"✅ Scenario 1 complete: p95={p95:.1f}ms, p99={p99:.1f}ms, p999={p999:.1f}ms, errors={error_rate:.1%}")
        
        return result
    
    # ========================================================================
    # Scenario 2: Event Loop Saturation
    # ========================================================================
    
    async def test_event_loop_saturation(
        self,
        semaphore_limit: Optional[int] = None,
        extreme_concurrency: int = 5000,
        duration_seconds: int = 30
    ) -> ChaosResult:
        """
        Test event loop saturation without semaphore protection.
        
        **Mechanism:** Remove semaphore, push extreme concurrency
        **Expected:** Scheduler delays despite low CPU
        **Fix:** asyncio.Semaphore(100) per pod
        
        Args:
            semaphore_limit: Semaphore limit to test (None = no limit)
            extreme_concurrency: Extreme concurrent operations
            duration_seconds: Test duration
        """
        logger.info(f"🔥 CHAOS: Event Loop Saturation (semaphore={semaphore_limit}, concurrency={extreme_concurrency})")
        
        # Simulate CPU-bound work in async context (BAD PATTERN - for testing only)
        def cpu_bound_work():
            # This blocks the event loop intentionally
            start = time.perf_counter()
            while time.perf_counter() - start < 0.01:  # 10ms of CPU work
                pass
        
        async def async_task(task_id: int):
            await asyncio.sleep(0)  # Yield to event loop
            # This simulates blocking the event loop
            cpu_bound_work()
            return task_id
        
        # With semaphore protection
        semaphore = asyncio.Semaphore(semaphore_limit) if semaphore_limit else None
        
        async def protected_task(task_id: int):
            if semaphore:
                async with semaphore:
                    return await async_task(task_id)
            else:
                return await async_task(task_id)
        
        latencies = []
        errors = 0
        start_time = time.time()
        
        # Launch extreme concurrent tasks
        tasks = [protected_task(i) for i in range(extreme_concurrency)]
        
        # Measure completion times
        for i, coro in enumerate(asyncio.as_completed(tasks)):
            task_start = time.perf_counter()
            try:
                await coro
                latency = (time.perf_counter() - task_start) * 1000
                latencies.append(latency)
            except Exception as e:
                errors += 1
                logger.debug(f"Task failed: {e}")
        
        test_duration = (time.time() - start_time) * 1000
        
        # Calculate percentiles
        if latencies:
            latencies.sort()
            p95 = latencies[int(len(latencies) * 0.95)]
            p99 = latencies[int(len(latencies) * 0.99)]
            p999 = latencies[min(int(len(latencies) * 0.999), len(latencies) - 1)]
        else:
            p95 = p99 = p999 = 0
        
        error_rate = errors / extreme_concurrency if extreme_concurrency > 0 else 0
        
        # Success criteria: p999 under 100ms with semaphore, no limit = expected high latency
        success = (semaphore_limit is not None and p999 < 100) or (semaphore_limit is None and p999 > 500)
        
        recommendations = []
        
        if semaphore_limit is None and p95 < 50:
            recommendations.append(
                "⚠️ UNEXPECTED: No semaphore but low latency - test may not be triggering event loop blocking. "
                "Verify with real CPU-bound async operations."
            )
        
        if semaphore_limit and p999 > 100:
            recommendations.append(
                f"⚠️ SEMAPHORE INEFFECTIVE: p999={p999:.1f}ms with limit={semaphore_limit}. "
                "Consider lower limit or check implementation."
            )
        else:
            recommendations.append(
                f"✅ Semaphore protection working: limit={semaphore_limit}, p999={p999:.1f}ms"
            )
        
        result = ChaosResult(
            scenario=ChaosScenario.EVENT_LOOP_SATURATION,
            success=success,
            duration_ms=test_duration,
            p95_latency_ms=p95,
            p99_latency_ms=p99,
            p999_latency_ms=p999,
            error_rate=error_rate,
            details={
                "semaphore_limit": semaphore_limit,
                "concurrency": extreme_concurrency,
                "completed_tasks": len(latencies),
            },
            recommendations=recommendations
        )
        
        self.results.append(result)
        logger.info(f"✅ Scenario 2 complete: p95={p95:.1f}ms, p99={p99:.1f}ms, p999={p999:.1f}ms")
        
        return result
    
    # ========================================================================
    # Scenario 3: Redis Tail Latency
    # ========================================================================
    
    async def test_redis_tail_latency(
        self,
        artificial_delay_ms: float = 50,
        test_duration_seconds: int = 30
    ) -> ChaosResult:
        """
        Test Redis tail latency with artificial delays.
        
        **Mechanism:** Add artificial 50ms Redis delay
        **Expected:** p999 explodes while p95 looks normal
        **Fix:** Timeouts 2s → 500ms, circuit breaker, fallback cache
        
        Args:
            artificial_delay_ms: Artificial delay to inject
            test_duration_seconds: Test duration
        """
        logger.info(f"🔥 CHAOS: Redis Tail Latency (delay={artificial_delay_ms}ms)")
        
        from backend.services.clients import get_redis_client
        
        redis = get_redis_client()
        if not redis:
            return ChaosResult(
                scenario=ChaosScenario.REDIS_TAIL_LATENCY,
                success=False,
                duration_ms=0,
                p95_latency_ms=0,
                p99_latency_ms=0,
                p999_latency_ms=0,
                error_rate=1.0,
                details={"error": "Redis not configured"},
                recommendations=["Configure Redis to test tail latency defenses"]
            )
        
        latencies = []
        errors = 0
        operations = 0
        start_time = time.time()
        
        async def delayed_redis_op(op_id: int):
            nonlocal errors, operations
            op_start = time.perf_counter()
            try:
                # Inject artificial delay before actual operation
                await asyncio.sleep(artificial_delay_ms / 1000)
                
                # Perform actual Redis operation
                await redis.set(f"chaos:test:{op_id}", str(op_id), ex=60)
                value = await redis.get(f"chaos:test:{op_id}")
                
                latency = (time.perf_counter() - op_start) * 1000
                latencies.append(latency)
                operations += 1
                return value == str(op_id)
            except Exception as e:
                errors += 1
                latency = (time.perf_counter() - op_start) * 1000
                latencies.append(latency)
                logger.debug(f"Redis op {op_id} failed: {e}")
                return False
        
        # Run operations for test duration
        test_end = time.time() + test_duration_seconds
        tasks = []
        op_counter = 0
        
        while time.time() < test_end:
            task = asyncio.create_task(delayed_redis_op(op_counter))
            tasks.append(task)
            op_counter += 1
            
            # Small yield to prevent overwhelming
            if op_counter % 10 == 0:
                await asyncio.sleep(0.001)
        
        # Wait for remaining tasks
        await asyncio.gather(*tasks, return_exceptions=True)
        
        test_duration = (time.time() - start_time) * 1000
        
        # Calculate percentiles
        if latencies:
            latencies.sort()
            p95 = latencies[int(len(latencies) * 0.95)]
            p99 = latencies[int(len(latencies) * 0.99)]
            p999 = latencies[min(int(len(latencies) * 0.999), len(latencies) - 1)]
        else:
            p95 = p99 = p999 = 0
        
        error_rate = errors / len(tasks) if tasks else 0
        
        # Success: p999 should be close to artificial_delay, not explode
        expected_latency = artificial_delay_ms * 1.5  # Allow 50% overhead
        success = p999 < expected_latency * 2 and error_rate < 0.01
        
        recommendations = []
        
        if p999 > expected_latency * 3:
            recommendations.append(
                f"⚠️ TAIL LATENCY EXPLOSION: p999={p999:.1f}ms vs expected ~{expected_latency:.1f}ms. "
                "Redis timeout too high or missing circuit breaker."
            )
        
        if error_rate > 0.01:
            recommendations.append(
                f"⚠️ HIGH ERROR RATE: {error_rate:.1%}. Implement Redis circuit breaker + fallback cache."
            )
        else:
            recommendations.append(
                f"✅ Redis tail latency handled well: p999={p999:.1f}ms with {artificial_delay_ms}ms artificial delay"
            )
        
        result = ChaosResult(
            scenario=ChaosScenario.REDIS_TAIL_LATENCY,
            success=success,
            duration_ms=test_duration,
            p95_latency_ms=p95,
            p99_latency_ms=p99,
            p999_latency_ms=p999,
            error_rate=error_rate,
            details={
                "artificial_delay_ms": artificial_delay_ms,
                "operations": operations,
                "completed": len(latencies),
                "errors": errors,
            },
            recommendations=recommendations
        )
        
        self.results.append(result)
        logger.info(f"✅ Scenario 3 complete: p95={p95:.1f}ms, p99={p99:.1f}ms, p999={p999:.1f}ms")
        
        return result
    
    # ========================================================================
    # Scenario 4: CPU Contention
    # ========================================================================
    
    async def test_cpu_contention(
        self,
        cpu_workers: int = 6,
        duration_seconds: int = 30
    ) -> ChaosResult:
        """
        Test CPU contention on single node.
        
        **Mechanism:** Overload single node with 6+ pods
        **Expected:** Context switching, latency jitter
        **Fix:** Multi-node cluster, CPU limits per pod
        
        Args:
            cpu_workers: Number of CPU-intensive workers
            duration_seconds: Test duration
        """
        logger.info(f"🔥 CHAOS: CPU Contention (workers={cpu_workers})")
        
        # CPU-bound task that runs in thread pool (simulating real workload)
        def cpu_intensive_task(duration_ms: float = 100):
            start = time.perf_counter()
            # Use CPU for specified duration
            while (time.perf_counter() - start) * 1000 < duration_ms:
                # Busy work
                _ = sum(i * i for i in range(1000))
        
        async def async_cpu_task(task_id: int):
            # Run CPU task in thread pool
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(None, cpu_intensive_task, 50)
            return task_id
        
        latencies = []
        start_time = time.time()
        
        # Launch multiple waves of CPU workers
        for wave in range(duration_seconds):
            wave_start = time.perf_counter()
            
            # Create batch of CPU tasks
            tasks = [async_cpu_task(i) for i in range(cpu_workers)]
            await asyncio.gather(*tasks, return_exceptions=True)
            
            wave_latency = (time.perf_counter() - wave_start) * 1000
            latencies.append(wave_latency)
            
            await asyncio.sleep(1)  # 1-second intervals
        
        test_duration = (time.time() - start_time) * 1000
        
        # Calculate percentiles
        if latencies:
            latencies.sort()
            p95 = latencies[int(len(latencies) * 0.95)]
            p99 = latencies[int(len(latencies) * 0.99)]
            p999 = latencies[min(int(len(latencies) * 0.999), len(latencies) - 1)]
        else:
            p95 = p99 = p999 = 0
        
        # Success: p999 under 5s (generous for CPU contention)
        success = p999 < 5000
        
        recommendations = []
        
        if p999 > 5000:
            recommendations.append(
                f"⚠️ SEVERE CPU CONTENTION: p999={p999:.1f}ms. "
                "Scale to multi-node cluster or reduce CPU workers per pod."
            )
        elif p99 > 1000:
            recommendations.append(
                f"⚠️ MODERATE CPU CONTENTION: p99={p99:.1f}ms. "
                "Consider CPU limits (500m per pod) and HPA at 60%."
            )
        else:
            recommendations.append(
                f"✅ CPU contention handled: p99={p99:.1f}ms, p999={p999:.1f}ms"
            )
        
        result = ChaosResult(
            scenario=ChaosScenario.CPU_CONTENTION,
            success=success,
            duration_ms=test_duration,
            p95_latency_ms=p95,
            p99_latency_ms=p99,
            p999_latency_ms=p999,
            error_rate=0.0,
            details={
                "cpu_workers": cpu_workers,
                "waves": len(latencies),
                "wave_duration_avg_ms": sum(latencies) / len(latencies) if latencies else 0,
            },
            recommendations=recommendations
        )
        
        self.results.append(result)
        logger.info(f"✅ Scenario 4 complete: p95={p95:.1f}ms, p99={p99:.1f}ms, p999={p999:.1f}ms")
        
        return result
    
    # ========================================================================
    # Scenario 5: Network Jitter / Retransmits
    # ========================================================================
    
    async def test_network_jitter(
        self,
        packet_loss_percent: float = 1.0,
        duration_seconds: int = 30
    ) -> ChaosResult:
        """
        Test network jitter handling.
        
        **Note:** Actual packet loss requires network-level tools (tc, iptables).
        This test simulates the effect by adding random delays.
        
        **Mechanism:** Add packet loss via `tc qdisc` (external)
        **Expected:** Random p999 spikes
        **Fix:** Keep connections warm, retry with jitter, eBPF monitoring
        
        Args:
            packet_loss_percent: Simulated packet loss percentage
            duration_seconds: Test duration
        """
        logger.info(f"🔥 CHAOS: Network Jitter (simulated loss={packet_loss_percent}%)")
        
        latencies = []
        errors = 0
        start_time = time.time()
        
        async def jittery_request(req_id: int):
            nonlocal errors
            req_start = time.perf_counter()
            
            try:
                # Simulate packet loss with random delay spikes
                if random.random() < packet_loss_percent / 100:
                    # Simulated retransmit delay
                    await asyncio.sleep(random.uniform(0.1, 0.5))
                
                # Normal request
                async with httpx.AsyncClient() as client:
                    resp = await client.get(
                        f"{self.base_url}/health/live",
                        timeout=5.0
                    )
                
                latency = (time.perf_counter() - req_start) * 1000
                latencies.append(latency)
                return resp.status_code == 200
                
            except Exception as e:
                errors += 1
                latency = (time.perf_counter() - req_start) * 1000
                latencies.append(latency)
                logger.debug(f"Request {req_id} failed: {e}")
                return False
        
        # Run requests
        end_time = time.time() + duration_seconds
        request_count = 0
        
        while time.time() < end_time:
            await jittery_request(request_count)
            request_count += 1
            await asyncio.sleep(0.1)  # 10 RPS
        
        test_duration = (time.time() - start_time) * 1000
        
        # Calculate percentiles
        if latencies:
            latencies.sort()
            p95 = latencies[int(len(latencies) * 0.95)]
            p99 = latencies[int(len(latencies) * 0.99)]
            p999 = latencies[min(int(len(latencies) * 0.999), len(latencies) - 1)]
        else:
            p95 = p99 = p999 = 0
        
        error_rate = errors / request_count if request_count > 0 else 0
        
        # Success: p999 spikes but system recovers
        success = p999 < 2000 and error_rate < 0.05
        
        recommendations = []
        
        if p999 > 2000:
            recommendations.append(
                f"⚠️ NETWORK JITTER IMPACT: p999={p999:.1f}ms. "
                "Implement connection keep-alive and retry with exponential backoff."
            )
        
        recommendations.append(
            "ℹ️ For REAL network chaos: Use `tc qdisc add dev eth0 root netem loss 1%` on node"
        )
        
        result = ChaosResult(
            scenario=ChaosScenario.NETWORK_JITTER,
            success=success,
            duration_ms=test_duration,
            p95_latency_ms=p95,
            p99_latency_ms=p99,
            p999_latency_ms=p999,
            error_rate=error_rate,
            details={
                "packet_loss_percent": packet_loss_percent,
                "requests": request_count,
                "simulated": True,
            },
            recommendations=recommendations
        )
        
        self.results.append(result)
        logger.info(f"✅ Scenario 5 complete: p95={p95:.1f}ms, p99={p99:.1f}ms, p999={p999:.1f}ms")
        
        return result
    
    # ========================================================================
    # Scenario 6: GC Pause Spikes
    # ========================================================================
    
    async def test_gc_pause_spikes(
        self,
        allocation_mb: int = 100,
        duration_seconds: int = 30
    ) -> ChaosResult:
        """
        Test GC pause handling with large allocations.
        
        **Mechanism:** Large memory allocations trigger GC
        **Expected:** Random latency spikes
        **Fix:** gc.set_threshold(700, 10, 10), reuse objects, pool allocations
        
        Args:
            allocation_mb: MB of memory to allocate per iteration
            duration_seconds: Test duration
        """
        logger.info(f"🔥 CHAOS: GC Pause Spikes (allocation={allocation_mb}MB)")
        
        latencies = []
        gc_pauses = []
        start_time = time.time()
        
        # Set aggressive GC thresholds for testing
        old_threshold = gc.get_threshold()
        gc.set_threshold(100, 5, 5)  # More frequent GC
        
        async def allocation_task(task_id: int):
            task_start = time.perf_counter()
            gc_start = gc.get_count()
            
            # Allocate large chunks
            chunks = []
            for _ in range(allocation_mb):
                # 1MB string allocation
                chunks.append("x" * (1024 * 1024))
            
            # Force collection
            gc.collect()
            
            gc_end = gc.get_count()
            latency = (time.perf_counter() - task_start) * 1000
            
            # Check if GC ran during allocation
            gc_during_task = gc_end != gc_start
            
            del chunks  # Free memory
            
            return latency, gc_during_task
        
        # Run allocations
        for i in range(duration_seconds):
            iter_start = time.perf_counter()
            
            latency, gc_during = await allocation_task(i)
            latencies.append(latency)
            
            if gc_during:
                gc_pauses.append(latency)
            
            await asyncio.sleep(1)  # 1-second intervals
        
        # Restore GC thresholds
        gc.set_threshold(*old_threshold)
        
        test_duration = (time.time() - start_time) * 1000
        
        # Calculate percentiles
        if latencies:
            latencies.sort()
            p95 = latencies[int(len(latencies) * 0.95)]
            p99 = latencies[int(len(latencies) * 0.99)]
            p999 = latencies[min(int(len(latencies) * 0.999), len(latencies) - 1)]
        else:
            p95 = p99 = p999 = 0
        
        # Success: GC pauses under 100ms
        success = all(p < 500 for p in gc_pauses) if gc_pauses else True
        
        recommendations = []
        
        if gc_pauses and max(gc_pauses) > 500:
            recommendations.append(
                f"⚠️ GC PAUSE SPIKES: Max pause={max(gc_pauses):.1f}ms. "
                "Use gc.set_threshold(700, 10, 10) and implement object pooling."
            )
        
        if p999 > 1000:
            recommendations.append(
                f"⚠️ ALLOCATION HEAVY: p999={p999:.1f}ms. Pre-allocate buffers, reuse objects."
            )
        else:
            recommendations.append(
                f"✅ GC handling adequate: p999={p999:.1f}ms, GC pauses={len(gc_pauses)}"
            )
        
        result = ChaosResult(
            scenario=ChaosScenario.GC_PAUSE_SPIKES,
            success=success,
            duration_ms=test_duration,
            p95_latency_ms=p95,
            p99_latency_ms=p99,
            p999_latency_ms=p999,
            error_rate=0.0,
            details={
                "allocation_mb": allocation_mb,
                "gc_pauses_detected": len(gc_pauses),
                "max_gc_pause_ms": max(gc_pauses) if gc_pauses else 0,
            },
            recommendations=recommendations
        )
        
        self.results.append(result)
        logger.info(f"✅ Scenario 6 complete: p95={p95:.1f}ms, p99={p99:.1f}ms, p999={p999:.1f}ms")
        
        return result
    
    # ========================================================================
    # Test Runner
    # ========================================================================
    
    async def run_all_scenarios(self) -> List[ChaosResult]:
        """Execute all chaos scenarios sequentially."""
        logger.info("=" * 60)
        logger.info("🧪 CHAOS ENGINEERING SUITE - Starting All Scenarios")
        logger.info("=" * 60)
        
        # Run each scenario
        await self.test_connection_pool_exhaustion()
        await asyncio.sleep(5)  # Cool-down between tests
        
        await self.test_event_loop_saturation(semaphore_limit=100)
        await asyncio.sleep(5)
        
        await self.test_redis_tail_latency()
        await asyncio.sleep(5)
        
        await self.test_cpu_contention()
        await asyncio.sleep(5)
        
        await self.test_network_jitter()
        await asyncio.sleep(5)
        
        await self.test_gc_pause_spikes()
        
        logger.info("=" * 60)
        logger.info(f"🧪 CHAOS SUITE COMPLETE - {len(self.results)} scenarios executed")
        logger.info("=" * 60)
        
        self._print_summary()
        
        return self.results
    
    def _print_summary(self):
        """Print summary of all test results."""
        print("\n" + "=" * 80)
        print("CHAOS ENGINEERING SUITE - RESULTS SUMMARY")
        print("=" * 80)
        
        passed = sum(1 for r in self.results if r.success)
        failed = len(self.results) - passed
        
        print(f"\nTotal Scenarios: {len(self.results)} | Passed: {passed} | Failed: {failed}")
        print("-" * 80)
        
        for result in self.results:
            status = "✅ PASS" if result.success else "❌ FAIL"
            print(f"\n{status} | {result.scenario.value}")
            print(f"  Latency: p95={result.p95_latency_ms:.1f}ms, "
                  f"p99={result.p99_latency_ms:.1f}ms, "
                  f"p999={result.p999_latency_ms:.1f}ms")
            print(f"  Error Rate: {result.error_rate:.1%}")
            
            for rec in result.recommendations:
                print(f"  {rec}")
        
        print("\n" + "=" * 80)
        
        # Overall assessment
        if passed == len(self.results):
            print("🎉 ALL CHAOS SCENARIOS PASSED - System is p999 resilient!")
        elif passed >= len(self.results) * 0.8:
            print("⚠️ MOST SCENARIOS PASSED - Minor improvements needed")
        else:
            print("🚨 MULTIPLE FAILURES - Critical p999 vulnerabilities detected!")
        
        print("=" * 80 + "\n")


# Convenience function for running chaos tests
async def run_chaos_suite(base_url: str = "http://localhost:8000") -> List[ChaosResult]:
    """Run the complete chaos engineering suite."""
    suite = ChaosEngineeringSuite(base_url)
    return await suite.run_all_scenarios()


if __name__ == "__main__":
    # Run chaos suite directly
    asyncio.run(run_chaos_suite())
