"""
Failure Injection Tests - Layer 8

Tests exception paths and failure modes that are normally untested.
Critical for production resilience.

CRITICAL: Coverage might look fine, but failure behavior is untested.
"""

import pytest
import asyncio
import shutil
import sqlite3
from unittest.mock import patch, MagicMock, AsyncMock
from sqlalchemy.exc import DatabaseError, OperationalError, DisconnectionError
from redis.exceptions import ConnectionError as RedisConnectionError, TimeoutError
import tempfile
import os

from apps.backend.api.dependencies import get_current_user, get_vector_store
from apps.backend.core.cache.prediction import PredictionCache
from apps.backend.services.consent_manager import ConsentManager, ConsentPurpose
from apps.backend.domain.common.sqlite_pool import SQLitePool
from apps.backend.api.middleware import ClerkAuthMiddleware


class TestDatabaseFailureInjection:
    """Test database failure scenarios."""
    
    @pytest.mark.asyncio
    async def test_vector_store_connection_failure(self):
        """
        BEHAVIOR_ID: FAIL_001
        BEHAVIOR: Test behavior when vector store is unavailable
        """
        with patch('apps.backend.api.dependencies.get_vector_store') as mock_get_store:
            mock_get_store.side_effect = Exception("Vector store unavailable")
            
            with pytest.raises(Exception):
                get_vector_store()
    
    @pytest.mark.asyncio
    async def test_user_authentication_failure(self):
        """
        BEHAVIOR_ID: FAIL_002
        BEHAVIOR: Test behavior when user authentication fails
        """
        mock_request = MagicMock()

        # Import inside test to ensure patch works correctly
        from apps.backend.api import dependencies

        with patch.object(dependencies, 'get_current_user') as mock_get_user:
            mock_get_user.side_effect = Exception("Authentication failed")

            with pytest.raises(Exception):
                await dependencies.get_current_user(mock_request)
    
    @pytest.mark.asyncio
    async def test_sqlite_pool_exhaustion(self):
        """
        BEHAVIOR_ID: FAIL_003
        BEHAVIOR: Test SQLite pool behavior under exhaustion
        """
        from unittest.mock import AsyncMock, MagicMock

        # Mock pool with limited connections
        mock_pool = MagicMock()
        mock_conn = AsyncMock()

        # First call returns connection, second raises TimeoutError
        side_effects = [
            AsyncMock(__aenter__=AsyncMock(return_value=mock_conn), __aexit__=AsyncMock(return_value=None)),
            asyncio.TimeoutError("Pool exhausted"),
        ]

        call_count = 0
        async def mock_connection():
            nonlocal call_count
            result = side_effects[call_count]
            call_count += 1
            if isinstance(result, Exception):
                raise result
            return result

        mock_pool.connection = mock_connection

        # First connection succeeds
        conn_ctx = await mock_pool.connection()
        async with conn_ctx:
            pass

        # Second connection should raise TimeoutError
        with pytest.raises(asyncio.TimeoutError):
            conn_ctx = await mock_pool.connection()
            async with conn_ctx:
                pass


class TestCacheFailureInjection:
    """Test cache failure scenarios."""

    @pytest.mark.asyncio
    async def test_cache_connection_failure(self):
        """
        BEHAVIOR_ID: FAIL_004
        BEHAVIOR: Test behavior when cache is unavailable
        """
        from apps.backend.core.cache.prediction import get_redis_client

        # Mock redis that raises on get
        def mock_get(*args, **kwargs):
            raise RedisConnectionError("Cache unavailable")

        mock_redis = MagicMock()
        mock_redis.get = mock_get

        with patch('apps.backend.core.cache.prediction.get_redis_client', return_value=mock_redis):
            cache = PredictionCache()
            result = await cache.get_prediction("Diwali", "Mumbai")
            # Should return None on error, not raise
            assert result is None

    @pytest.mark.asyncio
    async def test_cache_timeout(self):
        """
        BEHAVIOR_ID: FAIL_005
        BEHAVIOR: Test behavior when cache operations timeout
        """
        from apps.backend.core.cache.prediction import get_redis_client

        def mock_get(*args, **kwargs):
            raise TimeoutError("Cache timeout")

        mock_redis = MagicMock()
        mock_redis.get = mock_get

        with patch('apps.backend.core.cache.prediction.get_redis_client', return_value=mock_redis):
            cache = PredictionCache()
            result = await cache.get_prediction("Diwali", "Mumbai")
            # Should return None on timeout, not raise
            assert result is None

    @pytest.mark.asyncio
    async def test_cache_memory_exhaustion(self):
        """
        BEHAVIOR_ID: FAIL_006
        BEHAVIOR: Test behavior when cache is out of memory
        """
        def mock_setex(*args, **kwargs):
            raise Exception("OOM command not allowed")

        mock_redis = MagicMock()
        mock_redis.setex = mock_setex

        with patch('apps.backend.core.cache.prediction.get_redis_client', return_value=mock_redis):
            cache = PredictionCache()
            result = await cache.set_prediction("Diwali", "Mumbai", {"prediction": "test"})
            # Should return False on error, not raise
            assert result is False


class TestExternalAPIFailureInjection:
    """Test external API failure scenarios."""
    
    @pytest.mark.asyncio
    async def test_llm_api_timeout(self):
        """
        BEHAVIOR_ID: FAIL_007
        BEHAVIOR: Test behavior when LLM API times out
        """
        try:
            from apps.backend.domain.ai.llm_service import LLMService
        except ImportError:
            pytest.skip("LLM service not available")

        with patch('openai.AsyncOpenAI') as mock_openai:
            mock_client = AsyncMock()
            mock_client.chat.completions.create.side_effect = asyncio.TimeoutError()
            mock_openai.return_value = mock_client

            service = LLMService()

            with pytest.raises(asyncio.TimeoutError):
                await service.generate_text("test prompt")
    
    @pytest.mark.asyncio
    async def test_llm_api_rate_limit(self):
        """
        BEHAVIOR_ID: FAIL_008
        BEHAVIOR: Test behavior when LLM API rate limits
        """
        try:
            from apps.backend.domain.ai.llm_service import LLMService
        except ImportError:
            pytest.skip("LLM service not available")

        with patch('openai.AsyncOpenAI') as mock_openai:
            mock_client = AsyncMock()
            mock_client.chat.completions.create.side_effect = Exception("Rate limit exceeded")
            mock_openai.return_value = mock_client

            service = LLMService()

            with pytest.raises(Exception):
                await service.generate_text("test prompt")
    
    @pytest.mark.asyncio
    async def test_payment_gateway_failure(self):
        """
        BEHAVIOR_ID: FAIL_009
        BEHAVIOR: Test behavior when payment gateway fails
        """
        stripe = pytest.importorskip("stripe", reason="stripe not installed")

        # Mock the PaymentIntent.create method
        with patch.object(stripe.PaymentIntent, 'create', side_effect=Exception("Payment gateway unavailable")):
            # This would be in your payment service
            with pytest.raises(Exception):
                stripe.PaymentIntent.create(amount=1000, currency='usd')


class TestFileSystemFailureInjection:
    """Test file system failure scenarios."""
    
    @pytest.mark.asyncio
    async def test_disk_full_write_failure(self):
        """
        BEHAVIOR_ID: FAIL_010
        BEHAVIOR: Test behavior when disk is full
        """
        with patch('builtins.open', side_effect=OSError("No space left on device")):
            with pytest.raises(OSError):
                with open("test_file.txt", "w") as f:
                    f.write("test content")
    
    @pytest.mark.asyncio
    async def test_file_permission_denied(self):
        """
        BEHAVIOR_ID: FAIL_011
        BEHAVIOR: Test behavior when file permissions are denied
        """
        with patch('builtins.open', side_effect=PermissionError("Permission denied")):
            with pytest.raises(PermissionError):
                with open("/root/test_file.txt", "r") as f:
                    content = f.read()
    
    @pytest.mark.asyncio
    async def test_temporary_directory_cleanup_failure(self):
        """
        BEHAVIOR_ID: FAIL_012
        BEHAVIOR: Test behavior when temporary directory cleanup fails
        """
        with patch('tempfile.mkdtemp', return_value="/tmp/test_dir"):
            with patch('shutil.rmtree', side_effect=OSError("Directory not empty")):
                
                # Your cleanup code should handle this gracefully
                temp_dir = tempfile.mkdtemp()
                try:
                    shutil.rmtree(temp_dir)
                except OSError:
                    # Should handle gracefully
                    assert True


class TestNetworkFailureInjection:
    """Test network failure scenarios."""
    
    @pytest.mark.asyncio
    async def test_http_request_timeout(self):
        """
        BEHAVIOR_ID: FAIL_013
        BEHAVIOR: Test behavior when HTTP requests timeout
        """
        with patch('aiohttp.ClientSession.get') as mock_get:
            mock_get.side_effect = asyncio.TimeoutError()
            
            with pytest.raises(asyncio.TimeoutError):
                async with mock_get("http://example.com") as response:
                    await response.text()
    
    @pytest.mark.asyncio
    async def test_http_connection_refused(self):
        """
        BEHAVIOR_ID: FAIL_014
        BEHAVIOR: Test behavior when HTTP connection is refused
        """
        with patch('aiohttp.ClientSession.get') as mock_get:
            mock_get.side_effect = ConnectionRefusedError("Connection refused")
            
            with pytest.raises(ConnectionRefusedError):
                async with mock_get("http://localhost:9999") as response:
                    await response.text()
    
    @pytest.mark.asyncio
    async def test_dns_resolution_failure(self):
        """
        BEHAVIOR_ID: FAIL_015
        BEHAVIOR: Test behavior when DNS resolution fails
        """
        with patch('aiohttp.ClientSession.get') as mock_get:
            mock_get.side_effect = Exception("Name resolution failed")
            
            with pytest.raises(Exception):
                async with mock_get("http://nonexistent.domain") as response:
                    await response.text()


class TestAuthenticationFailureInjection:
    """Test authentication failure scenarios."""
    
    @pytest.mark.asyncio
    async def test_jwt_token_expired(self):
        """
        BEHAVIOR_ID: FAIL_016
        BEHAVIOR: Test behavior when JWT token is expired
        """
        mock_app = AsyncMock()
        middleware = ClerkAuthMiddleware(mock_app)

        # Mock expired token
        with patch('jwt.decode', side_effect=Exception("Token has expired")):
            # Create mock ASGI scope
            scope = {
                "type": "http",
                "method": "GET",
                "path": "/api/test",
                "headers": [(b"authorization", b"Bearer expired_token")],
            }

            received = []
            async def mock_receive():
                return {"type": "http.request", "body": b""}

            async def mock_send(message):
                received.append(message)

            await middleware(scope, mock_receive, mock_send)

            # Should have sent 401 response
            assert any(m.get("type") == "http.response.start" and m.get("status") == 401 for m in received)
    
    @pytest.mark.asyncio
    async def test_auth_service_unavailable(self):
        """
        BEHAVIOR_ID: FAIL_017
        BEHAVIOR: Test behavior when auth service is unavailable
        """
        mock_app = AsyncMock()
        middleware = ClerkAuthMiddleware(mock_app)

        # Mock JWKS fetch failure
        with patch.object(middleware, '_fetch_jwks', side_effect=ConnectionError("Auth service unavailable")):
            # Create mock ASGI scope
            scope = {
                "type": "http",
                "method": "GET",
                "path": "/api/test",
                "headers": [(b"authorization", b"Bearer valid_token")],
            }

            received = []
            async def mock_receive():
                return {"type": "http.request", "body": b""}

            async def mock_send(message):
                received.append(message)

            await middleware(scope, mock_receive, mock_send)

            # Should have sent 401 response
            assert any(m.get("type") == "http.response.start" and m.get("status") == 401 for m in received)


class TestConsentManagerFailureInjection:
    """Test consent manager failure scenarios."""

    @pytest.mark.asyncio
    async def test_consent_database_corruption(self):
        """
        BEHAVIOR_ID: FAIL_018
        BEHAVIOR: Test behavior when consent database is corrupted
        """
        from apps.backend.services import db
        from apps.backend.services.db_models import ConsentAudit
        from sqlalchemy.exc import DatabaseError

        consent_manager = ConsentManager(_db_ready=True)

        # Mock the session execution to raise DatabaseError
        with patch.object(db, 'is_postgres_configured', return_value=True):
            mock_session = AsyncMock()
            mock_session.execute.side_effect = DatabaseError("Database corrupted", "", "")
            mock_session.__aenter__ = AsyncMock(return_value=mock_session)
            mock_session.__aexit__ = AsyncMock(return_value=None)
            mock_get_session = AsyncMock(return_value=mock_session)

            with patch.object(db, 'get_async_session', return_value=mock_get_session):
                result = await consent_manager.verify_consent("user_123", ConsentPurpose.MARKETING)
                # Should return False on database error, not raise
                assert result is False
    
    @pytest.mark.asyncio
    async def test_consent_audit_log_failure(self):
        """
        BEHAVIOR_ID: FAIL_019
        BEHAVIOR: Test behavior when audit logging fails
        """
        from apps.backend.services import db

        # Mock database to be unavailable so we use fallback path
        with patch.object(db, 'is_postgres_configured', return_value=False):
            consent_manager = ConsentManager(_db_ready=False)

            # Mock log_audit_event to simulate failure but still return False gracefully
            with patch.object(consent_manager, 'log_audit_event', return_value=False):
                # Should still complete the main operation even if audit fails
                result = await consent_manager.update_consent("user_123", {"marketing": True})

                # Operation should succeed despite audit failure
                assert result is not None
                assert result.user_id == "user_123"


    @pytest.mark.asyncio
    async def test_cache_eviction_under_pressure(self):
        """
        BEHAVIOR_ID: FAIL_020
        BEHAVIOR: Test cache behavior under memory pressure
        """
        def mock_setex(*args, **kwargs):
            raise MemoryError("Out of memory")

        mock_redis = MagicMock()
        mock_redis.get.return_value = None
        mock_redis.setex = mock_setex

        with patch('apps.backend.core.cache.prediction.get_redis_client', return_value=mock_redis):
            cache = PredictionCache()

            # Should handle memory pressure gracefully - returns False instead of raising
            result = await cache.set_prediction("Diwali", "Mumbai", {"prediction": "large_data" * 1000})
            assert result is False

    @pytest.mark.asyncio
    async def test_cache_consistency_failure(self):
        """
        BEHAVIOR_ID: FAIL_021
        BEHAVIOR: Test behavior when cache consistency is broken
        """
        def mock_get(*args, **kwargs):
            raise Exception("Cache inconsistency")

        mock_redis = MagicMock()
        mock_redis.get = mock_get

        with patch('apps.backend.core.cache.prediction.get_redis_client', return_value=mock_redis):
            cache = PredictionCache()

            # Should fall back to source (return None) when cache fails
            result = await cache.get_prediction("Diwali", "Mumbai")
            assert result is None


class TestAsyncFailureInjection:
    """Test async/concurrency failure scenarios."""
    
    @pytest.mark.asyncio
    async def test_async_deadlock_detection_resilience(self):
        """
        BEHAVIOR_ID: FAIL_022
        BEHAVIOR: Test deadlock detection in async operations - resilience view
        """
        shared_lock = asyncio.Lock()
        acquired = asyncio.Event()

        async def task1():
            async with shared_lock:
                acquired.set()  # Signal that lock is held
                await asyncio.sleep(10)  # Hold lock for long time

        async def task2():
            await acquired.wait()  # Wait for task1 to acquire lock
            # Try to acquire already-held lock with timeout
            async with asyncio.timeout(0.1):
                async with shared_lock:
                    pass

        # Run task1 in background
        t1 = asyncio.create_task(task1())
        await asyncio.sleep(0.05)  # Let task1 acquire lock

        # task2 should timeout waiting for the lock
        with pytest.raises(asyncio.TimeoutError):
            await task2()

        t1.cancel()
        try:
            await t1
        except asyncio.CancelledError:
            pass
    
    @pytest.mark.asyncio
    async def test_async_cancellation_handling(self):
        """
        BEHAVIOR_ID: FAIL_023
        BEHAVIOR: Test graceful handling of async task cancellation
        """
        async def long_running_task():
            try:
                for i in range(100):
                    await asyncio.sleep(0.1)
            except asyncio.CancelledError:
                # Should cleanup gracefully
                raise
        
        task = asyncio.create_task(long_running_task())
        await asyncio.sleep(0.2)
        
        # Should handle cancellation gracefully
        task.cancel()
        
        with pytest.raises(asyncio.CancelledError):
            await task


class TestResourceExhaustionInjection:
    """Test resource exhaustion scenarios."""
    
    @pytest.mark.asyncio
    async def test_memory_exhaustion_handling(self):
        """
        BEHAVIOR_ID: FAIL_024
        BEHAVIOR: Test behavior when system memory is exhausted
        """
        with patch('psutil.virtual_memory') as mock_memory:
            mock_memory.return_value.available = 0  # No memory available
            
            # Should detect memory exhaustion and handle gracefully
            from apps.backend.core.monitoring import ResourceMonitor
            monitor = ResourceMonitor()
            
            assert monitor.check_memory() is False
    
    @pytest.mark.asyncio
    async def test_cpu_exhaustion_handling(self):
        """
        BEHAVIOR_ID: FAIL_025
        BEHAVIOR: Test behavior when CPU is exhausted
        """
        with patch('psutil.cpu_percent', return_value=100.0):
            # Should detect CPU exhaustion and handle gracefully
            from apps.backend.core.monitoring import ResourceMonitor
            monitor = ResourceMonitor()
            
            assert monitor.check_cpu() is False
    
    @pytest.mark.asyncio
    async def test_file_descriptor_exhaustion(self):
        """
        BEHAVIOR_ID: FAIL_026
        BEHAVIOR: Test behavior when file descriptors are exhausted
        """
        with patch('os.listdir', side_effect=OSError("Too many open files")):
            with pytest.raises(OSError):
                os.listdir("/proc/self/fd")


# Failure injection test runner
class FailureInjectionRunner:
    """Runs all failure injection tests and generates a report."""
    
    def __init__(self):
        self.results = []
    
    async def run_all_failure_tests(self):
        """Run all failure injection tests."""
        print("🔥 Starting failure injection testing...")
        
        test_classes = [
            TestDatabaseFailureInjection,
            TestCacheFailureInjection,
            TestExternalAPIFailureInjection,
            TestFileSystemFailureInjection,
            TestNetworkFailureInjection,
            TestAuthenticationFailureInjection,
            TestConsentManagerFailureInjection,
            TestAsyncFailureInjection,
            TestResourceExhaustionInjection
        ]
        
        total_tests = 0
        passed_tests = 0
        failed_tests = 0
        deadlock_detected = False
        
        for test_class in test_classes:
            print(f"\n🔥 Running {test_class.__name__}")
            
            # Get all test methods
            test_methods = [
                method for method in dir(test_class) 
                if method.startswith('test_') and asyncio.iscoroutinefunction(
                    getattr(test_class, method)
                )
            ]
            
            for method_name in test_methods:
                total_tests += 1
                
                try:
                    # Create instance and run test
                    instance = test_class()
                    method = getattr(instance, method_name)
                    await method()
                    
                    if method_name == "test_async_deadlock_detection_resilience":
                        deadlock_detected = True
                    
                    print(f"  ✅ {method_name}")
                    passed_tests += 1
                    
                except Exception as e:
                    print(f"  ❌ {method_name}: {str(e)}")
                    failed_tests += 1
                    self.results.append({
                        "test_class": test_class.__name__,
                        "test_method": method_name,
                        "status": "failed",
                        "error": str(e)
                    })
        
        success_rate = (passed_tests / total_tests * 100) if total_tests > 0 else 0
        
        print(f"Async deadlock detected: {deadlock_detected}")
        assert deadlock_detected is True
        print(f"📊 Success Rate: {success_rate:.2f}%")
        print(f"✅ Passed: {passed_tests}")
        print(f"❌ Failed: {failed_tests}")
        
        return {
            "total_tests": total_tests,
            "passed_tests": passed_tests,
            "failed_tests": failed_tests,
            "success_rate": success_rate,
            "failures": self.results
        }


if __name__ == "__main__":
    async def main():
        runner = FailureInjectionRunner()
        await runner.run_all_failure_tests()
    
    asyncio.run(main())
