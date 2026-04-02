"""Trace import timing to find slow modules."""
import os
import sys
import time

os.environ["TEST_MODE"] = "true"
os.environ["OTEL_SDK_DISABLED"] = "true"

timings = []

def trace_import(name):
    start = time.time()
    try:
        __import__(name)
        duration = time.time() - start
        timings.append((name, duration))
        print(f"[{duration:.3f}s] {name}")
    except Exception as e:
        print(f"[ERROR] {name}: {e}")

print("Tracing imports...\n")

# Trace main app import step by step
trace_import("backend.api.main")

print("\n" + "="*50)
print("Slowest imports (>0.1s):")
for name, duration in sorted(timings, key=lambda x: -x[1]):
    if duration > 0.1:
        print(f"  {duration:.3f}s: {name}")
