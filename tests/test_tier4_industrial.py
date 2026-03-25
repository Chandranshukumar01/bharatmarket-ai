import pytest
import asyncio
import json
import os
import logging
import inspect
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime

from backend.utils.async_singleflight import AsyncSingleflight
from backend.services.self_healing import SelfHealingManager, RemediationPolicy
from backend.utils.governance import GovernanceManager

# Enable debug logging for singleflight
logging.basicConfig(level=logging.DEBUG)
logging.getLogger("backend.utils.async_singleflight").setLevel(logging.DEBUG)

@pytest.mark.asyncio
async def test_distributed_coalescing_logic():
    """Test the logic of distributed coalescing in AsyncSingleflight."""
    mock_redis = AsyncMock()
    mock_pubsub = AsyncMock()
    mock_redis.pubsub.return_value = mock_pubsub
    
    # Mock Redis responses for leadership
    mock_redis.set.return_value = True # We are leader
    
    sf = AsyncSingleflight(redis_client=mock_redis, namespace="test")
    
    call_count = 0
    async def expensive_op():
        nonlocal call_count
        call_count += 1
        stack = inspect.stack()
        caller = stack[1].function if len(stack) > 1 else "unknown"
        print(f"DEBUG: Executing expensive_op for key1 (call {call_count}), caller={caller}, sf_id={id(sf)}")
        await asyncio.sleep(0.1)
        return "success"
    
    # Run two requests
    results = await asyncio.gather(
        sf.do("key1", expensive_op),
        sf.do("key1", expensive_op)
    )
    
    print(f"\nSingleflight Stats: {sf.get_stats()}")
    
    assert results == ["success", "success"]
    assert call_count == 1 # Coalesced locally
    assert mock_redis.set.called # Distributed lock attempted

@pytest.mark.asyncio
async def test_self_healing_policy_remediation():
    """Test policy-driven remediation in SelfHealingManager."""
    manager = SelfHealingManager()
    
    mock_action = AsyncMock()
    policy = RemediationPolicy(
        service_name="test_service",
        failure_threshold=2,
        action=mock_action
    )
    manager.register_policy(policy)
    
    # Simulate failures
    await manager._handle_failure("test_service", mock_action)
    assert mock_action.call_count == 0 # Below threshold
    
    await manager._handle_failure("test_service", mock_action)
    assert mock_action.call_count == 1 # Threshold reached, healed

@pytest.mark.asyncio
async def test_ai_governance_logging():
    """Test ISO/IEC 42001 compliant auditing."""
    log_file = "logs/test_governance.jsonl"
    if os.path.exists(log_file):
        os.remove(log_file)
        
    gm = GovernanceManager(audit_log_path=log_file)
    
    decision_id = await gm.log_decision(
        model_name="gemini-pro",
        input_data={"prompt": "hello"},
        output_data="world",
        confidence=0.95,
        tags=["ethical", "safe"]
    )
    
    assert decision_id is not None
    assert os.path.exists(log_file)
    
    with open(log_file, "r") as f:
        log_entry = json.loads(f.readline())
        assert log_entry["decision_id"] == decision_id
        assert log_entry["model_name"] == "gemini-pro"
        assert "ethical" in log_entry["compliance_tags"]

@pytest.mark.asyncio
async def test_dpdp_compliance_guard():
    """Test DPDP Section 6/12(4) automated checks."""
    gm = GovernanceManager()
    
    # Case 1: Missing consent
    assert await gm.verify_dpdp_compliance({"id": "123"}) is False
    
    # Case 2: Forbidden PII (Aadhaar)
    assert await gm.verify_dpdp_compliance({
        "id": "123", 
        "consent_given": True, 
        "aadhaar": "xxxx-xxxx-xxxx"
    }) is False
    
    # Case 3: Valid compliant data
    assert await gm.verify_dpdp_compliance({
        "id": "123", 
        "consent_given": True, 
        "name": "Test User"
    }) is True
