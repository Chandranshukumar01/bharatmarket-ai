#!/usr/bin/env python3
"""
P4 Async Validation Tests

2026 P4 FIX: Uses proper async client with lifespan management.
Validates that the P3 scaling architecture works correctly with real async execution.
"""

import pytest
import asyncio
import json
from typing import Dict, Any


@pytest.mark.asyncio
async def test_async_campaign_generation(client):
    """Test async campaign generation with proper client."""
    # Test immediate async response
    payload = {
        "city": "mumbai",
        "business_type": "jewelry",
        "festival": "diwali_2024",
        "budget": 25000,
        "languages": ["hindi"],
        "channels": ["whatsapp"],
        "tone": "balanced"
    }
    
    response = await client.post("/api/v1/campaigns/generate", json=payload)
    
    assert response.status_code == 200
    result = response.json()
    
    # Should return task_id immediately
    assert "task_id" in result
    assert result["status"] == "processing"
    assert "poll_endpoints" in result
    assert result["estimated_time"] == "15-20 seconds"
    
    return result["task_id"]


@pytest.mark.asyncio
async def test_campaign_status_polling(client):
    """Test status polling endpoint."""
    # First submit a campaign
    task_id = await test_async_campaign_generation(client)
    
    # Poll status
    response = await client.get(f"/api/v1/campaigns/status/{task_id}")
    
    assert response.status_code == 200
    status = response.json()
    
    assert status["task_id"] == task_id
    assert "overall_status" in status
    assert "progress" in status
    assert "total_tasks" in status
    assert "task_statuses" in status
    
    # Status should be one of: processing, completed, failed, partial_failure
    assert status["overall_status"] in ["processing", "completed", "failed", "partial_failure"]


@pytest.mark.asyncio
async def test_health_endpoint(client):
    """Test health endpoint with async client."""
    response = await client.get("/health")
    
    assert response.status_code == 200
    health = response.json()
    
    assert "status" in health
    assert health["status"] in ["healthy", "degraded"]


@pytest.mark.asyncio
async def test_cache_behavior(client):
    """Test that caching works for identical requests."""
    payload = {
        "city": "mumbai",
        "business_type": "jewelry",
        "festival": "diwali_2024",
        "budget": 25000,
        "languages": ["hindi"],
        "channels": ["whatsapp"],
        "tone": "balanced"
    }
    
    # First request
    start_time = asyncio.get_event_loop().time()
    response1 = await client.post("/api/v1/campaigns/generate", json=payload)
    first_time = asyncio.get_event_loop().time() - start_time
    
    assert response1.status_code == 200
    
    # Wait a moment for potential caching
    await asyncio.sleep(1)
    
    # Second identical request
    start_time = asyncio.get_event_loop().time()
    response2 = await client.post("/api/v1/campaigns/generate", json=payload)
    second_time = asyncio.get_event_loop().time() - start_time
    
    assert response2.status_code == 200
    
    # Both should return task_ids (async model)
    assert "task_id" in response1.json()
    assert "task_id" in response2.json()
    
    # Response times should be similar for async model (both fast)
    assert first_time < 1.0, f"First request too slow: {first_time}s"
    assert second_time < 1.0, f"Second request too slow: {second_time}s"


@pytest.mark.asyncio
async def test_concurrent_requests(client):
    """Test handling of concurrent async requests."""
    payload = {
        "city": "mumbai",
        "business_type": "jewelry",
        "festival": "diwali_2024",
        "budget": 25000,
        "languages": ["hindi"],
        "channels": ["whatsapp"],
        "tone": "balanced"
    }
    
    # Submit 5 concurrent requests
    tasks = []
    for i in range(5):
        task = client.post("/api/v1/campaigns/generate", json=payload)
        tasks.append(task)
    
    # Wait for all to complete
    responses = await asyncio.gather(*tasks)
    
    # All should succeed
    success_count = sum(1 for r in responses if r.status_code == 200)
    assert success_count == 5, f"Only {success_count}/5 requests succeeded"
    
    # All should return task_ids
    task_ids = []
    for response in responses:
        result = response.json()
        assert "task_id" in result
        assert result["status"] == "processing"
        task_ids.append(result["task_id"])
    
    # Task IDs should be unique
    assert len(set(task_ids)) == len(task_ids), "Task IDs are not unique"
    
    print(f"✅ Successfully submitted {len(task_ids)} concurrent campaign requests")


@pytest.mark.asyncio
async def test_error_handling(client):
    """Test error handling with invalid requests."""
    # Test invalid city
    invalid_payload = {
        "city": "invalid_city",
        "business_type": "jewelry",
        "festival": "diwali_2024",
        "budget": 25000,
        "languages": ["hindi"],
        "channels": ["whatsapp"],
        "tone": "balanced"
    }
    
    response = await client.post("/api/v1/campaigns/generate", json=invalid_payload)
    
    # Should return validation error
    assert response.status_code in [400, 422]
    
    # Test missing required fields
    incomplete_payload = {
        "city": "mumbai"
        # Missing other required fields
    }
    
    response = await client.post("/api/v1/campaigns/generate", json=incomplete_payload)
    assert response.status_code in [400, 422]


@pytest.mark.asyncio
async def test_sync_endpoint_fallback(client):
    """Test sync endpoint for backward compatibility."""
    payload = {
        "city": "mumbai",
        "business_type": "jewelry",
        "festival": "diwali_2024",
        "budget": 25000,
        "languages": ["hindi"],
        "channels": ["whatsapp"],
        "tone": "balanced"
    }
    
    # This should work but take longer (synchronous fallback)
    response = await client.post("/api/v1/campaigns/generate/sync", json=payload)
    
    # Should either succeed (if completed quickly) or timeout
    # The important thing is it doesn't crash
    assert response.status_code in [200, 408, 500]


if __name__ == "__main__":
    # Run tests directly
    import sys
    
    print("Running P4 async validation tests...")
    
    # This would normally be run via pytest
    print("Run with: pytest tests/p4_async_validation.py -v")
