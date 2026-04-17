"""Unit tests for batch_processor module with DI support.

Tests for refactored, dependency-injection-friendly batch processor.
"""

import pytest
import asyncio
from typing import List, Dict, Any
from unittest.mock import AsyncMock, MagicMock

from backend.domain.common.batch_processor import (
    BatchProcessor,
    BatchProcessorConfig,
    BatchResults,
)


# =============================================================================
# Test Fixtures and Helpers
# =============================================================================

class MockSleepTracker:
    """Tracks sleep calls for testing."""
    def __init__(self):
        self.async_delays: List[float] = []
        self.sync_delays: List[float] = []
    
    async def async_sleep(self, delay: float) -> None:
        self.async_delays.append(delay)
    
    def sync_sleep(self, delay: float) -> None:
        self.sync_delays.append(delay)


class MockTqdm:
    """Mock tqdm that just returns the iterable."""
    def __init__(self, iterable, **kwargs):
        self.iterable = iterable
        self.kwargs = kwargs
    
    def __iter__(self):
        return iter(self.iterable)
    
    def __enter__(self):
        return self
    
    def __exit__(self, *args):
        pass


def mock_tqdm_factory(iterable, **kwargs):
    return MockTqdm(iterable, **kwargs)


# =============================================================================
# Basic Config Tests
# =============================================================================

class TestBatchProcessorConfig:
    """Tests for configuration dataclass."""
    
    def test_default_config(self):
        """Config should have sensible defaults."""
        config = BatchProcessorConfig()
        
        assert config.batch_size == 100
        assert config.max_workers == 4
        assert config.retry_attempts == 3
        assert config.base_delay_seconds == 1.0
        assert config.max_delay_seconds == 60.0
        assert config.enable_progress_bar is True
        assert config.sleep_fn is None
        assert config.sleep_sync_fn is None
        assert config.tqdm_fn is None
    
    def test_custom_config(self):
        """Config should accept custom values."""
        config = BatchProcessorConfig(
            batch_size=50,
            max_workers=8,
            retry_attempts=5,
            base_delay_seconds=0.5,
            max_delay_seconds=30.0,
            enable_progress_bar=False
        )
        
        assert config.batch_size == 50
        assert config.max_workers == 8
        assert config.retry_attempts == 5
        assert config.base_delay_seconds == 0.5
        assert config.max_delay_seconds == 30.0
        assert config.enable_progress_bar is False
    
    def test_config_with_injected_dependencies(self):
        """Config should accept injected dependencies."""
        tracker = MockSleepTracker()
        config = BatchProcessorConfig(
            sleep_fn=tracker.async_sleep,
            sleep_sync_fn=tracker.sync_sleep,
            tqdm_fn=mock_tqdm_factory,
            enable_progress_bar=False
        )
        
        # Check that functions are set (can't use 'is' with bound methods)
        assert config.sleep_fn == tracker.async_sleep
        assert config.sleep_sync_fn == tracker.sync_sleep
        assert config.tqdm_fn == mock_tqdm_factory


# =============================================================================
# Basic Initialization Tests
# =============================================================================

class TestBatchProcessorInitialization:
    """Tests for processor initialization."""
    
    def test_default_initialization(self):
        """Processor should initialize with defaults."""
        processor = BatchProcessor()
        
        assert processor.config.batch_size == 100
        assert processor.config.max_workers == 4
        assert processor.config.retry_attempts == 3
        assert processor._semaphore is not None
    
    def test_custom_params_initialization(self):
        """Processor should accept custom parameters."""
        processor = BatchProcessor(
            batch_size=50,
            max_workers=8,
            retry_attempts=5
        )
        
        assert processor.config.batch_size == 50
        assert processor.config.max_workers == 8
        assert processor.config.retry_attempts == 5
    
    def test_config_object_initialization(self):
        """Processor should accept config object."""
        config = BatchProcessorConfig(
            batch_size=25,
            max_workers=2,
            enable_progress_bar=False
        )
        processor = BatchProcessor(config=config)
        
        assert processor.config is config
        assert processor.config.batch_size == 25


# =============================================================================
# Synchronous Processing Tests
# =============================================================================

class TestSynchronousProcessing:
    """Tests for synchronous batch processing."""
    
    def test_process_batches_success(self):
        """Should process all items successfully."""
        processor = BatchProcessor(
            batch_size=10,
            config=BatchProcessorConfig(enable_progress_bar=False)
        )
        
        items = list(range(25))  # 25 items
        processed_count = [0]
        
        def process_fn(batch: List[int]) -> Dict[str, Any]:
            processed_count[0] += len(batch)
            return {"processed": len(batch)}
        
        results = processor.process_batches(items, process_fn)
        
        assert results["total"] == 25
        assert results["processed"] == 25
        assert results["failed"] == 0
        assert len(results["errors"]) == 0
        assert processed_count[0] == 25  # All items processed
    
    def test_process_batches_with_failures(self):
        """Should handle batch failures gracefully."""
        processor = BatchProcessor(
            batch_size=5,
            retry_attempts=1,  # No retry
            config=BatchProcessorConfig(enable_progress_bar=False, retry_attempts=1)
        )
        
        items = list(range(10))
        
        def process_fn(batch: List[int]) -> Dict[str, Any]:
            if len(batch) > 3:  # Fail larger batches
                raise ValueError("Batch too large")
            return {"processed": len(batch)}
        
        results = processor.process_batches(items, process_fn)
        
        assert results["total"] == 10
        assert results["failed"] > 0
        assert len(results["errors"]) > 0
    
    def test_chunk_list(self):
        """Should split list into correct chunks."""
        processor = BatchProcessor(batch_size=3)
        
        items = [1, 2, 3, 4, 5, 6, 7]
        chunks = list(processor.chunk_list(items, 3))
        
        assert len(chunks) == 3
        assert chunks[0] == [1, 2, 3]
        assert chunks[1] == [4, 5, 6]
        assert chunks[2] == [7]


# =============================================================================
# Asynchronous Processing Tests
# =============================================================================

class TestAsynchronousProcessing:
    """Tests for async batch processing."""
    
    @pytest.mark.asyncio
    async def test_process_batches_async_success(self):
        """Should process all items asynchronously."""
        processor = BatchProcessor(
            batch_size=10,
            max_workers=4,
            config=BatchProcessorConfig(enable_progress_bar=False)
        )
        
        items = list(range(25))
        processed_batches: List[List[int]] = []
        
        async def process_fn(batch: List[int]) -> Dict[str, Any]:
            processed_batches.append(batch)
            await asyncio.sleep(0.001)  # Simulate async work
            return {"processed": len(batch)}
        
        results = await processor.process_batches_async(items, process_fn)
        
        assert results["total"] == 25
        assert results["processed"] == 25
        assert results["failed"] == 0
    
    @pytest.mark.asyncio
    async def test_process_batches_async_sync_function(self):
        """Should handle synchronous functions in async context."""
        processor = BatchProcessor(
            batch_size=5,
            config=BatchProcessorConfig(enable_progress_bar=False)
        )
        
        items = list(range(10))
        
        def sync_process_fn(batch: List[int]) -> Dict[str, Any]:
            return {"processed": len(batch)}
        
        results = await processor.process_batches_async(items, sync_process_fn)
        
        assert results["total"] == 10
        assert results["processed"] == 10
    
    @pytest.mark.asyncio
    async def test_process_batches_async_with_retry(self):
        """Should retry failed batches."""
        tracker = MockSleepTracker()
        processor = BatchProcessor(
            batch_size=5,
            retry_attempts=3,
            config=BatchProcessorConfig(
                enable_progress_bar=False,
                retry_attempts=3,
                sleep_fn=tracker.async_sleep,
                base_delay_seconds=0.1  # Fast retry for tests
            )
        )
        
        items = list(range(5))
        attempt_count = [0]
        
        async def flaky_process_fn(batch: List[int]) -> Dict[str, Any]:
            attempt_count[0] += 1
            if attempt_count[0] < 3:
                raise ValueError(f"Attempt {attempt_count[0]} failed")
            return {"processed": len(batch)}
        
        results = await processor.process_batches_async(items, flaky_process_fn)
        
        assert results["processed"] == 5
        assert attempt_count[0] == 3  # Took 3 attempts
        assert len(tracker.async_delays) == 2  # 2 retries with delays


# =============================================================================
# Retry Logic Tests
# =============================================================================

class TestRetryLogic:
    """Tests for retry behavior."""
    
    def test_retry_sync_eventual_success(self):
        """Should eventually succeed after retries."""
        tracker = MockSleepTracker()
        processor = BatchProcessor(
            retry_attempts=3,
            config=BatchProcessorConfig(
                retry_attempts=3,
                sleep_sync_fn=tracker.sync_sleep,
                base_delay_seconds=0.1
            )
        )
        
        attempt_count = [0]
        
        def flaky_fn(batch: List[int]) -> Dict[str, Any]:
            attempt_count[0] += 1
            if attempt_count[0] < 3:
                raise ValueError("Fail")
            return {"ok": True}
        
        result = processor._process_with_retry([1, 2, 3], flaky_fn)
        
        assert result == {"ok": True}
        assert attempt_count[0] == 3
        assert len(tracker.sync_delays) == 2
    
    def test_retry_sync_eventual_failure(self):
        """Should fail after all retries exhausted."""
        processor = BatchProcessor(
            config=BatchProcessorConfig(retry_attempts=2)
        )
        
        def always_fails(batch: List[int]) -> Dict[str, Any]:
            raise ValueError("Always fails")
        
        with pytest.raises(ValueError, match="Always fails"):
            processor._process_with_retry([1, 2], always_fails)
    
    @pytest.mark.asyncio
    async def test_retry_async_eventual_success(self):
        """Should eventually succeed after async retries."""
        tracker = MockSleepTracker()
        processor = BatchProcessor(
            config=BatchProcessorConfig(
                retry_attempts=3,
                sleep_fn=tracker.async_sleep,
                base_delay_seconds=0.01
            )
        )
        
        attempt_count = [0]
        
        async def flaky_fn(batch: List[int]) -> Dict[str, Any]:
            attempt_count[0] += 1
            if attempt_count[0] < 3:
                raise ValueError("Fail")
            return {"ok": True}
        
        result = await processor._process_with_retry_async([1, 2, 3], flaky_fn)
        
        assert result == {"ok": True}
        assert attempt_count[0] == 3


# =============================================================================
# Backoff Calculation Tests
# =============================================================================

class TestBackoffCalculation:
    """Tests for exponential backoff calculation."""
    
    def test_backoff_calculation(self):
        """Should calculate correct exponential backoff."""
        processor = BatchProcessor(
            config=BatchProcessorConfig(base_delay_seconds=1.0)
        )
        
        assert processor._calculate_backoff(0) == 1.0  # 1 * 2^0
        assert processor._calculate_backoff(1) == 2.0  # 1 * 2^1
        assert processor._calculate_backoff(2) == 4.0  # 1 * 2^2
        assert processor._calculate_backoff(3) == 8.0  # 1 * 2^3
    
    def test_backoff_respects_max_delay(self):
        """Should cap backoff at max_delay_seconds."""
        processor = BatchProcessor(
            config=BatchProcessorConfig(
                base_delay_seconds=10.0,
                max_delay_seconds=50.0
            )
        )
        
        assert processor._calculate_backoff(0) == 10.0
        assert processor._calculate_backoff(1) == 20.0
        assert processor._calculate_backoff(2) == 40.0
        assert processor._calculate_backoff(3) == 50.0  # Capped
        assert processor._calculate_backoff(4) == 50.0  # Capped


# =============================================================================
# Dependency Injection Tests
# =============================================================================

class TestDependencyInjection:
    """Tests for DI functionality."""
    
    def test_custom_tqdm_factory(self):
        """Should use custom tqdm factory."""
        custom_tqdm_called = [False]
        
        def custom_tqdm(iterable, **kwargs):
            custom_tqdm_called[0] = True
            return iterable
        
        processor = BatchProcessor(
            config=BatchProcessorConfig(
                tqdm_fn=custom_tqdm,
                enable_progress_bar=True
            )
        )
        
        items = list(range(5))
        
        def process_fn(batch: List[int]) -> Dict[str, Any]:
            return {"ok": True}
        
        processor.process_batches(items, process_fn)
        
        assert custom_tqdm_called[0] is True
    
    def test_disabled_progress_bar(self):
        """Should skip tqdm when disabled."""
        processor = BatchProcessor(
            config=BatchProcessorConfig(enable_progress_bar=False)
        )
        
        items = list(range(5))
        result = processor._get_tqdm(items, desc="Test")
        
        # Should return the iterable directly, not wrapped
        assert result is items
    
    @pytest.mark.asyncio
    async def test_custom_async_sleep(self):
        """Should use custom async sleep function."""
        sleep_calls: List[float] = []
        
        async def custom_sleep(delay: float) -> None:
            sleep_calls.append(delay)
        
        processor = BatchProcessor(
            config=BatchProcessorConfig(
                sleep_fn=custom_sleep,
                base_delay_seconds=0.5
            )
        )
        
        await processor._sleep_async(1.5)
        
        assert sleep_calls == [1.5]
    
    def test_custom_sync_sleep(self):
        """Should use custom sync sleep function."""
        sleep_calls: List[float] = []
        
        def custom_sleep(delay: float) -> None:
            sleep_calls.append(delay)
        
        processor = BatchProcessor(
            config=BatchProcessorConfig(sleep_sync_fn=custom_sleep)
        )
        
        processor._sleep_sync(2.0)
        
        assert sleep_calls == [2.0]


# =============================================================================
# Edge Case Tests
# =============================================================================

class TestEdgeCases:
    """Tests for edge cases and error handling."""
    
    def test_empty_list(self):
        """Should handle empty list gracefully."""
        processor = BatchProcessor(
            config=BatchProcessorConfig(enable_progress_bar=False)
        )
        
        def process_fn(batch: List[int]) -> Dict[str, Any]:
            return {"processed": len(batch)}
        
        results = processor.process_batches([], process_fn)
        
        assert results["total"] == 0
        assert results["processed"] == 0
        assert results["failed"] == 0
    
    @pytest.mark.asyncio
    async def test_empty_list_async(self):
        """Should handle empty list in async mode."""
        processor = BatchProcessor(
            config=BatchProcessorConfig(enable_progress_bar=False)
        )
        
        async def process_fn(batch: List[int]) -> Dict[str, Any]:
            return {"processed": len(batch)}
        
        results = await processor.process_batches_async([], process_fn)
        
        assert results["total"] == 0
        assert results["processed"] == 0
    
    def test_single_item(self):
        """Should handle single item."""
        processor = BatchProcessor(
            batch_size=10,
            config=BatchProcessorConfig(enable_progress_bar=False)
        )
        
        def process_fn(batch: List[int]) -> Dict[str, Any]:
            return {"sum": sum(batch)}
        
        results = processor.process_batches([42], process_fn)
        
        assert results["total"] == 1
        assert results["processed"] == 1
    
    def test_batch_size_larger_than_list(self):
        """Should handle batch size larger than input."""
        processor = BatchProcessor(
            batch_size=100,
            config=BatchProcessorConfig(enable_progress_bar=False)
        )
        
        def process_fn(batch: List[int]) -> Dict[str, Any]:
            return {"size": len(batch)}
        
        results = processor.process_batches([1, 2, 3], process_fn)
        
        assert results["total"] == 3
        assert results["processed"] == 3


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
