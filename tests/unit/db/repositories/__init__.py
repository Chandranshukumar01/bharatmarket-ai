"""
DB Repository unit tests - data access layer validation.

Principles:
1. Repository = single source of truth for data access
2. Session failures = repository returns False/None, never crashes
3. Idempotency = same payload returns True (not duplicate)
4. Test failure modes BEFORE happy paths
"""
