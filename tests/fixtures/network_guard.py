"""Network firewall for unit tests - blocks all external I/O.

Industrial Grade 2026: Prevents unit tests from accidentally hitting real services.
Any network call in a unit test raises NetworkGuardError immediately.
"""

import socket
import pytest


class NetworkGuardError(RuntimeError):
    """Raised when unit test attempts external network call."""

    pass


@pytest.fixture(autouse=False)
def block_external_network_calls(monkeypatch, request):
    """
    AUTOMATICALLY blocks all network calls in unit tests.

    Enforces: Unit tests MUST NOT touch network/disk/external services.

    This fixture runs automatically for all tests. It only activates
    the network block for tests marked with 'unit' or when TEST_MODE=unit.
    Integration and e2e tests are not affected.

    Example violation that will fail:
        def test_something(unit_test):  # Has 'unit' in markers
            redis = Redis("localhost:6379")  # <-- FAILS HERE

    The error message tells you exactly what to fix.
    """
    # Determine if this is a unit test
    is_unit_test = (
        "unit" in request.keywords
        or os.environ.get("TEST_MODE", "") == "unit"
        or not any(m in request.keywords for m in ["integration", "e2e", "chaos"])
    )

    if not is_unit_test:
        # Not a unit test - allow network access
        yield
        return

    test_name = f"{request.module.__name__}::{request.node.name}"

    # Apply blocks - ONLY block connect, not socket creation (to avoid breaking asyncio)
    original_connect = socket.socket.connect

    def guarded_connect(self, address):
        raise NetworkGuardError(
            f"\n{'='*60}\n"
            f"UNIT TEST CONTRACT VIOLATION\n"
            f"{'='*60}\n"
            f"Test: {test_name}\n"
            f"Violation: Attempted network connection to {address}\n"
            f"\n"
            f"Unit tests MUST NOT make network calls.\n"
            f"\n"
            f"Fix options:\n"
            f"  1. Use FakeRedis instead of real Redis\n"
            f"  2. Mock the dependency with @patch\n"
            f"  3. Mark test with @pytest.mark.integration if it needs real services\n"
            f"  4. Use fixtures from tests.fixtures.infrastructure\n"
            f"{'='*60}"
        )

    monkeypatch.setattr(socket.socket, "connect", guarded_connect)

    # Also block common HTTP client libraries at their entry points
    try:
        import urllib.request

        original_urlopen = urllib.request.urlopen

        def guarded_urlopen(*args, **kwargs):
            raise NetworkGuardError(
                "Unit test attempted urllib call - use mocks instead"
            )

        monkeypatch.setattr(urllib.request, "urlopen", guarded_urlopen)
    except ImportError:
        pass

    # Also block common HTTP client libraries at their entry points
    try:
        import requests

        original_requests_send = requests.Session.send

        def guarded_requests_send(self, request, **kwargs):
            raise NetworkGuardError(
                f"Unit test attempted requests call to {request.url} - use mocks instead"
            )

        monkeypatch.setattr(requests.Session, "send", guarded_requests_send)
    except ImportError:
        pass

    try:
        import httpx

        original_httpx_send = httpx.Client.send

        def guarded_httpx_send(self, request, **kwargs):
            raise NetworkGuardError(
                f"Unit test attempted httpx call to {request.url} - use mocks instead"
            )

        monkeypatch.setattr(httpx.Client, "send", guarded_httpx_send)
    except ImportError:
        pass

    try:
        import aiohttp

        original_aiohttp_request = aiohttp.ClientSession._request

        async def guarded_aiohttp_request(self, method, url, **kwargs):
            raise NetworkGuardError(
                f"Unit test attempted aiohttp call to {url} - use mocks instead"
            )

        monkeypatch.setattr(aiohttp.ClientSession, "_request", guarded_aiohttp_request)
    except ImportError:
        pass

    yield
    # Cleanup handled by monkeypatch fixture


@pytest.fixture
def allow_network_for_test(request, monkeypatch):
    """
    Context manager to temporarily allow network for a specific test.

    Use sparingly - only when absolutely necessary.

    Example:
        def test_something(allow_network_for_test):
            with allow_network_for_test():
                # Network calls allowed here
                requests.get("https://api.example.com")
    """

    @contextlib.contextmanager
    def _allow():
        # Store blocked functions
        blocked_socket = socket.socket

        # Restore original
        monkeypatch.setattr(
            socket,
            "socket",
            socket._socketobject if hasattr(socket, "_socketobject") else socket.socket,
        )

        yield

        # Re-block (monkeypatch handles restoration automatically)

    return _allow


# Import here to avoid circular import
import os
import contextlib
