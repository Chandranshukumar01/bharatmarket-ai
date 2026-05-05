"""Retry with exponential backoff for production resilience.

2026 P1 UPGRADE: Protects against transient failures in distributed systems.
"""

import asyncio
import logging
import random
from typing import Callable, TypeVar, Optional, Tuple
from functools import wraps

logger = logging.getLogger(__name__)
T = TypeVar('T')


class RetryConfig:
    """Configuration for retry behavior."""
    
    def __init__(
        self,
        max_retries: int = 3,
        base_delay: float = 1.0,
        max_delay: float = 60.0,
        exponential_base: float = 2.0,
        jitter: bool = True,
        retryable_exceptions: Tuple[type, ...] = (Exception,),
    ):
        self.max_retries = max_retries
        self.base_delay = base_delay
        self.max_delay = max_delay
        self.exponential_base = exponential_base
        self.jitter = jitter
        self.retryable_exceptions = retryable_exceptions


def calculate_delay(attempt: int, config: RetryConfig) -> float:
    """Calculate delay with exponential backoff and jitter."""
    # Exponential: base * (2 ^ attempt)
    delay = config.base_delay * (config.exponential_base ** attempt)
    
    # Cap at max_delay
    delay = min(delay, config.max_delay)
    
    # Add jitter (±25%) to prevent thundering herd
    if config.jitter:
        jitter = delay * 0.25 * (2 * random.random() - 1)
        delay += jitter
    
    return delay


async def retry_with_backoff(
    fn: Callable[[], T],
    config: Optional[RetryConfig] = None,
    operation_name: str = "operation",
) -> T:
    """
    Execute async function with retry and exponential backoff.
    
    Args:
        fn: Async function to execute
        config: Retry configuration
        operation_name: Name for logging
        
    Returns:
        Result of fn()
        
    Raises:
        Last exception if all retries exhausted
    """
    config = config or RetryConfig()
    last_exception = None
    
    for attempt in range(config.max_retries):
        try:
            return await fn()
        except config.retryable_exceptions as e:
            last_exception = e
            
            if attempt == config.max_retries - 1:
                logger.error(
                    f"{operation_name}: All {config.max_retries} retries exhausted. "
                    f"Last error: {e}"
                )
                raise
            
            delay = calculate_delay(attempt, config)
            logger.warning(
                f"{operation_name}: Attempt {attempt + 1}/{config.max_retries} failed: {e}. "
                f"Retrying in {delay:.2f}s..."
            )
            await asyncio.sleep(delay)
    
    # Should never reach here
    raise last_exception or RuntimeError("Unexpected retry loop exit")


def with_retry(
    max_retries: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 60.0,
    retryable_exceptions: Tuple[type, ...] = (Exception,),
):
    """Decorator for retry with backoff."""
    config = RetryConfig(
        max_retries=max_retries,
        base_delay=base_delay,
        max_delay=max_delay,
        retryable_exceptions=retryable_exceptions,
    )
    
    def decorator(fn: Callable):
        @wraps(fn)
        async def wrapper(*args, **kwargs):
            return await retry_with_backoff(
                lambda: fn(*args, **kwargs),
                config=config,
                operation_name=fn.__name__,
            )
        return wrapper
    return decorator


# Pre-configured retry policies for common scenarios

RETRY_LLM = RetryConfig(
    max_retries=3,
    base_delay=1.0,
    max_delay=30.0,
    retryable_exceptions=(Exception,),  # LLM APIs can fail transiently
)

RETRY_DB = RetryConfig(
    max_retries=3,
    base_delay=0.5,
    max_delay=10.0,
    retryable_exceptions=(Exception,),  # Connection timeouts, brief unavailability
)

RETRY_NEO4J = RetryConfig(
    max_retries=2,
    base_delay=1.0,
    max_delay=15.0,
    retryable_exceptions=(Exception,),
)

RETRY_EXTERNAL_API = RetryConfig(
    max_retries=3,
    base_delay=2.0,
    max_delay=60.0,
    retryable_exceptions=(Exception,),
)
