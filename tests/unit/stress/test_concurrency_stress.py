"""
Stress test to validate global lock bottleneck vs per-tenant lock scalability.

This test demonstrates:
1. Global lock causes cross-tenant contention
2. Per-tenant locks enable linear scalability
"""

import asyncio
import time
import pytest
from unittest.mock import patch

# Test both implementations
from backend.services.analytics_store import (
    record_campaign,
    _tenant_actors,
    _get_tenant_actor,
)


@pytest.mark.asyncio
async def test_high_contention_multi_tenant_global_lock():
    """
    Stress test: 50 tenants, 100 operations each = 5000 total.
    
    With global lock: All tenants contend for same lock → slower
    Expected: High latency due to lock queue buildup
    """
    # Clear actors and disable Redis to force memory store usage
    _tenant_actors.clear()
    
    async def worker(tenant_id: str, ops: int = 100):
        """Each tenant does many operations."""
        for i in range(ops):
            await record_campaign(
                tenant_id=tenant_id,
                city=f"city_{i % 10}",
                business_type=f"biz_{i % 5}",
                cultural_score=0.9,
                expected_roi=10.0
            )
    
    with patch("backend.services.analytics_store._get_redis", return_value=None):
        start = time.perf_counter()
        
        # Create 50 tenants, each doing 100 operations
        tenants = [f"tenant_{i}" for i in range(50)]
        await asyncio.gather(*[worker(tid, 100) for tid in tenants])
        
        elapsed = time.perf_counter() - start
    
    # Verify correctness: each tenant should have 100 campaigns
    with patch("backend.services.analytics_store._get_redis", return_value=None):
        for tid in tenants:
            actor = await _get_tenant_actor(tid)
            assert actor.store.total_campaigns == 100, f"Tenant {tid} lost updates"
    
    total_ops = 50 * 100
    ops_per_sec = total_ops / elapsed
    
    print(f"\n[GLOBAL LOCK] 50 tenants × 100 ops = {total_ops} total")
    print(f"  Time: {elapsed:.3f}s")
    print(f"  Throughput: {ops_per_sec:.1f} ops/sec")
    print(f"  Latency per op: {(elapsed/total_ops)*1000:.3f}ms")
    
    # This test documents the bottleneck
    # With global lock, expect contention under high concurrency


@pytest.mark.asyncio
async def test_contention_single_vs_multi_tenant():
    """
    Compare: 1 tenant heavy load vs 50 tenants concurrent
    
    With global lock, both have same bottleneck (one lock)
    With per-tenant locks, 50 tenants should scale better
    """
    _tenant_actors.clear()
    
    async def run_single_tenant():
        """One tenant, 5000 operations (sequential under same lock)"""
        tid = "single_tenant"
        for i in range(5000):
            await record_campaign(
                tenant_id=tid,
                city="mumbai",
                business_type="retail",
                cultural_score=0.9,
                expected_roi=10.0
            )
        return tid
    
    async def run_multi_tenant():
        """50 tenants, 100 ops each (concurrent, same total ops)"""
        tenants = [f"tenant_{i}" for i in range(50)]
        await asyncio.gather(*[
            record_campaign(
                tenant_id=tid,
                city="mumbai",
                business_type="retail",
                cultural_score=0.9,
                expected_roi=10.0
            )
            for _ in range(100)
            for tid in tenants
        ])
        return tenants
    
    # Test single tenant
    start = time.perf_counter()
    await run_single_tenant()
    single_time = time.perf_counter() - start
    
    _tenant_actors.clear()
    
    # Test multi-tenant
    start = time.perf_counter()
    await run_multi_tenant()
    multi_time = time.perf_counter() - start
    
    print(f"\n[CONTENTION COMPARISON]")
    print(f"  Single tenant (5000 ops): {single_time:.3f}s")
    print(f"  50 tenants (5000 ops):    {multi_time:.3f}s")
    print(f"  Overhead ratio:           {multi_time/single_time:.2f}x")
    
    # With global lock, multi-tenant should be similar or slightly worse
    # With per-tenant locks, multi-tenant could be faster (true parallelism)


@pytest.mark.asyncio
async def test_lock_queue_buildup():
    """
    Test: Simulate burst traffic - many coroutines waiting on actor queue
    
    Measures queue wait time under contention (L5+ Actor Model)
    """
    _tenant_actors.clear()
    
    queue_wait_times = []
    
    async def measure_queue_wait(tenant_id: str):
        """Measure time spent waiting for actor queue."""
        actor = await _get_tenant_actor(tenant_id)
        request_time = time.perf_counter()
        
        future = await actor.send({
            "type": "record_campaign",
            "city": "mumbai",
            "business_type": "retail",
            "cultural_score": 0.9,
            "expected_roi": 10.0
        })
        await future
        
        wait_time = time.perf_counter() - request_time
        queue_wait_times.append(wait_time)
    
    # Burst: 200 concurrent requests
    tenants = [f"tenant_{i % 50}" for i in range(200)]
    
    start = time.perf_counter()
    await asyncio.gather(*[measure_queue_wait(tid) for tid in tenants])
    total_time = time.perf_counter() - start
    
    avg_wait = sum(queue_wait_times) / len(queue_wait_times) * 1000
    max_wait = max(queue_wait_times) * 1000
    
    print(f"\n[ACTOR QUEUE ANALYSIS] 200 concurrent requests")
    print(f"  Total time:     {total_time:.3f}s")
    print(f"  Avg wait:       {avg_wait:.3f}ms")
    print(f"  Max wait:       {max_wait:.3f}ms")
    print(f"  Queue ops:      {len(queue_wait_times)} total")
    
    # With actor model, wait times should be minimal and isolated per tenant


@pytest.mark.asyncio
async def test_tenant_isolation_correctness():
    """
    Verify: Concurrent operations on different tenants don't interfere
    Critical for data integrity (L5+ Actor Model)
    """
    _tenant_actors.clear()
    
    async def rapid_updates(tenant_id: str, iterations: int):
        """Rapid alternating read/write to test isolation."""
        with patch("backend.services.analytics_store._get_redis", return_value=None):
            for i in range(iterations):
                await record_campaign(
                    tenant_id=tenant_id,
                    city="city",
                    business_type="biz",
                    cultural_score=float(i),
                    expected_roi=float(i)
                )
    
    # Two tenants, rapid concurrent updates
    await asyncio.gather(
        rapid_updates("tenant_a", 500),
        rapid_updates("tenant_b", 500)
    )
    
    # Verify isolation via actor stores
    with patch("backend.services.analytics_store._get_redis", return_value=None):
        actor_a = await _get_tenant_actor("tenant_a")
        actor_b = await _get_tenant_actor("tenant_b")
        store_a = actor_a.store
        store_b = actor_b.store
    
    assert store_a.total_campaigns == 500
    assert store_b.total_campaigns == 500
    
    # Verify data integrity - each tenant's cumulative values should be sum of 0..499
    expected_cumulative = sum(range(500))  # 124750
    assert store_a.cumulative_cultural_score == expected_cumulative
    assert store_b.cumulative_cultural_score == expected_cumulative
    
    print(f"\n[TENANT ISOLATION] ✓ Verified")
    print(f"  Tenant A campaigns: {store_a.total_campaigns}")
    print(f"  Tenant B campaigns: {store_b.total_campaigns}")
    print(f"  Data integrity:     ✓")
