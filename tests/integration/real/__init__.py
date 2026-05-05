"""
Real integration tests - NOT mocks.

Tests actual infrastructure:
- Database (transaction + rollback)
- Redis (serialization/deserialization)
- HTTP (timeout + retry with real server)

Minimal count: 1-2 per critical path
Goal: "Does this break in real infrastructure?"
"""
