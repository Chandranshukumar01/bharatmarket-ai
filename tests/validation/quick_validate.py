"""Quick validation script for SQLite blocking root cause.

Run this to prove/disprove that SQLite L3 cache is the bottleneck.

Usage:
    py -3.12 tests/validation/quick_validate.py
"""

import asyncio
import sys
import time
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))


def test_l3_bypass_available():
    """Verify L3 bypass toggle is implemented."""
    try:
        from backend.services.cache_manager import DISABLE_L3_CACHE
        print(f"✅ L3 Bypass Toggle: Available (current: {DISABLE_L3_CACHE})")
        return True
    except ImportError as e:
        print(f"❌ L3 Bypass Toggle: Not available - {e}")
        return False


def test_event_loop_monitor():
    """Verify event loop monitor is implemented."""
    try:
        from backend.utils.event_loop_monitor import EventLoopMonitor
        print("✅ Event Loop Monitor: Available")
        return True
    except ImportError as e:
        print(f"❌ Event Loop Monitor: Not available - {e}")
        return False


def test_thread_pool_monitor():
    """Verify thread pool monitor is implemented."""
    try:
        from backend.utils.thread_pool_monitor import ThreadPoolMonitor
        print("✅ Thread Pool Monitor: Available")
        return True
    except ImportError as e:
        print(f"❌ Thread Pool Monitor: Not available - {e}")
        return False


def test_load_test_harness():
    """Verify load test harness is implemented."""
    harness_path = Path(__file__).parent / "load_test_comparison.py"
    if harness_path.exists():
        print("✅ Load Test Harness: Available")
        return True
    else:
        print("❌ Load Test Harness: Not found")
        return False


async def test_event_loop_lag():
    """Quick event loop lag test."""
    print("\n🧪 Testing Event Loop Lag...")
    
    samples = []
    for _ in range(10):
        start = time.perf_counter()
        await asyncio.sleep(0)
        lag_ms = (time.perf_counter() - start) * 1000 - 0.1
        samples.append(max(0, lag_ms))
        await asyncio.sleep(0.1)
    
    avg_lag = sum(samples) / len(samples)
    max_lag = max(samples)
    
    print(f"   Average lag: {avg_lag:.2f}ms")
    print(f"   Max lag: {max_lag:.2f}ms")
    
    if max_lag > 50:
        print("   ⚠️  WARNING: Event loop lag detected (>50ms)")
        print("   → SQLite blocking likely present")
        return False
    else:
        print("   ✅ Event loop healthy (<50ms)")
        return True


def print_next_steps():
    """Print instructions for full validation."""
    print("\n" + "="*60)
    print("NEXT STEPS - Run Full Validation")
    print("="*60)
    
    print("\n📋 TEST A: L3 Cache Bypass (Proves SQLite is the issue)")
    print("   1. Start server WITH L3 cache:")
    print("      py -3.12 -m uvicorn backend.api.main:app --port 8000")
    print("   2. Make some requests, note response times")
    print("      curl http://localhost:8000/health/ready")
    print("   3. Stop server")
    print("")
    print("   4. Start server WITHOUT L3 cache:")
    print("      set DISABLE_L3_CACHE=1")
    print("      py -3.12 -m uvicorn backend.api.main:app --port 8000")
    print("   5. Make same requests, compare response times")
    print("      curl http://localhost:8000/health/ready")
    print("")
    print("   👉 If responses are much faster without L3 → SQLite is the root cause")
    
    print("\n📋 TEST B: Event Loop Lag Monitor")
    print("   1. Add monitor to main.py lifespan")
    print("   2. Watch logs for EVENT_LOOP_LAG warnings")
    print("   3. If lag >100ms → event loop is blocked")
    
    print("\n📋 TEST C: Load Test Comparison")
    print("   py -3.12 tests/validation/load_test_comparison.py --baseline -o baseline.json")
    print("   [Apply SQLite fix]")
    print("   py -3.12 tests/validation/load_test_comparison.py --after-fix -o fixed.json")
    print("   py -3.12 tests/validation/load_test_comparison.py --compare baseline.json fixed.json")
    
    print("\n" + "="*60)


def main():
    print("="*60)
    print("BharatMarket AI - Root Cause Validation")
    print("SQLite Blocking Detection Suite")
    print("="*60)
    
    # Check all components
    results = {
        "L3 Bypass": test_l3_bypass_available(),
        "Event Loop Monitor": test_event_loop_monitor(),
        "Thread Pool Monitor": test_thread_pool_monitor(),
        "Load Test Harness": test_load_test_harness(),
    }
    
    # Run async test
    loop_healthy = asyncio.run(test_event_loop_lag())
    results["Event Loop Health"] = loop_healthy
    
    # Summary
    print("\n" + "="*60)
    print("VALIDATION INFRASTRUCTURE STATUS")
    print("="*60)
    
    all_present = all(results.values())
    
    for component, status in results.items():
        symbol = "✅" if status else "❌"
        print(f"{symbol} {component}")
    
    print("\n" + "="*60)
    
    if all_present:
        print("🎯 All validation tools are ready!")
        print_next_steps()
    else:
        print("⚠️  Some validation tools are missing")
        print("   Run the full implementation to create missing files")
    
    return 0 if all_present else 1


if __name__ == "__main__":
    sys.exit(main())
