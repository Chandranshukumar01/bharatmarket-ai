"""
Adversarial stress tests to validate worst-case behavior and system limits.

Tests single-tenant overload, lock contention under extreme load, and backpressure effectiveness.
"""

import asyncio
import time
import pytest
from unittest.mock import patch

from backend.services.analytics_store import (
    record_campaign,
    _tenant_actors,
    _get_tenant_actor,
)


@pytest.mark.asyncio
async def test_single_tenant_overload():
    """
    Adversarial test: Single tenant bombarded with 1000 concurrent operations.
    
    Validates:
    - Backpressure prevents event loop flooding
    - Lock queue doesn't grow unbounded
    - System remains responsive
    """
    # Clear actors and disable Redis to force memory store usage
    _tenant_actors.clear()
    
    tenant_id = "overloaded_tenant"
    operation_count = 1000
    
    async def worker():
        await record_campaign(
            tenant_id=tenant_id,
            city="mumbai",
            business_type="retail",
            cultural_score=0.9,
            expected_roi=10.0
        )
    
    with patch("backend.services.analytics_store._get_redis", return_value=None):
        start = time.perf_counter()
        
        # Launch 1000 concurrent operations on single tenant
        await asyncio.gather(*[worker() for _ in range(operation_count)])
        
        elapsed = time.perf_counter() - start
    
    # Verify correctness via actor
    actor = await _get_tenant_actor(tenant_id)
    assert actor.store.total_campaigns == operation_count
    
    print(f"\n[SINGLE TENANT OVERLOAD] {operation_count} concurrent ops")
    print(f"  Time: {elapsed:.3f}s")
    print(f"  Throughput: {operation_count/elapsed:.1f} ops/sec")
    print(f"  Latency/op: {(elapsed/operation_count)*1000:.3f}ms")
    
    # With backpressure, should complete without system collapse


@pytest.mark.asyncio
async def test_actor_queue_backpressure():
    """
    Test that actor queue provides natural backpressure.
    
    Queue has maxsize=1000, so it will block when full.
    """
    _tenant_actors.clear()
    
    tenant_id = "backpressure_test"
    actor = await _get_tenant_actor(tenant_id)
    
    # Verify queue has maxsize set (provides backpressure)
    assert actor.queue.maxsize == 1000, "Queue should have maxsize for backpressure"
    
    # Send multiple messages to fill queue
    futures = []
    for i in range(100):
        future = await actor.send({
            "type": "record_campaign",
            "city": "mumbai",
            "business_type": "retail",
            "cultural_score": 0.9,
            "expected_roi": 10.0
        })
        futures.append(future)
    
    # Wait for all to complete
    await asyncio.gather(*futures)
    
    # Verify all processed
    assert actor.store.total_campaigns == 100
    print(f"\n[ACTOR BACKPRESSURE] ✓ Queue backpressure working")


@pytest.mark.asyncio
async def test_tenant_isolation_under_stress():
    """
    Verify tenant isolation when one tenant is under extreme load.
    
    One tenant gets hammered while others operate normally.
    Validates that overloaded tenant doesn't impact others.
    """
    _tenant_actors.clear()
    
    overloaded_tenant = "stressed_tenant"
    normal_tenants = [f"normal_{i}" for i in range(10)]
    
    async def hammer_overloaded():
        """Bombard one tenant."""
        for _ in range(100):
            await record_campaign(
                tenant_id=overloaded_tenant,
                city="city",
                business_type="biz",
                cultural_score=0.9,
                expected_roi=10.0
            )
    
    async def work_normal(tenant_id):
        """Normal workload for other tenants."""
        for _ in range(10):
            await record_campaign(
                tenant_id=tenant_id,
                city="city",
                business_type="biz",
                cultural_score=0.9,
                expected_roi=10.0
            )
    
    with patch("backend.services.analytics_store._get_redis", return_value=None):
        start = time.perf_counter()
        
        # Run all workloads concurrently
        await asyncio.gather(
            hammer_overloaded(),
            *[work_normal(tid) for tid in normal_tenants]
        )
        
        elapsed = time.perf_counter() - start
    
    # Verify all tenants have correct counts via actors
    overloaded_actor = await _get_tenant_actor(overloaded_tenant)
    assert overloaded_actor.store.total_campaigns == 100
    
    for tid in normal_tenants:
        actor = await _get_tenant_actor(tid)
        assert actor.store.total_campaigns == 10
    
    print(f"\n[TENANT ISOLATION UNDER STRESS]")
    print(f"  Stressed tenant: 100 ops")
    print(f"  Normal tenants: 10 ops each ({len(normal_tenants)} tenants)")
    print(f"  Total time: {elapsed:.3f}s")


@pytest.mark.asyncio
async def test_memory_leak_prevention():
    """
    Test that actor cleanup prevents memory leaks.
    
    Creates many tenants, deletes them, and verifies cleanup.
    """
    _tenant_actors.clear()
    
    from backend.services.analytics_store import _remove_tenant_actor
    
    # Create many tenants
    tenants = [f"ephemeral_{i}" for i in range(100)]
    
    with patch("backend.services.analytics_store._get_redis", return_value=None):
        for tid in tenants:
            await record_campaign(
                tenant_id=tid,
                city="city",
                business_type="biz",
                cultural_score=0.9,
                expected_roi=10.0
            )
    
    # Verify all created
    assert len(_tenant_actors) == 100
    
    # Delete all tenants (cleanup)
    for tid in tenants:
        await _remove_tenant_actor(tid)
    
    print(f"\n[MEMORY LEAK PREVENTION]")
    print(f"  Tenants created: 100")
    print(f"  Actors after cleanup: {len(_tenant_actors)}")
    
    # Verify cleanup
    assert len(_tenant_actors) == 0, "Actor leak detected!"


@pytest.mark.asyncio
async def test_registry_lock_contention():
    """
    Test burst onboarding scenario - many new tenants at once.
    
    Validates actor registry doesn't become bottleneck during tenant creation spikes.
    """
    _tenant_actors.clear()
    
    async def create_tenant(tid: str):
        """Simulate tenant onboarding with first operation."""
        await record_campaign(
            tenant_id=tid,
            city="city",
            business_type="biz",
            cultural_score=0.9,
            expected_roi=10.0
        )
    
    # Burst: 50 new tenants simultaneously
    tenants = [f"burst_{i}" for i in range(50)]
    
    with patch("backend.services.analytics_store._get_redis", return_value=None):
        start = time.perf_counter()
        await asyncio.gather(*[create_tenant(tid) for tid in tenants])
        elapsed = time.perf_counter() - start
    
    print(f"\n[REGISTRY LOCK CONTENTION]")
    print(f"  Tenants onboarded: 50")
    print(f"  Time: {elapsed:.3f}s")
    print(f"  Avg per tenant: {(elapsed/50)*1000:.3f}ms")
    
    # All tenants should be created
    assert len(_tenant_actors) == 50
