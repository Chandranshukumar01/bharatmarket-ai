"""P0 Critical: Batch processor is data pipeline infrastructure.

Failure modes:
- Batch failure not isolated → entire pipeline fails
- Retry storm → API rate limit hit
- Memory exhaustion → OOM kill
- No progress on large batches → timeout
"""

import pytest
import asyncio


class TestBatchProcessorCriticalPaths:
    """Test batch processing under failure."""

    @pytest.mark.asyncio
    async def test_batch_processor_processes_all_items(self):
        """P0: Should process all items in batches."""
        from backend.core.common.batch_processor import (
            BatchProcessor,
            BatchProcessorConfig,
        )

        config = BatchProcessorConfig(batch_size=10, max_workers=2)
        processor = BatchProcessor(config=config)

        items = list(range(25))

        async def process_batch(batch):
            return [x * 2 for x in batch]

        results = await processor.process_batches_async(items, process_batch)

        assert results["total"] == 25
        assert results["processed"] == 25
        assert results["failed"] == 0

    @pytest.mark.asyncio
    async def test_batch_processor_isolates_batch_failures(self):
        """P0: One failing batch should not kill entire pipeline.

        Tests line 117-121 - partial failure handling.
        """
        from backend.core.common.batch_processor import (
            BatchProcessor,
            BatchProcessorConfig,
        )

        config = BatchProcessorConfig(batch_size=5, max_workers=2)
        processor = BatchProcessor(config=config)

        items = list(range(15))  # 3 batches of 5

        async def flaky_process(batch):
            if batch[0] == 5:  # Second batch fails
                raise ValueError("Batch failed!")
            return batch

        results = await processor.process_batches_async(items, flaky_process)

        assert results["total"] == 15
        assert results["processed"] == 10  # Batches 1 and 3
        assert results["failed"] == 5  # Batch 2
        assert len(results["errors"]) == 1

    @pytest.mark.asyncio
    async def test_batch_processor_retry_logic(self):
        """P0: Should retry failed batches with exponential backoff.

        Tests line 123-152 - retry is critical for reliability.
        """
        from backend.core.common.batch_processor import (
            BatchProcessor,
            BatchProcessorConfig,
        )

        config = BatchProcessorConfig(
            batch_size=5,
            retry_attempts=3,
            base_delay_seconds=0.01,  # Fast for tests
        )
        processor = BatchProcessor(config=config)

        attempts = []

        async def eventually_succeed(batch):
            attempts.append(1)
            if len(attempts) < 3:
                raise ValueError(f"Attempt {len(attempts)} failed")
            return batch

        results = await processor.process_batches_async([1, 2, 3], eventually_succeed)

        assert results["processed"] == 3
        assert len(attempts) == 3, "Should retry until success"

    @pytest.mark.asyncio
    async def test_batch_processor_max_workers_limits_concurrency(self):
        """P0: Should respect max_workers to prevent resource exhaustion."""
        from backend.core.common.batch_processor import (
            BatchProcessor,
            BatchProcessorConfig,
        )

        config = BatchProcessorConfig(batch_size=1, max_workers=2)
        processor = BatchProcessor(config=config)

        concurrent_count = 0
        max_concurrent = 0

        async def count_concurrent(batch):
            nonlocal concurrent_count, max_concurrent
            concurrent_count += 1
            max_concurrent = max(max_concurrent, concurrent_count)
            await asyncio.sleep(0.05)  # Hold concurrency
            concurrent_count -= 1
            return batch

        items = list(range(10))
        await processor.process_batches_async(items, count_concurrent)

        assert max_concurrent <= 2, f"Max workers exceeded: {max_concurrent}"

    @pytest.mark.asyncio
    async def test_batch_processor_sync_function_offloaded(self):
        """P1: Should offload sync functions to thread pool."""
        from backend.core.common.batch_processor import (
            BatchProcessor,
            BatchProcessorConfig,
        )

        config = BatchProcessorConfig(batch_size=2, max_workers=2)
        processor = BatchProcessor(config=config)

        def sync_process(batch):
            # Simulate CPU work
            return [x * 2 for x in batch]

        results = await processor.process_batches_async([1, 2, 3, 4], sync_process)

        assert results["processed"] == 4

    def test_batch_processor_sync_entry_point(self):
        """P1: Should support synchronous processing."""
        from backend.core.common.batch_processor import (
            BatchProcessor,
            BatchProcessorConfig,
        )

        config = BatchProcessorConfig(batch_size=3, enable_progress_bar=False)
        processor = BatchProcessor(config=config)

        def process_batch(batch):
            return [x * 2 for x in batch]

        results = processor.process_batches([1, 2, 3, 4, 5], process_batch)

        assert results["total"] == 5
        assert results["processed"] == 5


class TestBatchProcessorRetryBackoff:
    """Test retry backoff calculation."""

    def test_exponential_backoff_calculation(self):
        """P0: Should use exponential backoff with cap."""
        from backend.core.common.batch_processor import (
            BatchProcessor,
            BatchProcessorConfig,
        )

        config = BatchProcessorConfig(base_delay_seconds=1.0, max_delay_seconds=10.0)
        processor = BatchProcessor(config=config)

        assert processor._calculate_backoff(0) == 1.0  # 1 * 2^0
        assert processor._calculate_backoff(1) == 2.0  # 1 * 2^1
        assert processor._calculate_backoff(2) == 4.0  # 1 * 2^2
        assert processor._calculate_backoff(10) == 10.0  # Capped at max
