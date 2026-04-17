"""Comprehensive tests for task_manager.py and timegpt_service.py - Phase 6 coverage uplift.

Targets:
- task_manager.py (118 lines, 27.91% -> 80%+)
- timegpt_service.py (561 lines, 19.92% -> 60%+)
"""

import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch, ANY
from datetime import datetime, timedelta


# ============================================================================
# Task Manager Tests
# ============================================================================

class TestTaskManager:
    """Tests for TaskManager class."""

    def test_initialization(self):
        """Test TaskManager initialization."""
        from backend.utils.task_manager import TaskManager
        
        manager = TaskManager()
        
        assert manager._tasks == set()
        assert isinstance(manager._lock, asyncio.Lock)

    @pytest.mark.asyncio
    async def test_create_task(self):
        """Test creating a tracked task."""
        from backend.utils.task_manager import TaskManager
        
        manager = TaskManager()
        
        async def sample_task():
            return "done"
        
        task = manager.create_task(sample_task(), name="test_task")
        
        assert isinstance(task, asyncio.Task)
        assert task in manager._tasks
        assert task.get_name() == "test_task"
        
        # Wait for completion
        await task

    @pytest.mark.asyncio
    async def test_create_task_with_callback(self):
        """Test creating task with completion callback."""
        from backend.utils.task_manager import TaskManager
        
        manager = TaskManager()
        callback_called = False
        
        def on_done(t):
            nonlocal callback_called
            callback_called = True
        
        async def sample_task():
            return "done"
        
        task = manager.create_task(sample_task(), name="callback_test", on_done=on_done)
        
        # Wait for completion
        await task
        
        # Allow callback to run
        await asyncio.sleep(0.01)
        
        assert callback_called is True

    @pytest.mark.asyncio
    async def test_task_cleanup(self):
        """Test task cleanup after completion."""
        from backend.utils.task_manager import TaskManager
        
        manager = TaskManager()
        
        async def quick_task():
            return "done"
        
        task = manager.create_task(quick_task())
        
        # Wait for completion
        await task
        
        # Allow cleanup callback to run
        await asyncio.sleep(0.01)
        
        # Task should be removed from tracked set
        assert task not in manager._tasks

    @pytest.mark.asyncio
    async def test_task_exception_logging(self):
        """Test that task exceptions are logged."""
        from backend.utils.task_manager import TaskManager
        
        manager = TaskManager()
        
        async def failing_task():
            raise ValueError("Test error")
        
        with patch('backend.utils.task_manager.logger') as mock_logger:
            task = manager.create_task(failing_task(), name="failing_task")
            
            # Wait for task to fail
            try:
                await task
            except ValueError:
                pass
            
            # Allow cleanup callback to run
            await asyncio.sleep(0.01)
            
            # Exception should be logged
            mock_logger.error.assert_called()

    @pytest.mark.asyncio
    async def test_task_cancelled_logging(self):
        """Test that cancelled tasks are logged as debug."""
        from backend.utils.task_manager import TaskManager
        
        manager = TaskManager()
        
        async def slow_task():
            await asyncio.sleep(10)
        
        with patch('backend.utils.task_manager.logger') as mock_logger:
            task = manager.create_task(slow_task(), name="slow_task")
            
            # Cancel the task
            task.cancel()
            
            try:
                await task
            except asyncio.CancelledError:
                pass
            
            # Allow cleanup callback to run
            await asyncio.sleep(0.01)
            
            # Cancellation should be logged as debug
            mock_logger.debug.assert_called_once()

    @pytest.mark.asyncio
    async def test_cancel_all_tasks(self):
        """Test cancelling all tasks."""
        from backend.utils.task_manager import TaskManager
        
        manager = TaskManager()
        
        async def slow_task():
            await asyncio.sleep(10)
        
        task1 = manager.create_task(slow_task(), name="task1")
        task2 = manager.create_task(slow_task(), name="task2")
        
        # Cancel all
        await manager.cancel_all(timeout=0.1)
        
        assert task1.cancelled() or task1.done()
        assert task2.cancelled() or task2.done()
        assert len(manager._tasks) == 0

    @pytest.mark.asyncio
    async def test_cancel_all_no_tasks(self):
        """Test cancelling when no tasks."""
        from backend.utils.task_manager import TaskManager
        
        manager = TaskManager()
        
        # Should not raise
        await manager.cancel_all()

    @pytest.mark.asyncio
    async def test_cancel_all_timeout_warning(self):
        """Test that slow cancellation generates warning."""
        from backend.utils.task_manager import TaskManager
        
        manager = TaskManager()
        
        async def stubborn_task():
            try:
                await asyncio.sleep(100)
            except asyncio.CancelledError:
                # Ignore cancellation
                pass
        
        manager.create_task(stubborn_task(), name="stubborn")
        
        with patch('backend.utils.task_manager.logger') as mock_logger:
            await manager.cancel_all(timeout=0.01)
            
            # Should warn about task not cancelling
            mock_logger.warning.assert_called()

    @pytest.mark.asyncio
    async def test_get_active_tasks(self):
        """Test getting active tasks."""
        from backend.utils.task_manager import TaskManager
        
        manager = TaskManager()
        
        async def slow_task():
            await asyncio.sleep(10)
        
        async def quick_task():
            return "done"
        
        slow = manager.create_task(slow_task(), name="slow")
        quick = manager.create_task(quick_task(), name="quick")
        
        # Wait for quick task
        await quick
        await asyncio.sleep(0.01)  # Allow cleanup
        
        active = manager.get_active_tasks()
        
        # Only slow task should be active
        assert slow in active
        assert quick not in active

    def test_is_task_running_true(self):
        """Test checking if task is running - true case."""
        from backend.utils.task_manager import TaskManager
        
        manager = TaskManager()
        
        async def slow_task():
            await asyncio.sleep(10)
        
        task = manager.create_task(slow_task(), name="my_task")
        
        assert manager.is_task_running("my_task") is True
        
        # Cleanup
        task.cancel()

    def test_is_task_running_false(self):
        """Test checking if task is running - false case."""
        from backend.utils.task_manager import TaskManager
        
        manager = TaskManager()
        
        assert manager.is_task_running("non_existent") is False

    @pytest.mark.asyncio
    async def test_is_task_running_after_done(self):
        """Test checking task running after completion."""
        from backend.utils.task_manager import TaskManager
        
        manager = TaskManager()
        
        async def quick_task():
            return "done"
        
        manager.create_task(quick_task(), name="quick_task")
        
        # Wait for completion
        await asyncio.sleep(0.01)
        
        assert manager.is_task_running("quick_task") is False

    @pytest.mark.asyncio
    async def test_callback_exception_handling(self):
        """Test exception handling in user callback."""
        from backend.utils.task_manager import TaskManager
        
        manager = TaskManager()
        
        def bad_callback(t):
            raise RuntimeError("Callback error")
        
        async def sample_task():
            return "done"
        
        with patch('backend.utils.task_manager.logger') as mock_logger:
            task = manager.create_task(sample_task(), on_done=bad_callback)
            
            await task
            await asyncio.sleep(0.01)
            
            # Callback error should be logged
            mock_logger.error.assert_any_call(ANY)


# ============================================================================
# TimeGPT Service Tests
# ============================================================================

class TestForecastCacheEntry:
    """Tests for ForecastCacheEntry dataclass."""

    def test_cache_entry_creation(self):
        """Test creating cache entry."""
        from backend.services.timegpt_service import ForecastCacheEntry
        
        entry = ForecastCacheEntry(
            result={"uplift": 150.0},
            timestamp=1234567890.0,
            params_hash="abc123"
        )
        
        assert entry.result["uplift"] == 150.0
        assert entry.timestamp == 1234567890.0
        assert entry.params_hash == "abc123"


class TestTimeGPTService:
    """Tests for TimeGPTService class."""

    def test_initialization(self):
        """Test TimeGPTService initialization."""
        from backend.services.timegpt_service import TimeGPTService
        
        with patch('backend.services.timegpt_service.get_settings') as mock_settings:
            mock_settings.return_value.timegpt_api_key = "test_key"
            mock_settings.return_value.timegpt_rate_limit_calls = 1000
            mock_settings.return_value.timegpt_cache_ttl_hours = 24
            mock_settings.return_value.timegpt_fallback_enabled = True
            
            service = TimeGPTService()
            
            assert service.api_key == "test_key"
            assert service.rate_limit_calls == 1000
            assert service.cache_ttl_hours == 24
            assert service.fallback_enabled is True
            assert service._cache == {}

    def test_get_cache_key_basic(self):
        """Test cache key generation with basic params."""
        from backend.services.timegpt_service import TimeGPTService
        
        with patch('backend.services.timegpt_service.get_settings'):
            service = TimeGPTService()
            
            key = service._get_cache_key(
                historical_avg_daily_sales=1000.0,
                horizon_days=7
            )
            
            assert isinstance(key, str)
            assert len(key) == 32  # MD5 hash

    def test_get_cache_key_with_series(self):
        """Test cache key generation with historical series."""
        from backend.services.timegpt_service import TimeGPTService
        
        with patch('backend.services.timegpt_service.get_settings'):
            service = TimeGPTService()
            
            series = [{"date": "2024-01-01", "sales": 100}]
            
            key = service._get_cache_key(
                historical_avg_daily_sales=1000.0,
                horizon_days=7,
                historical_series=series
            )
            
            assert isinstance(key, str)

    def test_get_cache_key_none_values(self):
        """Test cache key generation with None values."""
        from backend.services.timegpt_service import TimeGPTService
        
        with patch('backend.services.timegpt_service.get_settings'):
            service = TimeGPTService()
            
            key = service._get_cache_key(
                historical_avg_daily_sales=None,
                horizon_days=7
            )
            
            assert isinstance(key, str)

    def test_get_cached_result_hit(self):
        """Test cache hit."""
        from backend.services.timegpt_service import TimeGPTService, ForecastCacheEntry
        
        with patch('backend.services.timegpt_service.get_settings') as mock_settings:
            mock_settings.return_value.timegpt_cache_ttl_hours = 24
            
            service = TimeGPTService()
            
            # Add entry to cache
            service._cache["test_key"] = ForecastCacheEntry(
                result={"uplift": 150.0},
                timestamp=9999999999.0,  # Far future
                params_hash="test_key"
            )
            
            result = service._get_cached_result("test_key")
            
            assert result["uplift"] == 150.0

    def test_get_cached_result_miss(self):
        """Test cache miss."""
        from backend.services.timegpt_service import TimeGPTService
        
        with patch('backend.services.timegpt_service.get_settings'):
            service = TimeGPTService()
            
            result = service._get_cached_result("non_existent_key")
            
            assert result is None

    def test_get_cached_result_expired(self):
        """Test expired cache entry."""
        from backend.services.timegpt_service import TimeGPTService, ForecastCacheEntry
        
        with patch('backend.services.timegpt_service.get_settings') as mock_settings:
            mock_settings.return_value.timegpt_cache_ttl_hours = 1  # 1 hour TTL
            
            service = TimeGPTService()
            
            import time
            # Add expired entry
            service._cache["expired_key"] = ForecastCacheEntry(
                result={"uplift": 150.0},
                timestamp=time.time() - 7200,  # 2 hours ago
                params_hash="expired_key"
            )
            
            result = service._get_cached_result("expired_key")
            
            assert result is None
            assert "expired_key" not in service._cache  # Should be removed

    def test_cache_result(self):
        """Test caching result."""
        from backend.services.timegpt_service import TimeGPTService
        
        with patch('backend.services.timegpt_service.get_settings'):
            service = TimeGPTService()
            
            result = {"uplift": 200.0}
            service._cache_result("my_key", result)
            
            assert "my_key" in service._cache
            assert service._cache["my_key"].result == result

    def test_check_rate_limit_allowed(self):
        """Test rate limit check - allowed."""
        from backend.services.timegpt_service import TimeGPTService
        
        with patch('backend.services.timegpt_service.get_settings') as mock_settings:
            mock_settings.return_value.timegpt_rate_limit_calls = 100
            
            service = TimeGPTService()
            service.calls_this_month = 50
            
            assert service._check_rate_limit() is True

    def test_check_rate_limit_reached(self):
        """Test rate limit check - reached."""
        from backend.services.timegpt_service import TimeGPTService
        
        with patch('backend.services.timegpt_service.get_settings') as mock_settings:
            mock_settings.return_value.timegpt_rate_limit_calls = 100
            
            service = TimeGPTService()
            service.calls_this_month = 100
            
            with patch('backend.services.timegpt_service.logger') as mock_logger:
                result = service._check_rate_limit()
                
                assert result is False
                mock_logger.warning.assert_called_once()

    def test_check_rate_limit_month_reset(self):
        """Test rate limit counter reset on new month."""
        from backend.services.timegpt_service import TimeGPTService
        
        with patch('backend.services.timegpt_service.get_settings') as mock_settings:
            mock_settings.return_value.timegpt_rate_limit_calls = 100
            
            service = TimeGPTService()
            service.calls_this_month = 100
            service._last_reset = datetime.now() - timedelta(days=40)  # Previous month
            
            assert service._check_rate_limit() is True
            assert service.calls_this_month == 0

    def test_increment_call_count(self):
        """Test incrementing API call counter."""
        from backend.services.timegpt_service import TimeGPTService
        
        with patch('backend.services.timegpt_service.get_settings') as mock_settings:
            mock_settings.return_value.timegpt_rate_limit_calls = 100
            
            service = TimeGPTService()
            service.calls_this_month = 10
            
            with patch('backend.services.timegpt_service.logger') as mock_logger:
                service._increment_call_count()
                
                assert service.calls_this_month == 11
                mock_logger.info.assert_called_once()


# ============================================================================
# Integration Tests
# ============================================================================

class TestTaskManagerIntegration:
    """Integration tests for TaskManager."""

    @pytest.mark.asyncio
    async def test_multiple_tasks_lifecycle(self):
        """Test managing multiple tasks."""
        from backend.utils.task_manager import TaskManager
        
        manager = TaskManager()
        results = []
        
        async def worker(n):
            await asyncio.sleep(0.01)
            results.append(n)
            return n
        
        # Create multiple tasks
        for i in range(5):
            manager.create_task(worker(i), name=f"worker_{i}")
        
        # Wait for all to complete
        await asyncio.sleep(0.05)
        
        assert len(results) == 5
        assert manager.get_active_tasks() == set()

    @pytest.mark.asyncio
    async def test_task_cleanup_on_exception(self):
        """Test task cleanup when exception occurs."""
        from backend.utils.task_manager import TaskManager
        
        manager = TaskManager()
        
        async def failing_worker():
            await asyncio.sleep(0.01)
            raise ValueError("Worker failed")
        
        task = manager.create_task(failing_worker(), name="failing_worker")
        
        # Wait for task to fail
        await asyncio.sleep(0.02)
        
        # Task should be cleaned up even on exception
        assert task not in manager._tasks
