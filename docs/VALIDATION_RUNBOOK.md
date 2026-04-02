# 2026 Root Cause Validation Runbook

**Purpose:** Prove that SQLite blocking is the dominant cause of performance issues  
**Confidence Level Target:** Move from 95% suspicion to 99%+ proven  
**Estimated Time:** 30-60 minutes for complete validation cycle

---

## 📋 PREREQUISITES

1. **Environment Setup:**
   ```bash
   # Ensure Python 3.12.10 is active
   py -3.12 --version  # Should show 3.12.10
   
   # Install test dependencies
   pip install aiohttp  # For load test harness
   ```

2. **Baseline Application Running:**
   ```bash
   # Terminal 1: Start backend with ORIGINAL code (before fixes)
   git stash  # Stash the asyncio.to_thread() fixes temporarily
   py -3.12 -m uvicorn backend.api.main:app --host 0.0.0.0 --port 8000 --workers 1
   ```

---

## 🧪 TEST A: L3 Cache Bypass Toggle

**Purpose:** Prove SQLite L3 is the bottleneck by disabling it  
**Theory:** If system becomes smooth without L3, SQLite blocking is confirmed  
**Duration:** 5 minutes

### Step A1: Baseline Test (L3 Enabled)

```bash
# Terminal 2: Run with L3 cache enabled (default)
export DISABLE_L3_CACHE=0
curl http://localhost:8000/api/v1/cache/stats

# Observe: L3 cache should show hits/misses
# Expected: Some L3 activity visible
```

**Make 5-10 manual requests and note response times:**
```bash
# Terminal 2: Quick manual test
for i in {1..5}; do
  time curl -s http://localhost:8000/api/v1/health > /dev/null
done
```

**Record observations:**
- Response times: _____ms average
- "Feels" slow/inconsistent? (Y/N): _____

### Step A2: Bypass Test (L3 Disabled)

```bash
# Terminal 1: Stop server (Ctrl+C)
# Restart with L3 bypass
export DISABLE_L3_CACHE=1
py -3.12 -m uvicorn backend.api.main:app --host 0.0.0.0 --port 8000 --workers 1
```

```bash
# Terminal 2: Verify L3 is disabled
curl http://localhost:8000/api/v1/cache/stats
# Should see: "VALIDATION MODE: L3 cache DISABLED" in server logs

# Run same 5-10 manual requests
for i in {1..5}; do
  time curl -s http://localhost:8000/api/v1/health > /dev/null
done
```

**Record observations:**
- Response times: _____ms average
- "Feels" smooth/consistent? (Y/N): _____

### Step A3: Compare & Conclude

| Metric | With L3 | Without L3 | Improvement |
|--------|---------|------------|-------------|
| Avg Response | _____ms | _____ms | _____% |
| Consistency | _____ | _____ | _____ |
| "Feels Wrong" | _____ | _____ | _____ |

**Verdict:**
- ☐ If L3 bypass makes system smooth → **SQLite blocking CONFIRMED as root cause**
- ☐ If still laggy without L3 → **Other issues exist, investigate further**

---

## 🧪 TEST B: Event Loop Lag Monitor

**Purpose:** Measure actual event loop blocking in milliseconds  
**Theory:** High lag = event loop is blocked by sync operations  
**Duration:** 10 minutes

### Step B1: Enable Monitoring

Add to `backend/api/main.py` in the lifespan function:

```python
async def lifespan(app: FastAPI):
    # Start event loop monitoring
    from backend.utils.event_loop_monitor import start_global_monitor
    await start_global_monitor(warning_threshold_ms=50)
    
    # ... rest of startup code
```

### Step B2: Run with Monitoring (Baseline - No Fix)

```bash
# Terminal 1: Start with monitoring (stash fixes first if applied)
git stash
py -3.12 -m uvicorn backend.api.main:app --host 0.0.0.0 --port 8000 --workers 1

# Watch logs for EVENT_LOOP_LAG warnings
```

### Step B3: Generate Load & Observe

```bash
# Terminal 2: Generate concurrent load
py -3.12 tests/validation/load_test_comparison.py --baseline -c 50 -n 100

# Or manual concurrent requests:
for i in {1..20}; do
  curl -s http://localhost:8000/api/v1/health &
done
wait
```

**Expected in logs (baseline - no fix):**
```
WARNING: EVENT_LOOP_LAG: 150.2ms (threshold=50ms) - Event loop is blocked!
WARNING: EVENT_LOOP_LAG: 200.5ms (threshold=50ms) - Event loop is blocked!
WARNING: EVENT_LOOP_LAG: 95.1ms (threshold=50ms) - Event loop is blocked!
```

**Record max lag observed:** _____ms

### Step B4: Apply Fix & Re-Test

```bash
# Terminal 1: Stop server
git stash pop  # Apply the asyncio.to_thread() fixes
py -3.12 -m uvicorn backend.api.main:app --host 0.0.0.0 --port 8000 --workers 1
```

```bash
# Terminal 2: Same load test
py -3.12 tests/validation/load_test_comparison.py --after-fix -c 50 -n 100
```

**Expected in logs (with fix):**
```
# No EVENT_LOOP_LAG warnings, or much lower values:
DEBUG: EVENT_LOOP_LAG: 5.2ms
DEBUG: EVENT_LOOP_LAG: 3.1ms
```

**Record max lag observed:** _____ms

### Step B5: Compare & Conclude

| Metric | Baseline | With Fix | Improvement |
|--------|----------|----------|-------------|
| Max Loop Lag | _____ms | _____ms | _____% |
| Warnings | _____ | _____ | _____ |

**Verdict:**
- ☐ If lag drops from >100ms to <10ms → **Event loop blocking ELIMINATED**
- ☐ If lag still high → **Other blocking operations exist**

---

## 🧪 TEST C: Load Test Comparison

**Purpose:** Quantify performance improvement with metrics  
**Theory:** P95 latency should improve dramatically if SQLite was the bottleneck  
**Duration:** 15 minutes

### Step C1: Baseline Load Test (No Fix)

```bash
# Ensure baseline code is active (no asyncio.to_thread fixes)
git stash

# Terminal 1: Start server
py -3.12 -m uvicorn backend.api.main:app --host 0.0.0.0 --port 8000 --workers 1

# Terminal 2: Run baseline load test
py -3.12 tests/validation/load_test_comparison.py \
  --baseline \
  -c 50 \
  -n 500 \
  -o load_test_baseline.json

# Wait for completion (~2-3 minutes)
```

**Record key metrics from output:**
- P50: _____ms
- P95: _____ms
- Throughput: _____ req/sec
- Success rate: _____%

### Step C2: Apply Fix

```bash
# Terminal 1: Stop server
git stash pop  # Apply fixes

# Restart server
py -3.12 -m uvicorn backend.api.main:app --host 0.0.0.0 --port 8000 --workers 1
```

### Step C3: Post-Fix Load Test

```bash
# Terminal 2: Run post-fix load test
py -3.12 tests/validation/load_test_comparison.py \
  --after-fix \
  -c 50 \
  -n 500 \
  -o load_test_after_fix.json

# Wait for completion
```

**Record key metrics:**
- P50: _____ms
- P95: _____ms
- Throughput: _____ req/sec
- Success rate: _____%

### Step C4: Generate Comparison Report

```bash
py -3.12 tests/validation/load_test_comparison.py \
  --compare load_test_baseline.json load_test_after_fix.json
```

**Expected output if SQLite was the root cause:**
```
📊 LATENCY (ms)
--------------------------------------------------------------------------------
P50                 45.00           15.00              66.7%
P95                350.00           25.00              92.9%
P99                800.00           40.00              95.0%

🚀 THROUGHPUT
--------------------------------------------------------------------------------
Requests/sec        12.50          250.00            1900.0%

📋 VERDICT
================================================================================
✅ SIGNIFICANT IMPROVEMENT: P95 latency reduced by >50%
   Root cause (SQLite blocking) confirmed and fixed!
================================================================================
```

**Verdict:**
- ☐ If P95 improves by >50% → **SQLite blocking CONFIRMED as dominant bottleneck**
- ☐ If P95 improves by 20-50% → **Partial fix, other issues remain**
- ☐ If P95 improves by <20% → **SQLite not the primary issue**

---

## 🧪 TEST D: Thread Pool Saturation Check (Post-Fix)

**Purpose:** Ensure asyncio.to_thread() doesn't exhaust thread pool  
**Theory:** If pool saturates, we need to increase max_workers  
**Duration:** 5 minutes

### Step D1: Enable Thread Pool Monitoring

Add to `backend/api/main.py`:

```python
async def lifespan(app: FastAPI):
    # Start thread pool monitoring
    from backend.utils.thread_pool_monitor import ThreadPoolMonitor
    pool_monitor = ThreadPoolMonitor(warning_threshold=0.8)
    await pool_monitor.start()
    app.state.pool_monitor = pool_monitor
    
    # ... rest of startup
```

### Step D2: Monitor Under Load

```bash
# Terminal 1: Start with monitoring
py -3.12 -m uvicorn backend.api.main:app --host 0.0.0.0 --port 8000 --workers 1

# Watch for THREAD_POOL_WARNING or THREAD_POOL_CRITICAL
```

```bash
# Terminal 2: Generate heavy load
py -3.12 tests/validation/load_test_comparison.py -c 100 -n 1000
```

### Step D3: Evaluate

**Check logs for:**
```
WARNING: THREAD_POOL_WARNING: 8/10 threads active (80.0%)
ERROR: THREAD_POOL_CRITICAL: 10/10 threads active (100.0%) - Pool is near exhaustion!
```

**If saturation occurs:**
```python
# Add to main.py startup to increase thread pool:
import asyncio
from concurrent.futures import ThreadPoolExecutor

# Before creating FastAPI app:
loop = asyncio.get_event_loop()
loop.set_default_executor(ThreadPoolExecutor(max_workers=50))
```

---

## 📊 FINAL VERDICT MATRIX

| Test | Pass Criteria | Result | Root Cause Confirmed? |
|------|---------------|--------|----------------------|
| A: L3 Bypass | System smooth without L3 | ☐ | ☐ |
| B: Event Loop | Lag drops from >100ms to <10ms | ☐ | ☐ |
| C: Load Test | P95 improves by >50% | ☐ | ☐ |
| D: Thread Pool | No saturation warnings | ☐ | N/A |

**Overall Verdict:**
- ☐ **ALL TESTS PASS (A+B+C):** SQLite blocking is 99%+ confirmed as root cause
- ☐ **2/3 PASS:** SQLite is partial cause, investigate other issues
- ☐ **0-1 PASS:** SQLite is not the primary issue, different root cause

---

## 🚀 QUICK REFERENCE: One-Liner Commands

**Full Validation Cycle:**
```bash
# 1. Baseline test (5 min)
git stash
py -3.12 -m uvicorn backend.api.main:app --host 0.0.0.0 --port 8000 &
py -3.12 tests/validation/load_test_comparison.py --baseline -o baseline.json
kill %1

# 2. Apply fix
git stash pop

# 3. Post-fix test (5 min)
py -3.12 -m uvicorn backend.api.main:app --host 0.0.0.0 --port 8000 &
py -3.12 tests/validation/load_test_comparison.py --after-fix -o after_fix.json
kill %1

# 4. Compare
py -3.12 tests/validation/load_test_comparison.py --compare baseline.json after_fix.json
```

**Quick Event Loop Check:**
```bash
# Add to any async function:
import time
start = time.perf_counter()
await asyncio.sleep(0)
lag_ms = (time.perf_counter() - start) * 1000 - 0.1
print(f"Event loop lag: {lag_ms:.1f}ms")
```

**Quick L3 Bypass Test:**
```bash
# With L3:
time curl http://localhost:8000/api/v1/health

# Without L3:
DISABLE_L3_CACHE=1 py -3.12 -m uvicorn backend.api.main:app &
time curl http://localhost:8000/api/v1/health
```

---

## 📝 TROUBLESHOOTING

**Issue:** Test A shows no improvement with L3 disabled  
**→** SQLite blocking is NOT the issue. Check:
- Redis connection pool saturation
- Database query performance
- Other sync blocking operations

**Issue:** Test B shows high lag even after fix  
**→** Other blocking operations exist. Check:
- Other sqlite3 usage in codebase
- File I/O operations
- CPU-intensive operations in async path

**Issue:** Test C shows thread pool saturation  
**→** Increase max_workers or reduce to_thread() usage:
```python
loop.set_default_executor(ThreadPoolExecutor(max_workers=50))
```

**Issue:** Tests pass but production still slow  
**→** Infrastructure issues:
- Database connection pool size
- Network latency
- Container resource limits

---

## ✅ SIGN-OFF

**Validation Completed By:** _______________  
**Date:** _______________  
**Final Confidence Level:** _______________%  

**Root Cause Confirmed:** ☐ SQLite Blocking  ☐ Other (specify): _______________

**Fix Applied:** ☐ asyncio.to_thread()  ☐ aiosqlite migration  ☐ Other: _______________

**Performance Improvement:** _____% (P95 latency reduction)

---

*2026 Industrial Validation Standard - Prove it, don't guess it.*
