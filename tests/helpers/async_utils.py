"""Async Utilities - Wait-Retry Loop Debt Elimination

Shared async helpers to replace hardcoded asyncio.sleep() loops
in 87+ test files.

V5 Audit Fix: Eliminates flaky sleep-based waiting patterns.

Usage:
    from tests.helpers.async_utils import wait_until

    # OLD (flaky):
    await asyncio.sleep(0.1)
    assert condition()

    # NEW (reliable):
    await wait_until(condition_fn, timeout=1.0, interval=0.05)

Affected Areas:
    - tests/unit/domain/test_background_tasks.py (15 matches)
    - tests/unit/domain/test_batch_processor.py (9 matches)
    - tests/unit/concurrency/test_concurrency_async.py (8 matches)
    - And 67+ more files
"""

import asyncio
from typing import Callable, Optional, Any
from datetime import datetime, timedelta


async def wait_until(
    condition_fn: Callable[[], Any],
    timeout: float = 5.0,
    interval: float = 0.05,
    message: Optional[str] = None,
) -> bool:
    """Wait until a condition is met or timeout expires.

    Replaces hardcoded asyncio.sleep() loops with active polling.
    More reliable than fixed sleeps because it checks the condition
    and exits as soon as it's met.

    Args:
        condition_fn: Function that returns truthy when condition is met
        timeout: Maximum time to wait in seconds
        interval: Polling interval in seconds
        message: Optional message for assertion errors

    Returns:
        True if condition was met, False if timeout expired

    Raises:
        TimeoutError: If timeout expires and condition not met (strict mode)

    Example:
        # Wait for background task to complete
        await wait_until(
            lambda: task.status == TaskStatus.COMPLETED,
            timeout=2.0,
            interval=0.05
        )
    """
    start_time = datetime.now()
    deadline = start_time + timedelta(seconds=timeout)

    while datetime.now() < deadline:
        if condition_fn():
            return True
        await asyncio.sleep(interval)

    # Timeout expired
    if message:
        raise TimeoutError(f"Timeout waiting for condition: {message}")
    return False


async def wait_for_condition(
    condition_fn: Callable[[], Any],
    timeout: float = 5.0,
    interval: float = 0.05,
    description: str = "condition",
) -> None:
    """Wait for a condition, raising TimeoutError on failure.

    Strict version of wait_until that always raises on timeout.
    Use this when the condition MUST be met.

    Args:
        condition_fn: Function that returns truthy when condition is met
        timeout: Maximum time to wait in seconds
        interval: Polling interval in seconds
        description: Description of what's being waited for (error message)

    Raises:
        TimeoutError: If condition is not met within timeout

    Example:
        # Wait for database to be ready
        await wait_for_condition(
            lambda: db.is_connected(),
            timeout=5.0,
            description="database connection"
        )
    """
    result = await wait_until(condition_fn, timeout, interval)
    if not result:
        raise TimeoutError(
            f"Timeout waiting for {description} after {timeout}s"
        )


async def wait_with_backoff(
    condition_fn: Callable[[], Any],
    max_timeout: float = 10.0,
    initial_interval: float = 0.01,
    max_interval: float = 0.5,
    backoff_factor: float = 2.0,
) -> bool:
    """Wait with exponential backoff for condition.

    More efficient than fixed intervals when waiting for long-running operations.
    Starts with fast polling and gradually slows down.

    Args:
        condition_fn: Function that returns truthy when condition is met
        max_timeout: Maximum time to wait in seconds
        initial_interval: Initial polling interval in seconds
        max_interval: Maximum polling interval in seconds
        backoff_factor: Multiplier for interval after each check

    Returns:
        True if condition was met, False if timeout expired
    """
    start_time = datetime.now()
    deadline = start_time + timedelta(seconds=max_timeout)
    interval = initial_interval

    while datetime.now() < deadline:
        if condition_fn():
            return True
        await asyncio.sleep(interval)
        # Exponential backoff with cap
        interval = min(interval * backoff_factor, max_interval)

    return False


class AsyncCondition:
    """Stateful condition checker for complex async scenarios.

    Useful when you need to wait for multiple conditions or track state changes.

    Example:
        condition = AsyncCondition()

        # In background task
        condition.set("ready")

        # In test
        await condition.wait_for("ready", timeout=5.0)
    """

    def __init__(self):
        self._state: Optional[str] = None
        self._event = asyncio.Event()

    def set(self, state: str) -> None:
        """Set the condition state."""
        self._state = state
        self._event.set()

    def clear(self) -> None:
        """Clear the current state."""
        self._state = None
        self._event.clear()

    async def wait_for(self, expected_state: str, timeout: float = 5.0) -> bool:
        """Wait for a specific state."""
        deadline = datetime.now() + timedelta(seconds=timeout)

        while datetime.now() < deadline:
            if self._state == expected_state:
                return True
            self._event.clear()

            # Wait with remaining timeout
            remaining = (deadline - datetime.now()).total_seconds()
            if remaining <= 0:
                break

            try:
                await asyncio.wait_for(self._event.wait(), timeout=min(0.1, remaining))
            except asyncio.TimeoutError:
                pass

        return self._state == expected_state

    @property
    def state(self) -> Optional[str]:
        """Current state value."""
        return self._state


# ============================================================================
# Common Wait Patterns
# ============================================================================

async def wait_for_task_completion(
    task_container: Any,
    timeout: float = 5.0,
    interval: float = 0.05,
) -> bool:
    """Wait for a background task to complete.

    Args:
        task_container: Object with .status attribute or .is_done() method
        timeout: Maximum wait time
        interval: Polling interval

    Returns:
        True if task completed
    """
    def check_completion():
        # Check for status attribute
        if hasattr(task_container, "status"):
            status = str(task_container.status).lower()
            return status in ("completed", "failed", "done")
        # Check for is_done() method
        if hasattr(task_container, "is_done"):
            return task_container.is_done()
        # Check for done() method (asyncio Task style)
        if hasattr(task_container, "done"):
            return task_container.done()
        return False

    return await wait_until(check_completion, timeout, interval)


async def wait_for_state_change(
    get_state_fn: Callable[[], Any],
    expected_state: Any,
    timeout: float = 5.0,
    interval: float = 0.05,
) -> bool:
    """Wait for a state to change to an expected value.

    Args:
        get_state_fn: Function that returns current state
        expected_state: The state value to wait for
        timeout: Maximum wait time
        interval: Polling interval

    Returns:
        True if state changed to expected value
    """
    return await wait_until(
        lambda: get_state_fn() == expected_state,
        timeout,
        interval,
        f"state change to {expected_state}"
    )


async def wait_for_count(
    counter_fn: Callable[[], int],
    min_count: int,
    timeout: float = 5.0,
    interval: float = 0.05,
) -> bool:
    """Wait for a counter to reach a minimum value.

    Common pattern for testing queue processing, batch operations, etc.

    Args:
        counter_fn: Function that returns current count
        min_count: Minimum count to wait for
        timeout: Maximum wait time
        interval: Polling interval

    Returns:
        True if count reached minimum
    """
    return await wait_until(
        lambda: counter_fn() >= min_count,
        timeout,
        interval,
        f"count >= {min_count}"
    )
