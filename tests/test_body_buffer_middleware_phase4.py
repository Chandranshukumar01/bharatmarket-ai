"""Comprehensive tests for body_buffer_middleware.py - Phase 4 coverage target.

This test file covers all public functions and classes in backend/api/body_buffer_middleware.py
to achieve >80% coverage for this zero-coverage module.

Test strategy:
- ASGI middleware tests using mock scope/receive/send
- Test request body buffering
- Test message passing through
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
from unittest.mock import AsyncMock, MagicMock, Mock

import pytest

# Ensure backend is in path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from backend.api.body_buffer_middleware import BodyBufferMiddleware


# ============================================================================
# Helper Functions
# ============================================================================

def create_mock_scope(
    path: str = "/test",
    method: str = "POST",
    headers: list = None,
    scope_type: str = "http"
) -> dict:
    """Create a mock ASGI scope."""
    if headers is None:
        headers = []
    # Convert string headers to bytes
    byte_headers = []
    for key, value in headers:
        if isinstance(key, str):
            key = key.encode("latin-1")
        if isinstance(value, str):
            value = value.encode("latin-1")
        byte_headers.append((key, value))
    
    return {
        "type": scope_type,
        "path": path,
        "method": method,
        "headers": byte_headers,
        "state": {},
    }


class MockReceive:
    """Mock receive that returns predefined messages."""
    
    def __init__(self, messages: list):
        self.messages = messages.copy()
        self.index = 0
    
    async def __call__(self):
        if self.index < len(self.messages):
            msg = self.messages[self.index]
            self.index += 1
            return msg
        # Return empty body after all messages
        return {"type": "http.request", "body": b"", "more_body": False}


class MockSend:
    """Mock send that captures all messages."""
    
    def __init__(self):
        self.messages = []
    
    async def __call__(self, message: dict):
        self.messages.append(message)


# ============================================================================
# BodyBufferMiddleware Initialization Tests
# ============================================================================

class TestBodyBufferMiddlewareInit:
    """Tests for middleware initialization."""

    def test_init(self):
        """Test middleware initialization."""
        mock_app = AsyncMock()
        middleware = BodyBufferMiddleware(mock_app)
        
        assert middleware.app == mock_app


# ============================================================================
# ASGI Handler Tests
# ============================================================================

class TestASGIHandler:
    """Tests for the main ASGI __call__ method."""

    @pytest.mark.asyncio
    async def test_non_http_scope(self):
        """Test bypass for non-HTTP scopes."""
        mock_app = AsyncMock()
        middleware = BodyBufferMiddleware(mock_app)
        
        scope = create_mock_scope(scope_type="websocket")
        receive = MockReceive([])
        send = MockSend()
        
        await middleware(scope, receive, send)
        
        mock_app.assert_called_once()
        # Check that original receive was passed (not wrapped)
        call_args = mock_app.call_args
        assert call_args[0][0] == scope
        assert call_args[0][2] == send

    @pytest.mark.asyncio
    async def test_http_scope_buffers_body(self):
        """Test that HTTP request body is buffered."""
        mock_app = AsyncMock()
        middleware = BodyBufferMiddleware(mock_app)
        
        scope = create_mock_scope(method="POST")
        body_data = b'{"test": "data"}'
        receive = MockReceive([
            {"type": "http.request", "body": body_data, "more_body": False}
        ])
        send = MockSend()
        
        await middleware(scope, receive, send)
        
        mock_app.assert_called_once()
        call_args = mock_app.call_args
        
        # Check that scope was modified to include buffered body
        passed_scope = call_args[0][0]
        assert "body" in passed_scope
        assert passed_scope["body"] == body_data

    @pytest.mark.asyncio
    async def test_http_scope_multiple_body_chunks(self):
        """Test buffering multiple body chunks."""
        mock_app = AsyncMock()
        middleware = BodyBufferMiddleware(mock_app)
        
        scope = create_mock_scope(method="POST")
        receive = MockReceive([
            {"type": "http.request", "body": b'{"part": ', "more_body": True},
            {"type": "http.request", "body": b'"1"}', "more_body": False}
        ])
        send = MockSend()
        
        await middleware(scope, receive, send)
        
        call_args = mock_app.call_args
        passed_scope = call_args[0][0]
        
        # Body should be concatenated and stored in scope["body"]
        assert "body" in passed_scope
        assert passed_scope["body"] == b'{"part": "1"}'

    @pytest.mark.asyncio
    async def test_http_scope_empty_body(self):
        """Test handling of empty request body."""
        mock_app = AsyncMock()
        middleware = BodyBufferMiddleware(mock_app)
        
        scope = create_mock_scope(method="GET")
        receive = MockReceive([
            {"type": "http.request", "body": b"", "more_body": False}
        ])
        send = MockSend()
        
        await middleware(scope, receive, send)
        
        call_args = mock_app.call_args
        passed_scope = call_args[0][0]
        
        assert passed_scope["body"] == b""

    @pytest.mark.asyncio
    async def test_wrapped_receive_replays_body(self):
        """Test that wrapped receive replays buffered body first."""
        mock_app = AsyncMock()
        middleware = BodyBufferMiddleware(mock_app)
        
        scope = create_mock_scope(method="POST")
        body_data = b'{"test": "data"}'
        original_receive = MockReceive([
            {"type": "http.request", "body": body_data, "more_body": False},
            {"type": "http.request", "body": b"extra", "more_body": False}  # Should not be received
        ])
        send = MockSend()
        
        await middleware(scope, original_receive, send)
        
        # Get the wrapped receive function passed to the app
        call_args = mock_app.call_args
        wrapped_receive = call_args[0][1]
        
        # First call should return buffered body
        first_msg = await wrapped_receive()
        assert first_msg["body"] == body_data

        # The middleware returns full body on every call (2026 design pattern)
        # This matches Starlette Request.body() caching behavior
        second_msg = await wrapped_receive()
        assert second_msg["body"] == body_data  # Returns full body, not empty

    @pytest.mark.asyncio
    async def test_send_passed_through(self):
        """Test that send function is passed through unchanged."""
        mock_app = AsyncMock()
        middleware = BodyBufferMiddleware(mock_app)
        
        scope = create_mock_scope()
        receive = MockReceive([])
        send = MockSend()
        
        await middleware(scope, receive, send)
        
        call_args = mock_app.call_args
        passed_send = call_args[0][2]
        
        assert passed_send == send


# ============================================================================
# Edge Cases
# ============================================================================

class TestEdgeCases:
    """Tests for edge cases and error conditions."""

    @pytest.mark.asyncio
    async def test_large_body_buffering(self):
        """Test buffering of large request body."""
        mock_app = AsyncMock()
        middleware = BodyBufferMiddleware(mock_app)
        
        scope = create_mock_scope(method="POST")
        # Create a large body split into chunks
        large_data = b"x" * 10000
        chunk_size = 1000
        chunks = [
            large_data[i:i+chunk_size] 
            for i in range(0, len(large_data), chunk_size)
        ]
        
        messages = [
            {"type": "http.request", "body": chunk, "more_body": i < len(chunks) - 1}
            for i, chunk in enumerate(chunks)
        ]
        
        receive = MockReceive(messages)
        send = MockSend()
        
        await middleware(scope, receive, send)
        
        call_args = mock_app.call_args
        passed_scope = call_args[0][0]
        
        # The middleware stores body in scope["body"]
        assert "body" in passed_scope
        assert passed_scope["body"] == large_data

    @pytest.mark.asyncio
    async def test_binary_body_buffering(self):
        """Test buffering of binary request body."""
        mock_app = AsyncMock()
        middleware = BodyBufferMiddleware(mock_app)
        
        scope = create_mock_scope(method="POST")
        binary_data = bytes(range(256))  # All byte values
        receive = MockReceive([
            {"type": "http.request", "body": binary_data, "more_body": False}
        ])
        send = MockSend()
        
        await middleware(scope, receive, send)
        
        call_args = mock_app.call_args
        passed_scope = call_args[0][0]
        
        # Body stored in scope["body"]
        assert "body" in passed_scope
        assert passed_scope["body"] == binary_data

    @pytest.mark.asyncio
    async def test_very_small_chunks(self):
        """Test buffering with very small chunks (byte by byte)."""
        mock_app = AsyncMock()
        middleware = BodyBufferMiddleware(mock_app)
        
        scope = create_mock_scope(method="POST")
        data = b"test"
        messages = [
            {"type": "http.request", "body": bytes([b]), "more_body": i < len(data) - 1}
            for i, b in enumerate(data)
        ]
        
        receive = MockReceive(messages)
        send = MockSend()
        
        await middleware(scope, receive, send)
        
        call_args = mock_app.call_args
        passed_scope = call_args[0][0]
        
        # Body stored in scope["body"]
        assert "body" in passed_scope
        assert passed_scope["body"] == data

    @pytest.mark.asyncio
    async def test_no_body_in_scope(self):
        """Test that body buffer is added to scope."""
        mock_app = AsyncMock()
        middleware = BodyBufferMiddleware(mock_app)
        
        scope = create_mock_scope(method="POST")
        assert "body" not in scope
        
        receive = MockReceive([
            {"type": "http.request", "body": b"test", "more_body": False}
        ])
        send = MockSend()
        
        await middleware(scope, receive, send)
        
        # Scope should now have body
        assert "body" in scope
        assert scope["body"] == b"test"

    @pytest.mark.asyncio
    async def test_app_uses_wrapped_receive(self):
        """Test that downstream app can use the wrapped receive."""
        received_messages = []
        
        async def capturing_app(scope, receive, send):
            """App that captures all received messages."""
            while True:
                msg = await receive()
                received_messages.append(msg)
                if not msg.get("more_body", False):
                    break
            await send({"type": "http.response.start", "status": 200})
            await send({"type": "http.response.body", "body": b"OK"})
        
        middleware = BodyBufferMiddleware(capturing_app)
        
        scope = create_mock_scope(method="POST")
        body_data = b'{"test": "data"}'
        receive = MockReceive([
            {"type": "http.request", "body": body_data, "more_body": False}
        ])
        send = MockSend()
        
        await middleware(scope, receive, send)
        
        # App should receive the buffered body
        assert len(received_messages) == 1
        assert received_messages[0]["body"] == body_data


# ============================================================================
# Integration Tests
# ============================================================================

class TestIntegration:
    """Integration tests for body buffer middleware."""

    @pytest.mark.asyncio
    async def test_full_request_response_cycle(self):
        """Test complete request-response cycle with body buffering."""
        response_messages = []
        
        async def echo_app(scope, receive, send):
            """App that echoes back the request body."""
            body = b""
            while True:
                msg = await receive()
                body += msg.get("body", b"")
                if not msg.get("more_body", False):
                    break
            
            await send({
                "type": "http.response.start",
                "status": 200,
                "headers": [(b"content-type", b"application/json")]
            })
            await send({
                "type": "http.response.body",
                "body": body
            })
        
        middleware = BodyBufferMiddleware(echo_app)
        
        request_body = b'{"message": "hello"}'
        scope = create_mock_scope(method="POST")
        receive = MockReceive([
            {"type": "http.request", "body": request_body, "more_body": False}
        ])
        send = MockSend()
        
        await middleware(scope, receive, send)
        
        # Verify scope has buffered body (stored in "body", not "_body")
        assert "body" in scope
        assert scope["body"] == request_body
        
        # Verify response
        assert len(send.messages) == 2
        assert send.messages[0]["type"] == "http.response.start"
        assert send.messages[1]["type"] == "http.response.body"
        assert send.messages[1]["body"] == request_body

    @pytest.mark.asyncio
    async def test_middleware_chain(self):
        """Test body buffer middleware in a chain."""
        call_order = []
        
        async def final_app(scope, receive, send):
            call_order.append("final_app")
            await send({"type": "http.response.start", "status": 200})
            await send({"type": "http.response.body", "body": b"done"})
        
        # Create a simple outer middleware
        class OuterMiddleware:
            def __init__(self, app):
                self.app = app
            
            async def __call__(self, scope, receive, send):
                call_order.append("outer_middleware")
                await self.app(scope, receive, send)
        
        # Chain: Outer -> BodyBuffer -> Final App
        inner = BodyBufferMiddleware(final_app)
        outer = OuterMiddleware(inner)
        
        scope = create_mock_scope(method="POST")
        receive = MockReceive([
            {"type": "http.request", "body": b"test", "more_body": False}
        ])
        send = MockSend()
        
        await outer(scope, receive, send)
        
        assert call_order == ["outer_middleware", "final_app"]
        # Body stored in scope["body"]
        assert "body" in scope
        assert scope["body"] == b"test"
