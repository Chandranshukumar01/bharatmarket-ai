import pytest
import anyio
import asyncio
from backend.services.batch_processor import BatchProcessor

@pytest.mark.anyio
async def test_process_batches_async_success():
    """Verify that batches are processed correctly with an async function."""
    processor = BatchProcessor(batch_size=2, max_workers=2)
    items = [1, 2, 3, 4, 5]
    
    async def process_fn(batch):
        await anyio.sleep(0.01)
        return {"processed": len(batch)}
    
    results = await processor.process_batches_async(items, process_fn)
    
    assert results["total"] == 5
    assert results["processed"] == 5
    assert results["failed"] == 0
    assert len(results["errors"]) == 0

@pytest.mark.anyio
async def test_process_batches_async_with_sync_fn():
    """Verify that sync functions are offloaded to threads and processed."""
    processor = BatchProcessor(batch_size=2, max_workers=2)
    items = [1, 2, 3, 4]
    
    def sync_process_fn(batch):
        # This would block the loop if not offloaded
        import time
        time.sleep(0.01)
        return len(batch)
    
    results = await processor.process_batches_async(items, sync_process_fn)
    
    assert results["processed"] == 4
    assert results["failed"] == 0

@pytest.mark.anyio
async def test_process_batches_async_concurrency_limit():
    """Verify that no more than max_workers are active simultaneously."""
    max_workers = 2
    processor = BatchProcessor(batch_size=1, max_workers=max_workers)
    items = [1, 2, 3, 4]
    
    active_workers = 0
    max_observed_workers = 0
    lock = anyio.Lock()
    
    async def process_fn(batch):
        nonlocal active_workers, max_observed_workers
        async with lock:
            active_workers += 1
            max_observed_workers = max(max_observed_workers, active_workers)
        
        await anyio.sleep(0.05)
        
        async with lock:
            active_workers -= 1
        return "ok"
    
    await processor.process_batches_async(items, process_fn)
    
    assert max_observed_workers == max_workers

@pytest.mark.anyio
async def test_process_batches_async_retry_logic():
    """Verify that failed batches are retried with exponential backoff."""
    processor = BatchProcessor(batch_size=1, max_workers=1, retry_attempts=2)
    items = [1]
    attempts = 0
    
    async def failing_fn(batch):
        nonlocal attempts
        attempts += 1
        if attempts < 2:
            raise ValueError("First attempt fails")
        return "success"
    
    results = await processor.process_batches_async(items, failing_fn)
    
    assert results["processed"] == 1
    assert attempts == 2

@pytest.mark.anyio
async def test_process_batches_async_failure_collection():
    """Verify that persistent failures are collected in the results."""
    processor = BatchProcessor(batch_size=1, max_workers=1, retry_attempts=1)
    items = [1, 2]
    
    async def total_failure(batch):
        raise RuntimeError("Total fail")
    
    results = await processor.process_batches_async(items, total_failure)
    
    assert results["total"] == 2
    assert results["processed"] == 0
    assert results["failed"] == 2
    assert len(results["errors"]) == 2
    assert "Total fail" in results["errors"][0]
