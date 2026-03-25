"""Unit tests for Self-Healing Manager."""

import pytest
import asyncio
from datetime import datetime, timedelta
from unittest.mock import patch, MagicMock, AsyncMock
from backend.services.self_healing import SelfHealingManager, self_healing_manager

@pytest.fixture
def manager():
    """Fixture for SelfHealingManager."""
    return SelfHealingManager(check_interval=1)

@pytest.mark.asyncio
async def test_start_stop(manager):
    """Test start and stop loop."""
    with patch.object(manager, "_monitor_loop", return_value=AsyncMock()) as mock_loop:
        await manager.start()
        assert manager._running is True
        assert manager._task is not None
        
        await manager.stop()
        assert manager._running is False
        assert manager._task.cancelled()

@pytest.mark.asyncio
async def test_handle_failure_threshold(manager):
    """Test failure threshold before healing."""
    heal_action = AsyncMock()
    service = "test_service"
    
    # 1. First failure
    await manager._handle_failure(service, heal_action)
    assert manager.failure_counts[service] == 1
    heal_action.assert_not_called()
    
    # 2. Second failure
    await manager._handle_failure(service, heal_action)
    assert manager.failure_counts[service] == 2
    heal_action.assert_not_called()
    
    # 3. Third failure (threshold hit)
    manager.failure_threshold = 3
    await manager._handle_failure(service, heal_action)
    assert manager.failure_counts[service] == 0 # Reset after heal
    heal_action.assert_called_once()

@pytest.mark.asyncio
async def test_handle_failure_cooldown(manager):
    """Test healing cooldown."""
    heal_action = AsyncMock()
    service = "test_service"
    manager.failure_threshold = 1
    
    # Initial heal
    await manager._handle_failure(service, heal_action)
    assert heal_action.call_count == 1
    
    # Immediate second failure (should skip due to cooldown)
    await manager._handle_failure(service, heal_action)
    assert heal_action.call_count == 1 # Still 1
    
    # Advance time (mock)
    manager.last_heal[service] = datetime.now() - timedelta(minutes=10)
    await manager._handle_failure(service, heal_action)
    assert heal_action.call_count == 2

@pytest.mark.asyncio
async def test_check_database_unhealthy(manager):
    """Test database health check failure and healing."""
    with patch("backend.db.session_v2.check_database_health", new_callable=AsyncMock) as mock_health, \
         patch.object(manager, "_heal_database", new_callable=AsyncMock) as mock_heal:
        
        mock_health.return_value = False
        manager.failure_threshold = 1
        
        await manager._check_database()
        mock_heal.assert_called_once()

@pytest.mark.asyncio
async def test_check_redis_failure(manager):
    """Test Redis failure and healing."""
    with patch("backend.services.clients.get_redis_client") as mock_redis_get, \
         patch.object(manager, "_heal_redis", new_callable=AsyncMock) as mock_heal:
        
        mock_redis = MagicMock()
        mock_redis.ping.side_effect = Exception("Redis Down")
        mock_redis_get.return_value = mock_redis
        
        manager.failure_threshold = 1
        await manager._check_redis()
        mock_heal.assert_called_once()

@pytest.mark.asyncio
async def test_check_lazy_services(manager):
    """Test healing of failed lazy services."""
    from backend.services.lazy_loader import loader
    
    with patch.object(loader, "_factories", {"svc1": MagicMock()}), \
         patch.object(loader, "_initialized", {"svc1"}), \
         patch.object(loader, "_services", {"svc1": None}), \
         patch.object(manager, "_heal_service", new_callable=AsyncMock) as mock_heal:
        
        manager.failure_threshold = 1
        await manager._check_lazy_services()
        mock_heal.assert_called_once_with("svc1")

def test_get_status(manager):
    """Test status report."""
    manager._running = True
    manager.failure_counts = {"db": 2}
    status = manager.get_status()
    assert status["running"] is True
    assert status["failure_counts"]["db"] == 2

@pytest.mark.asyncio
async def test_healing_actions_execution(manager):
    """Test actual healing methods execution."""
    # Heal DB
    with patch("backend.db.session_v2.engine", new_callable=AsyncMock) as mock_engine:
        await manager._heal_database()
        mock_engine.dispose.assert_called_once()
    
    # Heal Redis
    with patch("backend.services.clients.get_redis_client") as mock_redis_get:
        mock_redis = MagicMock()
        mock_redis_get.return_value = mock_redis
        await manager._heal_redis()
        mock_redis.flushdb.assert_called_once()
    
    # Heal Service
    with patch("backend.services.self_healing.loader") as mock_loader:
        await manager._heal_service("test_svc")
        mock_loader.reset.assert_called_with("test_svc")

@pytest.mark.asyncio
async def test_monitor_loop_execution(manager):
    """Test one iteration of monitor loop."""
    manager._running = True
    with patch.object(manager, "_check_and_heal", new_callable=AsyncMock) as mock_check:
        # Mock sleep to raise CancelledError on first call after check
        with patch("asyncio.sleep", side_effect=[asyncio.CancelledError()]):
            await manager._monitor_loop()
            mock_check.assert_called_once()


@pytest.mark.asyncio
async def test_check_database_healthy_clears_failure(manager):
    """Test that healthy database clears previous failure count."""
    with patch("backend.db.session_v2.check_database_health", new_callable=AsyncMock) as mock_health:
        mock_health.return_value = True
        manager.failure_counts["database"] = 2
        
        await manager._check_database()
        assert "database" not in manager.failure_counts

@pytest.mark.asyncio
async def test_check_database_exception(manager):
    """Test exception during database health check."""
    with patch("backend.db.session_v2.check_database_health", side_effect=Exception("DB Error")), \
         patch.object(manager, "_handle_failure", new_callable=AsyncMock) as mock_handle:
        
        await manager._check_database()
        mock_handle.assert_called_once_with("database", manager._heal_database)

@pytest.mark.asyncio
async def test_check_redis_healthy_clears_failure(manager):
    """Test that healthy Redis clears previous failure count."""
    with patch("backend.services.clients.get_redis_client") as mock_redis_get:
        mock_redis = MagicMock()
        mock_redis.ping.return_value = True
        mock_redis_get.return_value = mock_redis
        manager.failure_counts["redis"] = 2
        
        await manager._check_redis()
        assert "redis" not in manager.failure_counts

@pytest.mark.asyncio
async def test_healing_action_exception(manager):
    """Test exception during a healing action."""
    heal_action = AsyncMock(side_effect=Exception("Heal Failed"))
    manager.failure_threshold = 1
    
    # Should catch exception and log error (covered by coverage)
    await manager._handle_failure("fail_service", heal_action)
    # failure_counts is NOT reset if healing fails? 
    # Actually code says: 
    # try: await heal_action(); self.failure_counts[service] = 0
    # So if it fails, count remains.
    assert manager.failure_counts["fail_service"] == 1

@pytest.mark.asyncio
async def test_check_and_heal_trigger(manager):
    """Test _check_and_heal orchestrates checks."""
    with patch.object(manager, "_check_database", new_callable=AsyncMock) as m1, \
         patch.object(manager, "_check_redis", new_callable=AsyncMock) as m2, \
         patch.object(manager, "_check_lazy_services", new_callable=AsyncMock) as m3:
        
        await manager._check_and_heal()
        m1.assert_called_once()
        m2.assert_called_once()
        m3.assert_called_once()

@pytest.mark.asyncio
async def test_healing_methods_exceptions(manager):
    """Test exceptions in underlying healing methods for coverage."""
    # DB heal fail
    with patch("backend.db.session_v2.engine", side_effect=Exception("Engine Fail")):
        with pytest.raises(Exception):
            await manager._heal_database()
    
    # Redis heal fail
    with patch("backend.services.clients.get_redis_client", side_effect=Exception("Redis Client Fail")):
        with pytest.raises(Exception):
            await manager._heal_redis()

def test_singleton_instance():

    """Verify global instance."""
    assert isinstance(self_healing_manager, SelfHealingManager)
