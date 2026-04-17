"""Tests for budget_manager.py (backend/domain/analytics/budget_manager.py)."""
import pytest
from unittest.mock import MagicMock, patch
from backend.domain.analytics.budget_manager import BudgetManager, get_budget_manager

@pytest.fixture
def budget_manager():
    """Fixture for clean BudgetManager instance."""
    with patch('backend.domain.analytics.budget_manager.get_redis_client', return_value=None):
        with patch('backend.domain.analytics.budget_manager.get_settings') as mock_settings:
            manager = BudgetManager()
            manager._local_storage.clear()
            return manager

@pytest.mark.unit
def test_budget_manager_singleton():
    """Test BudgetManager is a singleton."""
    m1 = get_budget_manager()
    m2 = get_budget_manager()
    assert m1 is m2

@pytest.mark.unit
def test_budget_manager_limits_exist(budget_manager):
    """Test that default limits are defined."""
    assert "gemini_api" in budget_manager.LIMITS
    assert "render_uptime" in budget_manager.LIMITS

@pytest.mark.unit
@pytest.mark.timeout(5)
def test_check_and_increment_within_limit(budget_manager):
    """Test incrementing within limits (local fallback)."""
    service = "gemini_api"
    limit = budget_manager.LIMITS[service]["limit"]
    
    # Fill up to limit-1
    for _ in range(limit - 1):
        assert budget_manager.check_and_increment(service) is True
        
    # Last one should also pass
    assert budget_manager.check_and_increment(service) is True
    
    # Next one should fail
    assert budget_manager.check_and_increment(service) is False

@pytest.mark.unit
def test_get_status_formatting(budget_manager):
    """Test the status report formatting and level logic."""
    service = "resend_emails"
    limit = budget_manager.LIMITS[service]["limit"]
    
    # 0% usage -> Green
    status = budget_manager.get_status()
    email_status = next(s for s in status if s["service"] == service)
    assert email_status["status"] == "green"
    assert email_status["percentage"] == 0.0
    
    # 75% usage -> Yellow
    for _ in range(int(limit * 0.75)):
        budget_manager.check_and_increment(service)
    
    status = budget_manager.get_status()
    email_status = next(s for s in status if s["service"] == service)
    assert email_status["status"] == "yellow"
    assert 70 <= email_status["percentage"] < 90
    
    # 95% usage -> Red
    for _ in range(int(limit * 0.20)): # Adding more
        budget_manager.check_and_increment(service)
        
    status = budget_manager.get_status()
    email_status = next(s for s in status if s["service"] == service)
    assert email_status["status"] == "red"
    assert email_status["percentage"] >= 90

@pytest.mark.unit
def test_check_and_increment_untracked_service(budget_manager):
    """Test that untracked services always return True."""
    assert budget_manager.check_and_increment("non_existent_service") is True

@pytest.mark.unit
def test_redis_atomic_increment_fail_soft_fallback(budget_manager):
    """Test that Redis failures fallback to local storage."""
    mock_redis = MagicMock()
    mock_redis.incr.side_effect = Exception("Redis Down")
    budget_manager.redis = mock_redis
    
    service = "gemini_api"
    # Even if redis fails, local fallback should work
    assert budget_manager.check_and_increment(service) is True
    assert budget_manager._get_usage(service) == 1

@pytest.mark.unit
def test_atomic_check_and_increment_redis_success(budget_manager):
    """Test successful atomic redis increment and expiry."""
    mock_redis = MagicMock()
    mock_redis.incr.return_value = 1
    budget_manager.redis = mock_redis
    
    service = "gemini_api"
    assert budget_manager._atomic_check_and_increment_redis(service, 60) is True
    
    mock_redis.incr.assert_called_once()
    mock_redis.expire.assert_called_once()
    # gemini_api window is 'minute' -> 60s
    assert mock_redis.expire.call_args[0][1] == 60

@pytest.mark.unit
def test_atomic_check_and_increment_redis_limit_exceeded(budget_manager):
    """Test that if limit is exceeded, redis rolls back with DECR."""
    mock_redis = MagicMock()
    # Limit is 60, pretend we hit 61
    mock_redis.incr.return_value = 61
    budget_manager.redis = mock_redis
    
    service = "gemini_api"
    assert budget_manager._atomic_check_and_increment_redis(service, 60) is False
    
    mock_redis.incr.assert_called_once()
    mock_redis.decr.assert_called_once()  # Must rollback
    mock_redis.expire.assert_not_called()

@pytest.mark.unit
def test_redis_different_window_expiries(budget_manager):
    """Test that different time windows translate to correct Redis TTLs."""
    mock_redis = MagicMock()
    budget_manager.redis = mock_redis
    
    # Minute
    mock_redis.incr.return_value = 1
    budget_manager._atomic_check_and_increment_redis("gemini_api", 60)
    assert mock_redis.expire.call_args[0][1] == 60
    
    # Day
    mock_redis.incr.return_value = 1
    budget_manager._atomic_check_and_increment_redis("resend_emails", 100)
    assert mock_redis.expire.call_args[0][1] == 86400
    
    # Month
    mock_redis.incr.return_value = 1
    budget_manager._atomic_check_and_increment_redis("render_uptime", 750)
    assert mock_redis.expire.call_args[0][1] == 86400 * 30

@pytest.mark.unit
def test_get_usage_redis_failover(budget_manager):
    """Test that _get_usage fails gracefully if Redis breaks mid-read."""
    mock_redis = MagicMock()
    mock_redis.get.side_effect = Exception("Read Error")
    budget_manager.redis = mock_redis
    
    service = "resend_emails"
    
    # Should safely return 0 from local store rather than crashing
    assert budget_manager._get_usage(service) == 0
    
    # If we put something in local store, it should return that
    key = budget_manager._get_key(service)
    budget_manager._local_storage[key] = 5
    assert budget_manager._get_usage(service) == 5

@pytest.mark.unit
def test_increment_usage_redis_failover(budget_manager):
    """Test that _increment_usage gracefully delegates to local storage if Redis breaks."""
    mock_redis = MagicMock()
    mock_redis.incr.side_effect = Exception("Write Error")
    budget_manager.redis = mock_redis
    
    service = "resend_emails"
    key = budget_manager._get_key(service)
    
    # Execute
    budget_manager._increment_usage(service)
    
    # Assert
    assert budget_manager._local_storage.get(key) == 1

@pytest.mark.unit
def test_get_key_timezone(budget_manager):
    """Test that generated key changes if window specifies different scopes."""
    from datetime import datetime, timezone
    
    key_min = budget_manager._get_key("gemini_api")
    assert "minute" not in key_min  # Just ensuring it executes cleanly without traceback
    assert key_min.startswith("budget:gemini_api:")
    
    key_total = budget_manager._get_key("supabase_storage")
    assert key_total == "budget:supabase_storage:total"
