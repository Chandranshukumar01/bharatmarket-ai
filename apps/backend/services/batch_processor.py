import anyio
import asyncio
import logging
import time
import inspect
from typing import (
    Any,
    Callable,
    Dict,
    Iterator,
    List,
    TypeVar,
    Union,
    Awaitable,
    cast,
    TypedDict,
)
from tqdm import tqdm

logger = logging.getLogger(__name__)

T = TypeVar("T")


class BatchResults(TypedDict):
    total: int
    processed: int
    failed: int
    errors: List[str]


class BatchProcessor:
    """Industrial-grade Batch Processor with structured concurrency (AnyIO)."""

    def __init__(
        self, batch_size: int = 100, max_workers: int = 4, retry_attempts: int = 3
    ):
        self.batch_size = batch_size
        self.max_workers = max_workers
        self.retry_attempts = retry_attempts
        self._semaphore = anyio.Semaphore(max_workers)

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
            items[i : i + self.batch_size]
            for i in range(0, len(items), self.batch_size)
        ]

        async with anyio.create_task_group() as tg:
            for batch in tqdm(batches, desc=description):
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
                    f"Batch execution failed after {self.retry_attempts} attempts: {e}"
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

        for attempt in range(self.retry_attempts):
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
                if attempt < self.retry_attempts - 1:
                    # Industrial-grade backoff using anyio sleep
                    await anyio.sleep(2**attempt)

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

        batches = list(self.chunk_list(items, self.batch_size))

        for batch in tqdm(batches, desc=description):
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
        for attempt in range(self.retry_attempts):
            try:
                return process_fn(batch)
            except Exception as e:
                last_error = e
                logger.warning(f"Attempt {attempt + 1} failed: {e}")
                if attempt < self.retry_attempts - 1:
                    time.sleep(2**attempt)
        if last_error is not None:
            raise last_error
        raise RuntimeError("Batch failed without capturing error")

    def chunk_list(self, lst: List[T], chunk_size: int) -> Iterator[List[T]]:
        """Split list into chunks."""
        for i in range(0, len(lst), chunk_size):
            yield lst[i : i + chunk_size]
