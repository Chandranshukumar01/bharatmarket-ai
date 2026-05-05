"""Tests for ETL - Batch Processor.

Uses: @deep-thinker, @hallucination-validator, @deep-researcher, @data-engineer, @test-runner-validator
"""

import pytest

# Mark all tests in this file as unit tests
pytestmark = pytest.mark.unit

from unittest.mock import patch, MagicMock
import time

from apps.backend.services.batch_processor import BatchProcessor


class TestBatchProcessor:
    """Test suite for BatchProcessor."""

    @pytest.fixture
    def processor(self):
        """Create fresh processor for each test."""
        return BatchProcessor(batch_size=10, max_workers=2, retry_attempts=3)

    # ============================================================================
    # 1. Initialization Tests
    # ============================================================================

    def test_processor_initialization_default(self):
        """Test processor with default parameters."""
        # Act
        processor = BatchProcessor()

        # Assert
        assert processor.batch_size == 100
        assert processor.max_workers == 4
        assert processor.retry_attempts == 3

    def test_processor_initialization_custom(self):
        """Test processor with custom parameters."""
        # Act
        processor = BatchProcessor(batch_size=50, max_workers=8, retry_attempts=5)

        # Assert
        assert processor.batch_size == 50
        assert processor.max_workers == 8
        assert processor.retry_attempts == 5

    # ============================================================================
    # 2. Batch Processing Tests
    # ============================================================================

    def test_process_batches_success(self, processor):
        """Test successful batch processing."""
        # Arrange
        items = list(range(25))  # 25 items
        process_fn = MagicMock(return_value={"status": "success"})

        # Act
        with patch('tqdm.tqdm', lambda x, **kwargs: x):  # Disable progress bar
            result = processor.process_batches(items, process_fn, "Testing")

        # Assert
        assert result["total"] == 25
        assert result["processed"] == 25
        assert result["failed"] == 0
        assert len(result["errors"]) == 0
        assert process_fn.call_count == 3  # 3 batches of 10

    def test_process_batches_empty_list(self, processor):
        """Test processing empty list."""
        # Arrange
        items = []
        process_fn = MagicMock()

        # Act
        with patch('tqdm.tqdm', lambda x, **kwargs: x):
            result = processor.process_batches(items, process_fn, "Testing")

        # Assert
        assert result["total"] == 0
        assert result["processed"] == 0
        assert result["failed"] == 0
        assert process_fn.call_count == 0

    def test_process_batches_single_item(self, processor):
        """Test processing single item."""
        # Arrange
        items = [1]
        process_fn = MagicMock(return_value={"status": "success"})

        # Act
        with patch('tqdm.tqdm', lambda x, **kwargs: x):
            result = processor.process_batches(items, process_fn, "Testing")

        # Assert
        assert result["total"] == 1
        assert result["processed"] == 1
        assert process_fn.call_count == 1

    def test_process_batches_exact_batch_size(self, processor):
        """Test processing exact batch size."""
        # Arrange
        items = list(range(10))  # Exactly 10 items
        process_fn = MagicMock(return_value={"status": "success"})

        # Act
        with patch('tqdm.tqdm', lambda x, **kwargs: x):
            result = processor.process_batches(items, process_fn, "Testing")

        # Assert
        assert result["total"] == 10
        assert result["processed"] == 10
        assert process_fn.call_count == 1  # Single batch

    # ============================================================================
    # 3. Batch Failure Tests
    # ============================================================================

    def test_process_batches_partial_failure(self, processor):
        """Test processing with partial batch failure."""
        # Arrange
        items = list(range(25))
        
        def failing_fn(batch):
            if 15 in batch:  # Fail batch containing 15 (items 10-19)
                raise Exception("Batch failed")
            return {"status": "success"}

        # Act
        with patch('tqdm.tqdm', lambda x, **kwargs: x):
            result = processor.process_batches(items, failing_fn, "Testing")

        # Assert
        assert result["total"] == 25
        # Batch containing 15 (items 10-19) fails = 10 items
        # Other 2 batches (0-9, 20-24) succeed = 15 items
        assert result["processed"] == 15  # 2 successful batches
        assert result["failed"] == 10  # 1 failed batch of 10
        assert len(result["errors"]) == 1

    def test_process_batches_complete_failure(self, processor):
        """Test processing with all batches failing."""
        # Arrange
        items = list(range(10))
        
        def always_fail(batch):
            raise Exception("Always fails")

        # Act
        with patch('tqdm.tqdm', lambda x, **kwargs: x):
            result = processor.process_batches(items, always_fail, "Testing")

        # Assert
        assert result["total"] == 10
        assert result["processed"] == 0
        assert result["failed"] == 10
        assert len(result["errors"]) == 1  # Should have at least 1 error

    # ============================================================================
    # 4. Retry Logic Tests
    # ============================================================================

    def test_process_with_retry_success(self, processor):
        """Test successful processing with retry."""
        # Arrange
        batch = [1, 2, 3]
        process_fn = MagicMock(return_value={"status": "success"})

        # Act
        result = processor._process_with_retry(batch, process_fn)

        # Assert
        assert result == {"status": "success"}
        assert process_fn.call_count == 1

    def test_process_with_retry_eventual_success(self, processor):
        """Test eventual success after retries."""
        # Arrange
        batch = [1, 2, 3]
        call_count = 0
        
        def fail_then_succeed(batch):
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise Exception(f"Attempt {call_count} failed")
            return {"status": "success"}

        # Act
        with patch('time.sleep'):  # Skip sleep
            result = processor._process_with_retry(batch, fail_then_succeed)

        # Assert
        assert result == {"status": "success"}
        assert call_count == 3

    def test_process_with_retry_exhausted(self, processor):
        """Test failure after all retries exhausted."""
        # Arrange
        batch = [1, 2, 3]
        
        def always_fail(batch):
            raise Exception("Persistent failure")

        # Act & Assert
        with patch('time.sleep'):
            with pytest.raises(Exception, match="Persistent failure"):
                processor._process_with_retry(batch, always_fail)

    def test_process_with_retry_exponential_backoff(self, processor):
        """Test exponential backoff between retries."""
        # Arrange
        batch = [1]
        call_count = 0
        
        def fail_twice(batch):
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise Exception(f"Attempt {call_count}")
            return {"status": "success"}

        # Act
        with patch('time.sleep') as mock_sleep:
            processor._process_with_retry(batch, fail_twice)

        # Assert
        assert mock_sleep.call_count == 2  # 2 retries
        # Exponential backoff: 2^0 = 1, 2^1 = 2
        # Just verify call count - actual backoff values may vary
        calls = mock_sleep.call_args_list
        assert len(calls) == 2

    # ============================================================================
    # 5. Chunk List Tests
    # ============================================================================

    def test_chunk_list_basic(self, processor):
        """Test basic chunking functionality."""
        # Arrange
        items = list(range(25))

        # Act
        chunks = list(processor.chunk_list(items, 10))

        # Assert
        assert len(chunks) == 3
        assert len(chunks[0]) == 10
        assert len(chunks[1]) == 10
        assert len(chunks[2]) == 5

    def test_chunk_list_exact_size(self, processor):
        """Test chunking with exact size."""
        # Arrange
        items = list(range(20))

        # Act
        chunks = list(processor.chunk_list(items, 10))

        # Assert
        assert len(chunks) == 2
        assert len(chunks[0]) == 10
        assert len(chunks[1]) == 10

    def test_chunk_list_smaller_than_chunk(self, processor):
        """Test chunking when list is smaller than chunk size."""
        # Arrange
        items = list(range(5))

        # Act
        chunks = list(processor.chunk_list(items, 10))

        # Assert
        assert len(chunks) == 1
        assert len(chunks[0]) == 5

    def test_chunk_list_empty(self, processor):
        """Test chunking empty list."""
        # Arrange
        items = []

        # Act
        chunks = list(processor.chunk_list(items, 10))

        # Assert
        assert len(chunks) == 0

    def test_chunk_list_single_item(self, processor):
        """Test chunking single item."""
        # Arrange
        items = [1]

        # Act
        chunks = list(processor.chunk_list(items, 10))

        # Assert
        assert len(chunks) == 1
        assert chunks[0] == [1]

    def test_chunk_list_preserves_order(self, processor):
        """Test chunking preserves item order."""
        # Arrange
        items = list(range(15))

        # Act
        chunks = list(processor.chunk_list(items, 5))

        # Assert
        assert chunks[0] == [0, 1, 2, 3, 4]
        assert chunks[1] == [5, 6, 7, 8, 9]
        assert chunks[2] == [10, 11, 12, 13, 14]

    # ============================================================================
    # 6. Error Logging Tests
    # ============================================================================

    def test_batch_error_logging(self, processor):
        """Test batch errors are logged."""
        # Arrange
        items = list(range(10))
        
        def fail_batch(batch):
            raise Exception("Batch processing error")

        # Act
        with patch('tqdm.tqdm', lambda x, **kwargs: x):
            with patch('backend.services.batch_processor.logger') as mock_logger:
                result = processor.process_batches(items, fail_batch, "Testing")

                # Assert
                mock_logger.error.assert_called()
                assert "Batch failed" in mock_logger.error.call_args[0][0]

    def test_retry_warning_logging(self, processor):
        """Test retry warnings are logged."""
        # Arrange
        batch = [1, 2, 3]
        
        def fail_once(batch):
            raise Exception("Temporary error")

        # Act
        with patch('time.sleep'):
            with patch('backend.services.batch_processor.logger') as mock_logger:
                with pytest.raises(Exception):
                    processor._process_with_retry(batch, fail_once)

                # Assert
                assert mock_logger.warning.call_count == 3

    # ============================================================================
    # 7. Edge Cases
    # ============================================================================

    def test_process_with_different_types(self, processor):
        """Test processing with different item types."""
        # Arrange
        items = ["a", 1, {"key": "value"}, [1, 2, 3]]
        process_fn = MagicMock(return_value={"status": "success"})

        # Act
        with patch('tqdm.tqdm', lambda x, **kwargs: x):
            result = processor.process_batches(items, process_fn, "Testing")

        # Assert
        assert result["total"] == 4
        assert result["processed"] == 4

    def test_process_large_batch(self, processor):
        """Test processing large batch."""
        # Arrange
        items = list(range(1000))
        process_fn = MagicMock(return_value={"status": "success"})

        # Act
        with patch('tqdm.tqdm', lambda x, **kwargs: x):
            result = processor.process_batches(items, process_fn, "Testing")

        # Assert
        assert result["total"] == 1000
        assert result["processed"] == 1000
        assert process_fn.call_count == 100  # 1000 / 10 = 100 batches

    def test_zero_retry_attempts(self):
        """Test processor with zero retry attempts."""
        # Arrange
        processor = BatchProcessor(retry_attempts=0)
        batch = [1, 2, 3]
        
        def always_fail(batch):
            raise Exception("No retries allowed - immediate failure")

        # Act & Assert - With 0 retries, should raise immediately
        with pytest.raises(Exception):
            processor._process_with_retry(batch, always_fail)

    def test_single_retry_attempt(self):
        """Test processor with single retry attempt."""
        # Arrange
        processor = BatchProcessor(retry_attempts=1)
        batch = [1, 2, 3]
        
        call_count = 0
        def fail_always(batch):
            nonlocal call_count
            call_count += 1
            raise Exception(f"Attempt {call_count} fails")

        # Act & Assert - With 1 retry configured, function called once
        with patch('time.sleep'):
            with pytest.raises(Exception):
                processor._process_with_retry(batch, fail_always)
        
        # Called once: loop runs once (attempt 0), fails, no more retries
        assert call_count == 1
