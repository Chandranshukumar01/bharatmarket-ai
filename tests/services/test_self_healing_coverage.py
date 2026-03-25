import pytest
import asyncio
from unittest.mock import MagicMock, patch, AsyncMock
from datetime import datetime, timedelta
from backend.services.self_healing import (
    ConfidenceMonitor,
    HierarchicalFallbackManager,
    SelfHealingManager,
    CircuitBreakerState,
    get_self_healing
)

@pytest.fixture
def monitor():
    return ConfidenceMonitor(window_size=10)

def test_confidence_monitor_degradation(monitor):
    # lines 64-72
    for _ in range(5): monitor.add_score(1.0)
    for _ in range(5): monitor.add_score(0.7)
    # Average 1st half: 1.0, 2nd half: 0.7. Diff 0.3 > 0.15
    assert monitor.is_degrading() is True
    
    # Classification (lines 78-82)
    assert monitor.get_classification(0.95) == "high"
    assert monitor.get_classification(0.75) == "medium"
    assert monitor.get_classification(0.55) == "low"
    assert monitor.get_classification(0.4) == "critical"

def test_fallback_manager_logic():
    # lines 116-136, 153-162
    fm = HierarchicalFallbackManager()
    primary = fm.FALLBACK_CHAIN[0]["name"]
    secondary = fm.FALLBACK_CHAIN[1]["name"]
    
    # Failure threshold (line 133-136)
    for _ in range(3): fm.report_failure(primary)
    assert fm.circuit_states[primary] == CircuitBreakerState.OPEN
    assert fm.should_fallback(0.8) is True
    
    # Fallback execution (line 153-159)
    next_provider = fm.fallback()
    assert next_provider["name"] == secondary
    assert fm.current_level == 1
    
    # End of chain (line 161)
    fm.current_level = 2
    assert fm.fallback() is None
    
    # Success in half-open (line 119-122)
    fm.circuit_states[secondary] = CircuitBreakerState.HALF_OPEN
    fm.report_success(secondary)
    assert fm.circuit_states[secondary] == CircuitBreakerState.CLOSED

@pytest.mark.asyncio
async def test_self_healing_check_and_heal():
    # lines 254-265, 313-338
    manager = SelfHealingManager(check_interval=1)
    
    with patch.object(manager, '_check_database', AsyncMock()) as m_db, \
         patch.object(manager, '_check_redis', AsyncMock()) as m_redis, \
         patch.object(manager, '_check_lazy_services', AsyncMock()) as m_lazy, \
         patch.object(manager, '_run_security_audit', AsyncMock()) as m_audit:
        
        manager.last_audit = datetime.now() - timedelta(hours=2)
        await manager._check_and_heal()
        m_db.assert_called()
        m_redis.assert_called()
        m_lazy.assert_called()
        m_audit.assert_called()

@pytest.mark.asyncio
async def test_handle_failure_resilience(manager=None):
    if manager is None: manager = SelfHealingManager()
    
    # lines 313-338 (cooldown and heal)
    heal_mock = AsyncMock()
    
    # 1. Failure below threshold
    await manager._handle_failure("test_svc", heal_mock)
    assert manager.failure_counts["test_svc"] == 1
    heal_mock.assert_not_called()
    
    # 2. Reach threshold
    manager.failure_counts["test_svc"] = 2
    await manager._handle_failure("test_svc", heal_mock)
    heal_mock.assert_called_once()
    assert manager.failure_counts["test_svc"] == 0
    
    # 3. Cooldown (line 317-319)
    heal_mock.reset_mock()
    await manager._handle_failure("test_svc", heal_mock)
    heal_mock.assert_not_called()

@pytest.mark.asyncio
async def test_heal_database_redis_coverage():
    # lines 347-355, 359-375
    manager = SelfHealingManager()
    
    with patch("backend.db.session_v2.engine") as mock_engine:
        await manager._heal_database()
        mock_engine.dispose.assert_called()
        
    with patch("backend.services.clients.get_redis_client") as mock_redis_factory:
        mock_redis = mock_redis_factory.return_value
        await manager._heal_redis()
        mock_redis.flushdb.assert_called()

@pytest.mark.asyncio
async def test_security_audit_drift_feedback():
    # lines 461-470, 472-485
    manager = SelfHealingManager()
    
    # Audit vulnerable
    manager.red_team.run_audit_cycle = AsyncMock(return_value={"status": "vulnerable", "bypass_rate": 0.2})
    await manager._run_security_audit()
    
    # Drift critical
    manager.drift_monitor.detect_drift = MagicMock(return_value={"drift_detected": True, "mae": 0.6})
    with patch.object(manager.fallback_manager, 'fallback') as mock_fallback:
        await manager.report_prediction_feedback(1.0, 1.6)
        mock_fallback.assert_called()

@pytest.mark.asyncio
async def test_start_stop_coverage():
    # lines 219-237
    manager = SelfHealingManager()
    with patch("asyncio.create_task") as mock_task:
        await manager.start()
        assert manager._running is True
        mock_task.assert_called()
        
        await manager.stop()
        assert manager._running is False

def test_singleton_and_status():
    s1 = get_self_healing()
    s2 = get_self_healing()
    assert s1 is s2
    
    status = s1.get_status()
    assert "failure_counts" in status
    
    aiops = s1.get_aiops_status()
    assert "confidence" in aiops

@pytest.mark.asyncio
async def test_check_lazy_services_failure():
    # lines 300-310
    manager = SelfHealingManager()
    from backend.services.lazy_loader import loader
    with patch.object(loader, '_factories', {"svc": 1}), \
         patch.object(loader, '_initialized', {"svc"}), \
         patch.object(loader, '_services', {"svc": None}):
        with patch.object(manager, '_handle_failure', AsyncMock()) as mock_handle:
            await manager._check_lazy_services()
            mock_handle.assert_called()
