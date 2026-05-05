"""Sustained Load Testing - 30 minute endurance test.

2026 P3 VALIDATION: Prove system survives real-world sustained load.
"""

import time
import random
import statistics
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor, as_completed
from fastapi.testclient import TestClient
import psutil
import requests

from apps.backend.api.main import app


class SustainedLoadTest:
    """30-minute sustained load test with monitoring."""
    
    def __init__(self, duration_minutes=30, users=50):
        self.duration = duration_minutes * 60  # seconds
        self.users = users
        self.client = TestClient(app)
        
        # Metrics tracking
        self.request_times = []
        self.error_count = 0
        self.success_count = 0
        self.status_codes = {}
        self.start_time = None
        self.process = psutil.Process()
        
    def make_request(self, user_id: int):
        """Make a single campaign generation request."""
        payload = {
            "city": random.choice(["jaipur", "mumbai", "delhi", "bangalore", "chennai"]),
            "business_type": "jewelry",
            "festival": "diwali_2024",
            "budget": random.randint(10000, 100000),
            "languages": ["hindi"],
            "channels": ["whatsapp"],
        }
        
        start = time.time()
        try:
            response = self.client.post(
                "/api/v1/campaigns/generate",
                headers={"x-api-key": "test_api_key_for_local_testing_12345"},
                json=payload,
                timeout=30
            )
            elapsed = (time.time() - start) * 1000
            
            self.request_times.append(elapsed)
            
            if response.status_code == 200:
                self.success_count += 1
            else:
                self.error_count += 1
            
            # Track status codes
            code = response.status_code
            self.status_codes[code] = self.status_codes.get(code, 0) + 1
            
            return {
                "user_id": user_id,
                "status": response.status_code,
                "elapsed_ms": elapsed,
            }
            
        except Exception as e:
            self.error_count += 1
            elapsed = (time.time() - start) * 1000
            return {
                "user_id": user_id,
                "status": "exception",
                "error": str(e),
                "elapsed_ms": elapsed,
            }
    
    def get_memory_usage(self):
        """Get current memory usage in MB."""
        return self.process.memory_info().rss / 1024 / 1024
    
    def run(self):
        """Run the sustained load test."""
        print("\n" + "="*70)
        print(f"🔥 SUSTAINED LOAD TEST: {self.users} users for {self.duration//60} minutes")
        print("="*70)
        
        self.start_time = time.time()
        initial_memory = self.get_memory_usage()
        
        print(f"\nInitial memory: {initial_memory:.1f} MB")
        print(f"Target: <1% error rate, p95 <5s, no memory leaks\n")
        
        # Progress tracking
        last_progress = 0
        checkpoint_interval = self.duration // 6  # 6 checkpoints
        
        with ThreadPoolExecutor(max_workers=self.users) as executor:
            futures = []
            
            # Submit initial batch
            for i in range(self.users):
                future = executor.submit(self._user_worker, i)
                futures.append(future)
            
            # Monitor progress
            while time.time() - self.start_time < self.duration:
                elapsed = time.time() - self.start_time
                progress = int((elapsed / self.duration) * 100)
                
                # Print checkpoint every ~5 minutes
                if progress - last_progress >= 15:
                    self._print_checkpoint(elapsed, initial_memory)
                    last_progress = progress
                
                time.sleep(1)
            
            # Collect remaining results
            print("\n⏳ Waiting for remaining requests to complete...")
            for future in as_completed(futures, timeout=60):
                pass
        
        # Final results
        return self._print_final_results(initial_memory)
    
    def _user_worker(self, user_id: int):
        """Worker that simulates one user making requests throughout the test."""
        while time.time() - self.start_time < self.duration:
            self.make_request(user_id)
            # Random wait between 1-5 seconds (simulates real user behavior)
            time.sleep(random.uniform(1, 5))
    
    def _print_checkpoint(self, elapsed: float, initial_memory: float):
        """Print progress checkpoint."""
        current_memory = self.get_memory_usage()
        memory_growth = current_memory - initial_memory
        
        total_requests = self.success_count + self.error_count
        error_rate = (self.error_count / max(total_requests, 1)) * 100
        
        # Calculate p95 from recent requests (last 100)
        recent_times = self.request_times[-100:] if len(self.request_times) > 100 else self.request_times
        p95 = statistics.quantiles(recent_times, n=20)[18] if len(recent_times) >= 20 else 0
        
        elapsed_min = elapsed / 60
        
        print(f"[{elapsed_min:5.1f}min] Requests: {total_requests} | "
              f"Success: {self.success_count} | Errors: {self.error_count} ({error_rate:.1f}%) | "
              f"p95: {p95:.0f}ms | Memory: +{memory_growth:.1f}MB")
    
    def _print_final_results(self, initial_memory: float):
        """Print final test results."""
        final_memory = self.get_memory_usage()
        memory_growth = final_memory - initial_memory
        total_time = time.time() - self.start_time
        
        total_requests = self.success_count + self.error_count
        error_rate = (self.error_count / max(total_requests, 1)) * 100
        
        # Calculate percentiles
        if self.request_times:
            self.request_times.sort()
            p50 = statistics.median(self.request_times)
            p95_idx = int(len(self.request_times) * 0.95)
            p95 = self.request_times[p95_idx] if p95_idx < len(self.request_times) else 0
            p99_idx = int(len(self.request_times) * 0.99)
            p99 = self.request_times[p99_idx] if p99_idx < len(self.request_times) else 0
            avg = statistics.mean(self.request_times)
        else:
            p50 = p95 = p99 = avg = 0
        
        rps = total_requests / total_time
        
        print("\n" + "="*70)
        print("📊 FINAL RESULTS")
        print("="*70)
        print(f"\nDuration:        {total_time/60:.1f} minutes")
        print(f"Total Requests:  {total_requests}")
        print(f"Success:         {self.success_count}")
        print(f"Errors:          {self.error_count}")
        print(f"Error Rate:      {error_rate:.2f}%")
        print(f"RPS:             {rps:.1f}")
        print(f"\nLatency:")
        print(f"  Average:       {avg:.0f}ms")
        print(f"  p50:           {p50:.0f}ms")
        print(f"  p95:           {p95:.0f}ms")
        print(f"  p99:           {p99:.0f}ms")
        print(f"\nMemory:")
        print(f"  Initial:       {initial_memory:.1f} MB")
        print(f"  Final:         {final_memory:.1f} MB")
        print(f"  Growth:        {memory_growth:.1f} MB")
        print(f"\nStatus Code Distribution:")
        for code, count in sorted(self.status_codes.items()):
            pct = (count / max(total_requests, 1)) * 100
            print(f"  {code}: {count} ({pct:.1f}%)")
        
        # PASS/FAIL criteria
        print("\n" + "="*70)
        print("🎯 PASS/FAIL CRITERIA")
        print("="*70)
        
        checks = []
        
        # Check 1: Error rate < 1%
        error_check = error_rate < 1.0
        checks.append(("Error rate < 1%", error_check, f"{error_rate:.2f}%"))
        
        # Check 2: p95 < 5 seconds
        p95_check = p95 < 5000
        checks.append(("p95 < 5s", p95_check, f"{p95:.0f}ms"))
        
        # Check 3: Memory growth < 200MB
        memory_check = memory_growth < 200
        checks.append(("Memory growth < 200MB", memory_check, f"{memory_growth:.1f}MB"))
        
        # Check 4: No unexpected 500s
        server_errors = self.status_codes.get(500, 0) + self.status_codes.get(502, 0) + self.status_codes.get(503, 0)
        server_error_check = server_errors < (total_requests * 0.01)
        checks.append(("Server errors < 1%", server_error_check, f"{server_errors} errors"))
        
        all_passed = True
        for name, passed, value in checks:
            status = "✅ PASS" if passed else "❌ FAIL"
            print(f"{status} - {name}: {value}")
            if not passed:
                all_passed = False
        
        print("\n" + "="*70)
        if all_passed:
            print("🎉 ALL CHECKS PASSED - SYSTEM SURVIVES SUSTAINED LOAD")
        else:
            print("⚠️  SOME CHECKS FAILED - REVIEW BEFORE PRODUCTION")
        print("="*70)
        
        return all_passed


def run_sustained_test():
    """Run the 30-minute sustained load test."""
    # WARNING: This test takes 30 minutes!
    print("\n" + "!"*70)
    print("WARNING: This test will run for 30 minutes")
    print("Press Ctrl+C to cancel")
    print("!"*70)
    
    try:
        test = SustainedLoadTest(duration_minutes=30, users=50)
        passed = test.run()
        return passed
    except KeyboardInterrupt:
        print("\n\n⚠️  Test cancelled by user")
        return False


if __name__ == "__main__":
    run_sustained_test()
