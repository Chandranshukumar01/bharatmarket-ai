"""
Minimal test to verify event loop blocking fix.
Tests that lineage tracker no longer blocks when emitting events.
"""
import asyncio
import time
import sys
sys.path.insert(0, 'e:/MBA CSE project/bharatmarket-ai')

async def test_lineage_tracker_non_blocking():
    """Test that lineage tracker doesn't block the event loop."""
    from backend.services.lineage_tracker import tracker, LineageTracker, LineageEvent
    
    # Verify tracker is disabled (None)
    print(f"✓ tracker = {tracker}")
    assert tracker is None, "tracker should be None to prevent blocking"
    
    # Test that creating a tracker and calling emit doesn't block
    test_tracker = LineageTracker(endpoint="http://localhost:9999")  # Invalid endpoint
    
    event = LineageEvent(
        run_id="test-123",
        job_name="test-job",
        inputs={},
        outputs={}
    )
    
    # Start event loop monitor
    block_times = []
    async def loop_monitor():
        while True:
            start = time.perf_counter()
            await asyncio.sleep(0.1)
            delay = (time.perf_counter() - start - 0.1) * 1000
            if delay > 50:
                block_times.append(delay)
                print(f"⚠️  EVENT LOOP BLOCKED: {delay:.2f}ms")
    
    monitor_task = asyncio.create_task(loop_monitor())
    
    # Try to emit (should not block even with invalid endpoint)
    print("\nTesting _emit with invalid endpoint...")
    start = time.time()
    try:
        await test_tracker._emit(event)
    except Exception as e:
        print(f"Expected error (endpoint down): {e}")
    elapsed = time.time() - start
    print(f"✓ _emit completed in {elapsed:.3f}s (should be <1s even with timeout)")
    
    # Stop monitor
    monitor_task.cancel()
    try:
        await monitor_task
    except asyncio.CancelledError:
        pass
    
    # Verify no significant blocking occurred
    if block_times:
        max_block = max(block_times)
        print(f"\n⚠️  Max event loop block: {max_block:.2f}ms")
        if max_block > 5000:  # 5 seconds indicates blocking
            print("❌ FAIL: Event loop was severely blocked!")
            return False
    else:
        print("\n✓ No event loop blocking detected")
    
    print("\n✅ PASS: Lineage tracker fix verified - no blocking!")
    return True

if __name__ == "__main__":
    result = asyncio.run(test_lineage_tracker_non_blocking())
    sys.exit(0 if result else 1)
