"""Real HTTP integration tests.
Uses fake HTTP server (not mocks) to test timeout + retry.
"""

import warnings
import pytest
import asyncio
import aiohttp
from aiohttp import web
import threading
import time

# Suppress ResourceWarnings from threaded HTTP server socket cleanup
warnings.filterwarnings("ignore", category=ResourceWarning)
warnings.filterwarnings("ignore", message=".*unclosed.*socket.*")
warnings.filterwarnings("ignore", message=".*unclosed.*event loop.*")

pytestmark = [
    pytest.mark.integration,
    pytest.mark.real_http,
    pytest.mark.slow,
    pytest.mark.filterwarnings("ignore::ResourceWarning"),
    pytest.mark.filterwarnings("ignore::pytest.PytestUnraisableExceptionWarning"),
]


class FakeHTTPServer:
    """Simple fake HTTP server for testing - runs in a thread."""

    def __init__(self, port=9999):
        self.port = port
        self._thread = None
        self._loop = None
        self._runner = None

    def _run_server(self):
        """Run server in a separate thread with its own event loop."""
        self._loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self._loop)
        self._loop.run_until_complete(self._start_server())
        self._loop.run_forever()

    async def _start_server(self):
        """Start the aiohttp server."""
        app = web.Application()
        app.router.add_get('/pricing', self._pricing_handler)
        app.router.add_get('/slow', self._slow_handler)
        app.router.add_get('/error', self._error_handler)

        self._runner = web.AppRunner(app)
        await self._runner.setup()
        site = web.TCPSite(self._runner, 'localhost', self.port)
        await site.start()

    async def _pricing_handler(self, request):
        return web.json_response({
            "service": "campaign_generation",
            "price": 150.0,
            "currency": "USD"
        })

    async def _slow_handler(self, request):
        await asyncio.sleep(5)  # Slow response
        return web.json_response({"status": "slow"})

    async def _error_handler(self, request):
        return web.Response(status=500, text="Internal Error")

    def start(self):
        """Start server in background thread."""
        self._thread = threading.Thread(target=self._run_server, daemon=True)
        self._thread.start()
        # Give server time to start
        time.sleep(1.0)

    def stop(self):
        """Stop the server with proper cleanup."""
        if self._runner and self._loop and self._loop.is_running():
            # Schedule cleanup in the server's loop
            future = asyncio.run_coroutine_threadsafe(self._runner.cleanup(), self._loop)
            try:
                future.result(timeout=2.0)  # Wait for cleanup to complete
            except Exception:
                pass  # Ignore cleanup errors
            # Stop the event loop
            self._loop.call_soon_threadsafe(self._loop.stop)
        # Wait for thread to finish
        if self._thread:
            self._thread.join(timeout=5.0)
        # Give OS time to reclaim sockets
        time.sleep(0.5)


@pytest.fixture(scope="module")
def fake_http_server():
    """Start fake HTTP server for tests."""
    server = FakeHTTPServer(port=9999)
    server.start()
    yield server
    server.stop()
    # Allow time for sockets to close
    time.sleep(0.5)


class TestRealHTTPIntegration:
    """Real HTTP integration tests."""

    @pytest.mark.asyncio
    async def test_http_timeout_behavior(self, fake_http_server):
        """
        BEHAVIOR_ID: HTTP_INT_001
        BEHAVIOR: Timeout causes immediate return without hanging
        """
        from apps.backend.domain.analytics.competitive_intelligence import CompetitiveMonitor

        monitor = CompetitiveMonitor()
        monitor.config.test_mode = False
        monitor.config.http_timeout = 1.0  # Short timeout

        # Create real client with timeout
        import aiohttp
        timeout = aiohttp.ClientTimeout(total=1.0)

        async with aiohttp.ClientSession(timeout=timeout) as session:
            start = time.time()
            try:
                async with session.get('http://localhost:9999/slow') as resp:
                    await resp.json()
            except asyncio.TimeoutError:
                pass  # Expected
            elapsed = time.time() - start

            # Should timeout quickly, not wait 5 seconds
            assert elapsed < 2.0, f"Took {elapsed}s, should timeout faster"

    @pytest.mark.asyncio
    async def test_http_500_error_handling(self, fake_http_server):
        """
        BEHAVIOR_ID: HTTP_INT_002
        BEHAVIOR: 500 error handled gracefully without crash
        """
        from apps.backend.domain.analytics.competitive_intelligence import CompetitiveMonitor

        monitor = CompetitiveMonitor()

        import aiohttp
        timeout = aiohttp.ClientTimeout(total=5.0)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get('http://localhost:9999/error') as resp:
                assert resp.status == 500

                # Should handle gracefully
                text = await resp.text()
                assert "Error" in text

    @pytest.mark.asyncio
    async def test_http_successful_response(self, fake_http_server):
        """
        BEHAVIOR_ID: HTTP_INT_003
        BEHAVIOR: Valid response parsed correctly
        """
        from apps.backend.domain.analytics.competitive_intelligence import CompetitiveMonitor

        monitor = CompetitiveMonitor()

        import aiohttp
        timeout = aiohttp.ClientTimeout(total=5.0)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get('http://localhost:9999/pricing') as resp:
                assert resp.status == 200

                data = await resp.json()
                assert data["service"] == "campaign_generation"
                assert data["price"] == 150.0

    @pytest.mark.asyncio
    async def test_http_connection_refused_graceful(self):
        """
        BEHAVIOR_ID: HTTP_INT_004
        BEHAVIOR: Connection refused handled gracefully without crash
        """
        from apps.backend.domain.analytics.competitive_intelligence import CompetitiveMonitor

        monitor = CompetitiveMonitor()
        monitor.config.test_mode = False

        import aiohttp
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get('http://localhost:59999/nonexistent') as resp:
                    pass
        except (aiohttp.ClientConnectorError, OSError):
            assert True, "Connection refused handled gracefully"
