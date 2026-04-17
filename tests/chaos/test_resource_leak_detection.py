"""Resource leak detection test for BharatMarket AI.

Validates that the socket leak fix works and prevents regression.
Uses psutil to monitor file descriptors (Windows handles) during test execution.
"""

import pytest
import psutil
import os
import asyncio
from typing import Callable, Any


async def run_test_cycle(
    coro: Callable[[], Any],
    iterations: int = 50,
    tolerance: int = 5
) -> tuple[int, int, int]:
    """
    Run a coroutine multiple times and monitor resource growth.
    
    Returns:
        (before_fd_count, after_fd_count, leaked_fd_count)
    """
    process = psutil.Process(os.getpid())
    
    # Windows uses num_handles(), Unix uses num_fds()
    if hasattr(process, 'num_handles'):
        get_fd_count = lambda: process.num_handles()
    else:
        get_fd_count = lambda: process.num_fds()
    
    # Force garbage collection to get baseline
    import gc
    gc.collect()
    
    before = get_fd_count()
    
    for _ in range(iterations):
        try:
            await coro()
        except Exception as e:
            # Log but don't fail - we're testing leaks, not correctness
            pass
    
    # Force GC again
    gc.collect()
    await asyncio.sleep(0.1)  # Let async cleanup complete
    
    after = get_fd_count()
    leaked = after - before
    
    return before, after, leaked


@pytest.mark.asyncio
async def test_clerk_auth_no_handle_leak():
    """Verify httpx client in clerk_auth doesn't leak handles on repeated calls.
    
    Phase 3: Tests lifespan-managed client via app.state.http_client
    """
    from fastapi import FastAPI
    from backend.api.lifespan import app_lifespan
    import httpx
    
    app = FastAPI(lifespan=app_lifespan)
    
    async def make_request():
        # Phase 3: Client is lifespan-managed, not global singleton
        async with app_lifespan(app):
            client = app.state.http_client
            # Verify it's an httpx.AsyncClient
            assert isinstance(client, httpx.AsyncClient)
            return client
    
    before, after, leaked = await run_test_cycle(make_request, iterations=10, tolerance=3)
    
    # Phase 3: Each iteration creates/closes client via lifespan - minimal leak expected
    assert leaked < 3, f"Handle leak detected: {leaked} handles leaked (before: {before}, after: {after})"


@pytest.mark.asyncio
async def test_webhook_service_no_handle_leak():
    """Verify webhook service context-manager clients don't leak."""
    from backend.services.webhook_service import WebhookService
    
    service = WebhookService()
    service.enabled = False  # Don't actually send
    
    async def attempt_webhook():
        try:
            await service.send_webhook("https://example.com", "test", {"data": "test"})
        except:
            pass  # Network will fail, we care about handles
    
    before, after, leaked = await run_test_cycle(attempt_webhook, iterations=20, tolerance=3)
    
    assert leaked < 3, f"Handle leak in webhook service: {leaked} handles leaked"


@pytest.mark.asyncio
async def test_secrets_manager_no_handle_leak():
    """Verify secrets manager AsyncClient context manager doesn't leak."""
    from backend.services.secrets_manager import SecretsManager
    
    manager = SecretsManager()
    manager.doppler_token = None  # Force env fallback, no network
    
    async def fetch_secrets():
        try:
            await manager.fetch_secrets()
        except:
            pass  # May fail, we care about handles
    
    before, after, leaked = await run_test_cycle(fetch_secrets, iterations=20, tolerance=3)
    
    assert leaked < 3, f"Handle leak in secrets manager: {leaked} handles leaked"


@pytest.mark.integration
@pytest.mark.asyncio
async def test_full_suite_resource_stability():
    """
    Integration test: Run multiple service operations and verify flat resource usage.
    
    Phase 3: Tests lifespan-managed resources instead of global singletons.
    """
    from fastapi import FastAPI
    from backend.api.lifespan import app_lifespan
    from backend.services.webhook_service import WebhookService
    from backend.services.secrets_manager import SecretsManager
    
    process = psutil.Process(os.getpid())
    if hasattr(process, 'num_handles'):
        get_fd_count = lambda: process.num_handles()
    else:
        get_fd_count = lambda: process.num_fds()
    
    import gc
    gc.collect()
    
    baseline = get_fd_count()
    
    # Phase 3: Use lifespan context for proper resource management
    for i in range(30):
        # Create app with lifespan-managed resources
        app = FastAPI(lifespan=app_lifespan)
        
        async with app_lifespan(app):
            # HTTP client is now lifespan-managed
            client = app.state.http_client
            assert client is not None
            
            # Webhook service (context manager pattern)
            webhook = WebhookService()
            webhook.enabled = False
            try:
                await webhook.send_webhook("https://example.com", "test", {})
            except:
                pass
            
            # Secrets manager (context manager pattern)
            secrets = SecretsManager()
            secrets.doppler_token = None
            try:
                await secrets.fetch_secrets()
            except:
                pass
        
        # Periodic cleanup simulation
        if i % 10 == 0:
            gc.collect()
            await asyncio.sleep(0.05)
    
    # Final cleanup
    gc.collect()
    await asyncio.sleep(0.1)
    gc.collect()
    await asyncio.sleep(0.2)
    
    final = get_fd_count()
    leaked = final - baseline
    
    # Strict threshold - we should have flat usage after fix
    assert leaked < 10, (
        f"CRITICAL: Resource leak detected across service operations. "
        f"Leaked {leaked} handles (baseline: {baseline}, final: {final}). "
        f"This indicates the socket leak fix did not work or there's another leak."
    )
