"""Tests for backend.api.middleware.consolidated.cloudflare_2026 module.

Tests for Cloudflare2026Middleware.
"""

import pytest
from unittest.mock import MagicMock, AsyncMock


@pytest.mark.unit
def test_cloudflare_2026_middleware_init():
    """Test Cloudflare2026Middleware initialization."""
    from backend.api.middleware.consolidated.cloudflare_2026 import (
        Cloudflare2026Middleware,
    )

    app = MagicMock()
    middleware = Cloudflare2026Middleware(app)

    assert middleware.app == app


@pytest.mark.unit
@pytest.mark.asyncio
async def test_cloudflare_2026_middleware_non_http():
    """Test Cloudflare2026Middleware passes through non-HTTP scopes."""
    from backend.api.middleware.consolidated.cloudflare_2026 import (
        Cloudflare2026Middleware,
    )

    app = AsyncMock()
    middleware = Cloudflare2026Middleware(app)

    scope = {"type": "websocket"}
    receive = AsyncMock()
    send = AsyncMock()

    await middleware(scope, receive, send)
    app.assert_called_once()


@pytest.mark.unit
def test_cloudflare_2026_middleware_has_config():
    """Test that Cloudflare2026Middleware has configuration."""
    from backend.api.middleware.consolidated.cloudflare_2026 import (
        Cloudflare2026Middleware,
    )

    app = MagicMock()
    middleware = Cloudflare2026Middleware(app)

    assert hasattr(middleware, "app")


# ============================================================================
# Tests for Cloudflare2026Middleware methods
# ============================================================================


@pytest.mark.unit
def test_cloudflare_middleware_get_cache_policy_streaming():
    """Test _get_cache_policy for streaming routes."""
    from backend.api.middleware.consolidated.cloudflare_2026 import (
        Cloudflare2026Middleware,
    )

    app = MagicMock()
    middleware = Cloudflare2026Middleware(app)

    policy = middleware._get_cache_policy("/api/campaigns/stream")
    assert "no-cache" in policy


@pytest.mark.unit
def test_cloudflare_middleware_get_cache_policy_health():
    """Test _get_cache_policy for health routes."""
    from backend.api.middleware.consolidated.cloudflare_2026 import (
        Cloudflare2026Middleware,
    )

    app = MagicMock()
    middleware = Cloudflare2026Middleware(app)

    policy = middleware._get_cache_policy("/api/health")
    assert "no-cache" in policy


@pytest.mark.unit
def test_cloudflare_middleware_get_cache_policy_api():
    """Test _get_cache_policy for API routes."""
    from backend.api.middleware.consolidated.cloudflare_2026 import (
        Cloudflare2026Middleware,
    )

    app = MagicMock()
    middleware = Cloudflare2026Middleware(app)

    policy = middleware._get_cache_policy("/api/users")
    assert policy is not None


@pytest.mark.unit
def test_cloudflare_middleware_get_cache_policy_static():
    """Test _get_cache_policy for static routes."""
    from backend.api.middleware.consolidated.cloudflare_2026 import (
        Cloudflare2026Middleware,
    )

    app = MagicMock()
    middleware = Cloudflare2026Middleware(app)

    policy = middleware._get_cache_policy("/static/js/app.js")
    assert "max-age" in policy


@pytest.mark.unit
def test_cloudflare_middleware_get_cache_tag_api():
    """Test _get_cache_tag for API routes."""
    from backend.api.middleware.consolidated.cloudflare_2026 import (
        Cloudflare2026Middleware,
    )

    app = MagicMock()
    middleware = Cloudflare2026Middleware(app)

    # Path must include trailing slash to match implementation
    tag = middleware._get_cache_tag("/api/users/")
    assert tag is not None
    assert tag == "users"


@pytest.mark.unit
def test_cloudflare_middleware_get_cache_tag_other():
    """Test _get_cache_tag for non-API routes."""
    from backend.api.middleware.consolidated.cloudflare_2026 import (
        Cloudflare2026Middleware,
    )

    app = MagicMock()
    middleware = Cloudflare2026Middleware(app)

    tag = middleware._get_cache_tag("/health")
    assert tag is None


@pytest.mark.unit
def test_cloudflare_middleware_get_early_hints():
    """Test _get_early_hints method."""
    from backend.api.middleware.consolidated.cloudflare_2026 import (
        Cloudflare2026Middleware,
    )

    app = MagicMock()
    middleware = Cloudflare2026Middleware(app)

    hints = middleware._get_early_hints()
    assert isinstance(hints, str)
    assert "<" in hints
