import pytest
import unittest.mock as mock
from datetime import timedelta
from apps.backend.core.common.self_healing import SelfHealingManager


@pytest.fixture
def manager():
    return SelfHealingManager(check_interval=1)


@pytest.mark.asyncio
async def test_manager_lifecycle(manager):
    """Test starting and stopping the manager."""
    try:
        await manager.start()
        assert manager._running is True
        assert manager._task is not None

        # Start again should be idempotent
        await manager.start()
        assert manager._running is True
    finally:
        await manager.stop()
        assert manager._running is False


@pytest.mark.asyncio
async def test_clear_failure(manager):
    """Test clearing failure counts."""
    manager.failure_counts["test_service"] = 5
    manager._clear_failure("test_service")
    assert "test_service" not in manager.failure_counts


@pytest.mark.asyncio
async def test_handle_failure_threshold(manager):
    """Test failure threshold and healing trigger."""
    heal_mock = mock.AsyncMock()
    manager.failure_threshold = 3

    # 1st failure
    await manager._handle_failure("test_service", heal_mock)
    assert manager.failure_counts["test_service"] == 1
    heal_mock.assert_not_called()

    # 2nd failure
    await manager._handle_failure("test_service", heal_mock)
    assert manager.failure_counts["test_service"] == 2
    heal_mock.assert_not_called()

    # 3rd failure (trips threshold)
    await manager._handle_failure("test_service", heal_mock)
    assert manager.failure_counts["test_service"] == 0  # Reset after heal
    heal_mock.assert_called_once()


@pytest.mark.asyncio
async def test_handle_failure_cooldown(manager):
    """Test healing cooldown."""
    heal_mock = mock.AsyncMock()
    manager.failure_threshold = 1  # Immediate heal
    manager.heal_cooldown = timedelta(minutes=5)

    # First heal
    await manager._handle_failure("test_service", heal_mock)
    assert heal_mock.call_count == 1

    # Immediate second failure - should be skipped due to cooldown
    await manager._handle_failure("test_service", heal_mock)
    assert heal_mock.call_count == 1  # Still 1


@pytest.mark.asyncio
async def test_check_database_unhealthy(manager):
    """Test database check failure."""
    with mock.patch(
        "backend.core.db.get_async_session", create=True
    ) as mock_get_session:
        mock_session = mock.AsyncMock()
        mock_session.execute.side_effect = Exception("DB error")
        mock_get_session.return_value = mock_session
        mock_session.__aenter__ = mock.AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = mock.AsyncMock(return_value=False)
        with mock.patch.object(
            manager, "_handle_failure", new_callable=mock.AsyncMock
        ) as mock_handle:
            await manager._check_database()
            mock_handle.assert_called_with("database", manager._heal_database)


@pytest.mark.asyncio
async def test_check_redis_ping_failure(manager):
    """Test Redis check failure."""
    mock_redis = mock.AsyncMock()  # Use AsyncMock for async ping
    mock_redis.ping.side_effect = Exception("Connection lost")

    with mock.patch(
        "backend.core.common.self_healing.get_redis_client",
        return_value=mock_redis,
        create=True,
    ):
        with mock.patch.object(
            manager, "_handle_failure", new_callable=mock.AsyncMock
        ) as mock_handle:
            await manager._check_redis()
            mock_handle.assert_called_with("redis", manager._heal_redis)


@pytest.mark.asyncio
async def test_heal_database_action(manager):
    """Test the database healing action."""
    mock_engine = mock.AsyncMock()
    mock_engine.dispose = mock.AsyncMock()
    with mock.patch(
        "backend.core.db.get_async_engine", return_value=mock_engine, create=True
    ):
        await manager._heal_database()
        mock_engine.dispose.assert_called_once()


@pytest.mark.asyncio
async def test_heal_redis_action(manager):
    """Test the Redis healing action."""
    mock_clear = mock.AsyncMock()
    mock_redis_client = mock.Mock()
    mock_get_client = mock.Mock(return_value=mock_redis_client)
    with mock.patch(
        "backend.core.clients.get_redis_client", mock_get_client, create=True
    ), mock.patch(
        "backend.core.clients.clear_redis_cache_global", mock_clear, create=True
    ):
        await manager._heal_redis()
        mock_clear.assert_called_once()


def test_get_status(manager):
    """Test status report generation."""
    manager.failure_counts["db"] = 2
    status = manager.get_status()
    assert status["running"] is False
    assert status["failure_counts"]["db"] == 2
    assert status["threshold"] == 3
