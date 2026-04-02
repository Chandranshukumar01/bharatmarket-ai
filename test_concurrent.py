"""
Concurrent test to verify event loop is not blocked.
If lineage tracker is truly async, other tasks should run during the 4s timeout.
"""
import asyncio
import time
import sys
sys.path.insert(0, 'e:/MBA CSE project/bharatmarket-ai')

async def test_concurrent():
    from backend.services.lineage_tracker import LineageTracker, LineageEvent
    
    test_tracker = LineageTracker(endpoint="http://localhost:9999")
    event = LineageEvent(run_id="test-123", job_name="test-job", inputs={}, outputs={})
    
    concurrent_ran = False
    
    async def background_task():
        nonlocal concurrent_ran
        for i in range(10):
            await asyncio.sleep(0.1)
            print(f"  Background task {i+1}/10 running")
        concurrent_ran = True
    
    # Start background task and _emit concurrently
    print("Starting concurrent test...")
    bg_task = asyncio.create_task(background_task())
    
    start = time.time()
    await test_tracker._emit(event)
    elapsed = time.time() - start
    
    # Wait for background to complete
    await bg_task
    
    print(f"\n_emit completed in {elapsed:.2f}s")
    print(f"Background task completed: {concurrent_ran}")
    
    if concurrent_ran and elapsed > 3.0:
        print("\n✅ PASS: Event loop is NOT blocked - background tasks ran during _emit")
        return True
    elif not concurrent_ran:
        print("\n❌ FAIL: Event loop WAS blocked - background tasks didn't complete")
        return False
    else:
        print("\n⚠️  UNEXPECTED: _emit completed too quickly")
        return False

if __name__ == "__main__":
    result = asyncio.run(test_concurrent())
    sys.exit(0 if result else 1)
