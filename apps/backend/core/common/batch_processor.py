import anyio
import asyncio
import logging
import time
import inspect
from dataclasses import dataclass
from typing import (
    Any,
    Callable,
    Dict,
    Iterator,
    List,
    Optional,
    TypeVar,
    Union,
    Awaitable,
    cast,
    TypedDict,
)
from tqdm import tqdm

logger = logging.getLogger(__name__)

T = TypeVar("T")


@dataclass
class BatchProcessorConfig:
    """Configuration for batch processor - enables DI for testing."""

    batch_size: int = 100
    max_workers: int = 4
    retry_attempts: int = 3
    base_delay_seconds: float = 1.0  # Base for exponential backoff
    max_delay_seconds: float = 60.0  # Cap for retry delay
    enable_progress_bar: bool = True  # Can disable for tests

    # Injected dependencies for testing
    sleep_fn: Optional[Callable[[float], Awaitable[None]]] = None  # Async sleep
    sleep_sync_fn: Optional[Callable[[float], None]] = None  # Sync sleep
    tqdm_fn: Optional[Callable] = None  # Progress bar factory


class BatchResults(TypedDict):
    total: int
    processed: int
    failed: int
    errors: List[str]


class BatchProcessor:
    """Industrial-grade Batch Processor with structured concurrency (AnyIO).

    2026 REFACTOR: Now supports Dependency Injection for testability.
    """

    def __init__(
        self,
        batch_size: int = 100,
        max_workers: int = 4,
        retry_attempts: int = 3,
        config: Optional[BatchProcessorConfig] = None,
    ):
        self.config = config or BatchProcessorConfig(
            batch_size=batch_size,
            max_workers=max_workers,
            retry_attempts=retry_attempts,
        )
        self._semaphore = anyio.Semaphore(self.config.max_workers)

    def _get_tqdm(self, iterable, **kwargs):
        """Get progress bar or plain iterator based on config."""
        if not self.config.enable_progress_bar:
            return iterable
        tqdm_fn = self.config.tqdm_fn or tqdm
        return tqdm_fn(iterable, **kwargs)

    async def _sleep_async(self, delay: float) -> None:
        """Async sleep with DI support."""
        if self.config.sleep_fn:
            await self.config.sleep_fn(delay)
        else:
            await anyio.sleep(delay)

    def _sleep_sync(self, delay: float) -> None:
        """Sync sleep with DI support."""
        if self.config.sleep_sync_fn:
            self.config.sleep_sync_fn(delay)
        else:
            time.sleep(delay)

    def _calculate_backoff(self, attempt: int) -> float:
        """Calculate exponential backoff delay."""
        delay = self.config.base_delay_seconds * (2**attempt)
        return min(delay, self.config.max_delay_seconds)

    async def process_batches_async(
        self,
        items: List[T],
        process_fn: Union[
            Callable[[List[T]], Any], Callable[[List[T]], Awaitable[Any]]
        ],
        description: str = "Processing Async",
    ) -> BatchResults:
        """Modern asynchronous task processing with semaphore-based concurrency control."""
        results: BatchResults = {
            "total": len(items),
            "processed": 0,
            "failed": 0,
            "errors": [],
        }

        batches = [
            items[i : i + self.config.batch_size]
            for i in range(0, len(items), self.config.batch_size)
        ]

        async with anyio.create_task_group() as tg:
            for batch in self._get_tqdm(batches, desc=description):
                tg.start_soon(
                    self._process_batch_with_semaphore, batch, process_fn, results
                )

        return results

    async def _process_batch_with_semaphore(
        self,
        batch: List[T],
        process_fn: Union[
            Callable[[List[T]], Any], Callable[[List[T]], Awaitable[Any]]
        ],
        results: BatchResults,
    ):
        """Worker that acquires semaphore and executes batch with retry."""
        async with self._semaphore:
            try:
                await self._process_with_retry_async(batch, process_fn)
                results["processed"] += len(batch)
            except Exception as e:
                results["failed"] += len(batch)
                results["errors"].append(str(e))
                logger.error(
                    f"Batch execution failed after {self.config.retry_attempts} attempts: {e}"
                )

    async def _process_with_retry_async(
        self,
        batch: List[T],
        process_fn: Union[
            Callable[[List[T]], Any], Callable[[List[T]], Awaitable[Any]]
        ],
    ) -> Any:
        """Process batch with exponential backoff using monotonic clock."""
        last_error = None

        for attempt in range(self.config.retry_attempts):
            try:
                if asyncio.iscoroutinefunction(
                    process_fn
                ) or inspect.iscoroutinefunction(process_fn):
                    return await cast(Callable[[List[T]], Awaitable[Any]], process_fn)(
                        batch
                    )

                # Check if it returns an awaitable even if not marked as coroutine function
                res = process_fn(batch)
                if asyncio.iscoroutine(res) or inspect.isawaitable(res):
                    return await res

                # Truly synchronous: offload to thread to avoid blocking the loop
                return await anyio.to_thread.run_sync(process_fn, batch)

            except Exception as e:
                last_error = e
                logger.warning(f"Batch attempt {attempt + 1} failed: {e}")
                if attempt < self.config.retry_attempts - 1:
                    await self._sleep_async(self._calculate_backoff(attempt))

        if last_error is not None:
            raise last_error
        raise RuntimeError("Batch execution failed without capturing error")

    def process_batches(
        self,
        items: List[T],
        process_fn: Callable[[List[T]], Dict[str, Any]],
        description: str = "Processing",
    ) -> BatchResults:
        """Legacy synchronous processing entry point."""
        results: BatchResults = {
            "total": len(items),
            "processed": 0,
            "failed": 0,
            "errors": [],
        }

        batches = list(self.chunk_list(items, self.config.batch_size))

        for batch in self._get_tqdm(batches, desc=description):
            try:
                self._process_with_retry(batch, process_fn)
                results["processed"] += len(batch)
            except Exception as e:
                results["failed"] += len(batch)
                results["errors"].append(str(e))
                logger.error(f"Batch failed: {e}")

        return results

    def _process_with_retry(
        self, batch: List[T], process_fn: Callable[[List[T]], Any]
    ) -> Any:
        """Synchronous process with retry logic."""
        last_error = None
        for attempt in range(self.config.retry_attempts):
            try:
                return process_fn(batch)
            except Exception as e:
                last_error = e
                logger.warning(f"Attempt {attempt + 1} failed: {e}")
                if attempt < self.config.retry_attempts - 1:
                    self._sleep_sync(self._calculate_backoff(attempt))
        if last_error is not None:
            raise last_error
        raise RuntimeError("Batch failed without capturing error")

    def chunk_list(self, lst: List[T], chunk_size: int) -> Iterator[List[T]]:
        """Split list into chunks."""
        for i in range(0, len(lst), chunk_size):
            yield lst[i : i + chunk_size]
