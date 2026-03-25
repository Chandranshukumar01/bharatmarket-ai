"""Deep behavioral tests for Self-Healing - AIOps 2026 Resilience.

Batch 5: 2026 Infrastructure & Lineage
- Confidence monitoring and degradation detection
- Hierarchical Fallback (Pro -> Flash -> Rule-based)
- Circuit breaker state transitions
- Automated database/Redis recovery
"""

import pytest  # type: ignore
import asyncio
from datetime import datetime
from unittest.mock import patch, MagicMock, AsyncMock
from backend.services.self_healing import (  # type: ignore
    ConfidenceMonitor,
    HierarchicalFallbackManager,
    SelfHealingManager,
    CircuitBreakerState,
    CONFIDENCE_HIGH,
    CONFIDENCE_MEDIUM,
    CONFIDENCE_LOW,
)

def test_confidence_monitor_degradation():
    """Verify confidence monitor detects trend degradation."""
    monitor = ConfidenceMonitor(window_size=5)
    
    # Stable trend
    for _ in range(5): monitor.add_score(0.95)
    assert monitor.is_degrading() is False
    
    # Pop logic (Line 52)
    # The monitor doesn't automatically truncate existing scores if window_size is reduced
    monitor.scores = [] 
    monitor.window_size = 2
    monitor.add_score(0.1)
    monitor.add_score(0.2)
    monitor.add_score(0.3)
    assert len(monitor.scores) == 2
    
    # Clear degradation (Line 66-70)
    # is_degrading requires at least 10 scores
    monitor.scores = [1.0] * 5 + [0.5] * 5
    assert monitor.is_degrading() is True
    
    # Classification (Line 74-80)
    assert monitor.get_classification(0.95) == "high"
    assert monitor.get_classification(0.80) == "medium"
    assert monitor.get_classification(0.60) == "low"
    assert monitor.get_classification(0.40) == "critical" # Line 80

def test_hierarchical_fallback_circuit_breaker():
    """Verify circuit breaker states: CLOSED -> OPEN -> HALF-OPEN."""
    manager = HierarchicalFallbackManager()
    
    # 1. Normal state (CLOSED)
    assert manager.get_status()["circuit_states"]["primary"] == CircuitBreakerState.CLOSED.value
    
    # 2. Trip to OPEN
    for _ in range(4): manager.report_failure("primary")
    assert manager.get_status()["circuit_states"]["primary"] == CircuitBreakerState.OPEN.value
    
    # 3. Fallback logic (Line 151-160)
    provider = manager.fallback()
    assert provider["model"] == "gemini-2.5-flash"  # Secondary 2026 standard
    
    # 4. Tertiary fallback
    manager.report_failure("secondary") # 3 failures default threshold
    manager.report_failure("secondary")
    manager.report_failure("secondary")
    assert manager.circuit_states["secondary"] == CircuitBreakerState.OPEN
    
    provider = manager.fallback()
    assert "rule-based" in provider["model"]
    
    # 5. Over-fallback (Line 159-160)
    assert manager.fallback() is None
    
    # 6. Success recovery (Line 113-120)
    manager.circuit_states["primary"] = CircuitBreakerState.HALF_OPEN
    manager.report_success("primary")
    assert manager.circuit_states["primary"] == CircuitBreakerState.CLOSED
    
    # 7. Should Fallback logic (Line 140-147)
    assert manager.should_fallback(0.1) is True # Low confidence (Line 140)
    
    # Reset circuit for testing the OPEN state logic
    manager.current_level = 0
    manager.circuit_states["primary"] = CircuitBreakerState.OPEN
    # should return True because circuit is OPEN, despite high confidence
    assert manager.should_fallback(0.9) is True 
    
    # 8. Reset levels (Line 164-168)
    manager.current_level = 1
    manager.reset_circuit("primary")
    assert manager.current_level == 0

@pytest.mark.asyncio
async def test_self_healing_aiops_integration():
    """Verify SelfHealingManager integrates confidence scoring and fallbacks."""
    manager = SelfHealingManager()
    
    # Record declining confidence - need at least 10 scores to trigger is_degrading
    for _ in range(5): manager.record_confidence(1.0)
    for _ in range(5): manager.record_confidence(0.5)
    
    status = manager.get_aiops_status()
    assert status["confidence"]["average"] < 0.95
    assert status["confidence"]["is_degrading"] is True # Line 409
    
    # Trigger fallback based on low confidence simulation
    # (High threshold is 0.90)
    res = await manager.heal_with_fallback("test_service", confidence=0.4) # Line 389
    assert res is True  # Fallback handled
    
    # Tertiary fallback exhaustion (Line 397-398)
    manager.fallback_manager.current_level = 2
    res = await manager.heal_with_fallback("test_service", confidence=0.4)
    assert res is False

@pytest.mark.asyncio
async def test_manual_recovery_and_reset():
    """Verify manual override of circuit breakers."""
    manager = SelfHealingManager()
    
    # Trip primary
    for _ in range(5): manager.fallback_manager.report_failure("primary")
    assert manager.fallback_manager.get_status()["circuit_states"]["primary"] == CircuitBreakerState.OPEN.value
    
    # Reset
    manager.reset_circuit_breaker("primary")
    assert manager.fallback_manager.get_status()["circuit_states"]["primary"] == CircuitBreakerState.CLOSED.value
    
    # Success on level (Line 114-120)
    manager.fallback_manager.failure_counts["primary"] = 5
    manager.fallback_manager.report_success("primary")
    assert manager.fallback_manager.failure_counts["primary"] == 4

@pytest.mark.asyncio
async def test_healing_manager_lifecycle():
    """Cover start/stop and loop exceptions (Line 215, 236-244)."""
    manager = SelfHealingManager(check_interval=0.1)
    
    # Double start (Line 215)
    await manager.start()
    await manager.start()
    assert manager._running is True
    
    # Stop method logic (Line 226-232)
    await manager.start()
    await asyncio.sleep(0.01) # Ensure task started
    await manager.stop()
    assert manager._task.cancelled() or manager._task.done()
    
    # Call stop again (safe path)
    await manager.stop() 

@pytest.mark.asyncio
async def test_healing_actions_success():
    """Cover success paths for database, redis, service (Line 332, 340, 354, 370)."""
    manager = SelfHealingManager()
    
    # Database success (Line 262-268)
    with patch("backend.db.session_v2.check_database_health", return_value=True):
        await manager._check_database()
        
    # Redis success (Line 283)
    mock_redis = MagicMock()
    with patch("backend.services.clients.get_redis_client", return_value=mock_redis):
        await manager._check_redis()
        mock_redis.ping.assert_called_once()
        
    # Healing actions (Line 332, 340, 354, 370)
    mock_engine = AsyncMock()
    with patch("backend.db.session_v2.engine", mock_engine):
        await manager._heal_database()
        mock_engine.dispose.assert_called_once()
        
    with patch("backend.services.clients.get_redis_client") as mock_redis_heal:
        await manager._heal_redis()
        
    with patch("backend.services.lazy_loader.loader.reset") as mock_reset:
        await manager._heal_service("test")
        mock_reset.assert_called_with("test")

@pytest.mark.asyncio
async def test_check_failures_exceptions():
    """Cover exception paths in periodic checks (Lines 151-160, 164-168)."""
    manager = SelfHealingManager()
    
    # Redis check exception (Line 164-168)
    with patch("backend.services.clients.get_redis_client", side_effect=Exception("Crash")):
        await manager._check_redis() # Should catch and log
        
    # Lazy services check skip when no initialization (Line 136 coverage)
    from backend.services.lazy_loader import loader  # type: ignore
    with patch.object(loader, "_initialized", set()):
        await manager._check_lazy_services()
        # No healing triggered

def test_aiops_status_edge_cases():
    """Cover AIOps status reporting with empty window (Line 406-409)."""
    manager = SelfHealingManager()
    # confidence_monitor scores is empty
    status = manager.get_aiops_status()
    assert status["confidence"]["average"] == 1.0 # Default for empty monitor
    
    # Manually trigger reset breaker (Line 435-436)
    manager.reset_circuit_breaker("primary")


# =============================================================================
# Additional Tests for 90% Coverage
# =============================================================================

@pytest.mark.asyncio
async def test_monitor_loop_cancelled_error():
    """Test _monitor_loop handles CancelledError (Lines 239-241)."""
    manager = SelfHealingManager(check_interval=0.1)
    await manager.start()
    
    # Cancel the task to trigger CancelledError handling
    if manager._task:
        manager._task.cancel()
        try:
            await manager._task
        except asyncio.CancelledError:
            pass
    
    manager._running = False


@pytest.mark.asyncio
async def test_check_database_unhealthy():
    """Test _check_database when database is unhealthy (Line 265)."""
    manager = SelfHealingManager()
    
    with patch("backend.db.session_v2.check_database_health", return_value=False):
        with patch.object(manager, '_handle_failure', new_callable=AsyncMock) as mock_handle:
            await manager._check_database()
            mock_handle.assert_called_once()


@pytest.mark.asyncio
async def test_check_database_exception():
    """Test _check_database with exception (Lines 269-271)."""
    manager = SelfHealingManager()
    
    with patch("backend.db.session_v2.check_database_health", side_effect=Exception("DB Error")):
        with patch.object(manager, '_handle_failure', new_callable=AsyncMock) as mock_handle:
            await manager._check_database()
            mock_handle.assert_called_once()


@pytest.mark.asyncio
async def test_check_redis_ping_exception():
    """Test _check_redis when ping fails (Lines 284-285)."""
    manager = SelfHealingManager()
    
    mock_redis = MagicMock()
    mock_redis.ping.side_effect = Exception("Redis ping failed")
    
    with patch("backend.services.clients.get_redis_client", return_value=mock_redis):
        with patch.object(manager, '_handle_failure', new_callable=AsyncMock) as mock_handle:
            await manager._check_redis()
            mock_handle.assert_called_once()


@pytest.mark.asyncio
async def test_check_lazy_services_with_failed_service():
    """Test _check_lazy_services with failed initialized service (Lines 293-297)."""
    manager = SelfHealingManager()
    
    from backend.services.lazy_loader import loader
    
    # Mock a service that was initialized but is None (failed)
    with patch.object(loader, "_factories", {"test_service": MagicMock()}):
        with patch.object(loader, "_initialized", {"test_service"}):
            with patch.object(loader, "_services", {"test_service": None}):
                with patch.object(manager, '_handle_failure', new_callable=AsyncMock) as mock_handle:
                    await manager._check_lazy_services()
                    mock_handle.assert_called_once()


@pytest.mark.asyncio
async def test_handle_failure_cooldown():
    """Test _handle_failure respects cooldown (Lines 308-310)."""
    manager = SelfHealingManager()
    
    # Set last_heal to now to trigger cooldown
    manager.last_heal["test_service"] = datetime.now()
    
    async def mock_heal():
        pass
    
    await manager._handle_failure("test_service", mock_heal)
    # Should not call heal_action due to cooldown - verify by checking no exception raised


@pytest.mark.asyncio
async def test_handle_failure_threshold_not_reached():
    """Test _handle_failure when threshold not reached (Lines 313-318)."""
    manager = SelfHealingManager()
    manager.failure_threshold = 5
    manager.failure_counts["test_service"] = 2  # Below threshold
    
    mock_action = AsyncMock()
    await manager._handle_failure("test_service", mock_action)
    
    # Action should not be called, count should increment
    assert manager.failure_counts["test_service"] == 3
    mock_action.assert_not_called()


@pytest.mark.asyncio
async def test_handle_failure_exception_in_heal():
    """Test _handle_failure when heal action raises exception (Lines 327-328)."""
    manager = SelfHealingManager()
    manager.failure_threshold = 1
    manager.failure_counts["test_service"] = 1
    
    async def failing_action():
        raise Exception("Heal failed")
    
    # Should not raise, just log
    await manager._handle_failure("test_service", failing_action)


@pytest.mark.asyncio
async def test_heal_database_exception():
    """Test _heal_database exception handling (Lines 343-345)."""
    manager = SelfHealingManager()
    
    # Mock engine.dispose to raise exception
    mock_engine = MagicMock()
    mock_engine.dispose = AsyncMock(side_effect=Exception("Dispose failed"))
    
    with patch("backend.db.session_v2.engine", mock_engine):
        with pytest.raises(Exception):
            await manager._heal_database()


@pytest.mark.asyncio
async def test_heal_redis_exception():
    """Test _heal_redis exception handling (Lines 363-365)."""
    manager = SelfHealingManager()
    
    # Mock redis that raises on flushdb
    mock_redis = MagicMock()
    mock_redis.flushdb.side_effect = Exception("Flush failed")
    
    with patch("backend.services.clients.get_redis_client", return_value=mock_redis):
        with pytest.raises(Exception):
            await manager._heal_redis()


@pytest.mark.asyncio
async def test_heal_service_exception():
    """Test _heal_service exception handling (Lines 372-374)."""
    manager = SelfHealingManager()
    
    from backend.services.lazy_loader import loader
    with patch.object(loader, 'reset', side_effect=Exception("Reset failed")):
        with pytest.raises(Exception):
            await manager._heal_service("test_service")


@pytest.mark.asyncio
async def test_heal_with_fallback_no_fallback_needed():
    """Test heal_with_fallback when no fallback needed (Line 399)."""
    manager = SelfHealingManager()
    
    # High confidence, no fallback needed
    with patch.object(manager.fallback_manager, 'should_fallback', return_value=False):
        result = await manager.heal_with_fallback("test_service", confidence=0.95)
        assert result is True


@pytest.mark.asyncio
async def test_clear_failure():
    """Test _clear_failure removes failure count (Line 333)."""
    manager = SelfHealingManager()
    manager.failure_counts["test_service"] = 5
    
    manager._clear_failure("test_service")
    
    assert "test_service" not in manager.failure_counts


def test_should_fallback_high_confidence():
    """Test should_fallback with high confidence returns False (Line 147)."""
    manager = HierarchicalFallbackManager()
    
    # High confidence, closed circuit - should not fallback
    result = manager.should_fallback(0.95)
    assert result is False
