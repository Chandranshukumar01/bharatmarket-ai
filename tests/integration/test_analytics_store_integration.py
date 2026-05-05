"""
INTEGRATION TESTS: Analytics Store + Actor + Memory Fallback
Target: Real component interaction (not mocked)
Expected Coverage: +5-8% on analytics_store.py (pushing toward 90%)
"""

import pytest
import pytest_asyncio
import asyncio
from datetime import datetime
from apps.backend.services.analytics_store import (
    _TenantActor, _get_tenant_actor, _remove_tenant_actor,
    reset_analytics_state, record_campaign, record_prediction,
    get_overview_metrics, get_tenant_metrics, get_system_health,
    delete_user_analytics, _tenant_actors
)

pytestmark = [pytest.mark.integration, pytest.mark.slow]


# =============================================================================
# INTEGRATION: Actor + Store + Metrics (Real Memory Fallback)
# =============================================================================

@pytest.mark.asyncio
async def test_integration_actor_records_campaign_to_store():
    """
    Integration: Actor processes campaign message, updates in-memory store.
    No mocks - tests real component interaction.
    """
    await reset_analytics_state()
    
    tenant_id = "integration_test_tenant"
    
    # Record via public API (uses actor internally)
    await record_campaign(
        tenant_id=tenant_id,
        city="Mumbai",
        business_type="Retail",
        cultural_score=0.95,
        expected_roi=2.5
    )
    
    # Get actor and verify store updated
    actor = await _get_tenant_actor(tenant_id)
    
    assert actor.store.total_campaigns == 1
    assert actor.store.cumulative_cultural_score == 0.95
    assert actor.store.city_campaign_counts["mumbai"] == 1
    assert actor.store.business_campaign_counts["retail"] == 1
    
    # Cleanup
    await _remove_tenant_actor(tenant_id)


@pytest.mark.asyncio
async def test_integration_actor_records_prediction_to_store():
    """
    Integration: Actor processes prediction message, updates in-memory store.
    """
    await reset_analytics_state()
    
    tenant_id = "integration_pred_tenant"
    
    await record_prediction(
        tenant_id=tenant_id,
        city="Delhi",
        business_type="Food",
        predicted_uplift=1.8,
        confidence=0.92
    )
    
    actor = await _get_tenant_actor(tenant_id)
    
    assert actor.store.total_predictions == 1
    assert actor.store.cumulative_prediction_confidence == 0.92
    assert actor.store.city_prediction_counts["delhi"] == 1
    
    await _remove_tenant_actor(tenant_id)


@pytest.mark.asyncio
async def test_integration_multiple_tenants_isolation():
    """
    Integration: Multiple tenants have isolated stores via actors.
    Critical for multi-tenant architecture validation.
    """
    await reset_analytics_state()
    
    # Record to tenant A
    await record_campaign(
        tenant_id="tenant_a",
        city="Mumbai",
        business_type="Retail",
        cultural_score=0.9,
        expected_roi=2.0
    )
    
    # Record to tenant B
    await record_campaign(
        tenant_id="tenant_b",
        city="Delhi",
        business_type="Tech",
        cultural_score=0.8,
        expected_roi=3.0
    )
    
    # Verify isolation
    metrics_a = await get_overview_metrics("tenant_a")
    metrics_b = await get_overview_metrics("tenant_b")
    
    assert metrics_a["totalCampaigns"] == 1
    assert metrics_b["totalCampaigns"] == 1
    assert metrics_a["avg_cultural_safety_score"] != metrics_b["avg_cultural_safety_score"]
    
    await reset_analytics_state()


@pytest.mark.asyncio
async def test_integration_concurrent_message_processing():
    """
    Integration: Actor handles concurrent messages safely (FIFO ordering).
    Critical for race condition validation.
    """
    await reset_analytics_state()
    
    tenant_id = "concurrent_test"
    actor = await _get_tenant_actor(tenant_id)
    
    # Send 10 concurrent messages
    futures = []
    for i in range(10):
        future = await actor.send({
            "type": "record_campaign",
            "city": f"City{i}",
            "business_type": "Retail",
            "cultural_score": 0.5 + (i * 0.05),
            "expected_roi": 1.0 + i
        })
        futures.append(future)
    
    # Wait for all to complete
    results = await asyncio.gather(*futures, return_exceptions=True)
    
    # All should complete without exception
    for result in results:
        assert not isinstance(result, Exception), f"Exception in concurrent processing: {result}"
    
    # Verify all processed
    assert actor.store.total_campaigns == 10
    assert actor.metrics.total_processed == 10
    
    await _remove_tenant_actor(tenant_id)


@pytest.mark.asyncio
async def test_integration_metrics_accumulation():
    """
    Integration: Metrics properly accumulate across multiple operations.
    """
    await reset_analytics_state()
    
    tenant_id = "metrics_accum_test"
    
    # Perform multiple operations
    for i in range(5):
        await record_campaign(
            tenant_id=tenant_id,
            city="Mumbai",
            business_type="Retail",
            cultural_score=0.9,
            expected_roi=2.0
        )
    
    # Check metrics
    metrics = await get_tenant_metrics(tenant_id)
    
    assert metrics["status"] == "active"
    assert metrics["total_processed"] == 5
    assert metrics["max_queue_depth"] > 0
    
    # System health
    health = get_system_health()
    assert health["active_tenants"] >= 1
    assert health["total_processed_operations"] >= 5
    
    await _remove_tenant_actor(tenant_id)


@pytest.mark.asyncio
async def test_integration_delete_user_analytics_cleanup():
    """
    Integration: Delete removes actor and clears data.
    """
    await reset_analytics_state()
    
    tenant_id = "delete_test_tenant"
    
    # Add data
    await record_campaign(
        tenant_id=tenant_id,
        city="Mumbai",
        business_type="Retail",
        cultural_score=0.9,
        expected_roi=2.0
    )
    
    # Verify actor exists
    assert tenant_id in _tenant_actors
    
    # Delete (without Redis - will use memory fallback)
    result = await delete_user_analytics(tenant_id)
    
    # Actor should be removed
    assert tenant_id not in _tenant_actors
    
    # Metrics should show inactive
    metrics = await get_tenant_metrics(tenant_id)
    assert metrics["status"] == "inactive"


@pytest.mark.asyncio
async def test_integration_actor_restart_preserves_nothing():
    """
    Integration: Actor restart creates fresh state (expected behavior).
    Validates clean slate on restart.
    """
    await reset_analytics_state()
    
    tenant_id = "restart_test"
    
    # Add data
    await record_campaign(
        tenant_id=tenant_id,
        city="Mumbai",
        business_type="Retail",
        cultural_score=0.9,
        expected_roi=2.0
    )
    
    # Get actor and stop it
    actor = await _get_tenant_actor(tenant_id)
    await actor.stop()
    
    # Remove from registry
    del _tenant_actors[tenant_id]
    
    # Create new actor (simulates restart)
    new_actor = await _get_tenant_actor(tenant_id)
    
    # New actor should have fresh state
    assert new_actor.store.total_campaigns == 0
    
    await _remove_tenant_actor(tenant_id)


@pytest.fixture(autouse=True)
async def cleanup():
    """Cleanup after each integration test."""
    yield
    await reset_analytics_state()
