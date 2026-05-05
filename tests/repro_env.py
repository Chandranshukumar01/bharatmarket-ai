import pytest
import anyio
import asyncio
import time
from apps.backend.utils.async_singleflight import AsyncSingleflight

@pytest.mark.anyio
async def test_repro_dedup_hardened():
    # Use 50ms grace window for the test to ensure stability in mocked environments
    sf = AsyncSingleflight(grace_seconds=0.05)
    count = 0
    
    async def slow_work():
        nonlocal count
        count += 1
        # Use anyio.sleep(0) to simulate a real checkpoint
        await anyio.sleep(0.01)
        return count
    
    print("\n[DEDUP] Starting concurrent burst test...")
    # Standard gather - tasks are logically concurrent
    results = await asyncio.gather(
        sf.do("repro", slow_work),
        sf.do("repro", slow_work),
        sf.do("repro", slow_work),
    )
    
    print(f"[DEDUP] Execution count: {count}")
    print(f"[DEDUP] Results: {results}")
    
    # In a hardened system, even if T1 finishes before T2 starts its 'do' call
    # the grace window should capture it.
    assert count == 1
    assert all(r == 1 for r in results)

@pytest.mark.anyio
async def test_repro_sequential_hardened():
    # Grace window is 50ms. 
    # Sequential calls should be INDEPENDENT if they are outside the window.
    sf = AsyncSingleflight(grace_seconds=0.01) # 10ms
    count = 0
    
    async def work():
        nonlocal count
        count += 1
        return count
    
    # Call 1
    r1 = await sf.do("seq", work)
    # Wait longer than grace window (20ms > 10ms)
    await anyio.sleep(0.02)
    # Call 2
    r2 = await sf.do("seq", work)
    
    print(f"\n[SEQ] R1: {r1}, R2: {r2}, Count: {count}")
    assert r1 == 1
    assert r2 == 2
    assert count == 2

@pytest.mark.anyio
async def test_repro_timeout_hardened():
    sf = AsyncSingleflight()
    async def slow():
        await anyio.sleep(10)
        return "never"
    
    print("\n[TIMEOUT] Starting timeout test...")
    with pytest.raises(TimeoutError):
        await sf.do_with_timeout("slow", slow, timeout_seconds=0.01)
    print("[TIMEOUT] Successfully caught Normalized TimeoutError")
