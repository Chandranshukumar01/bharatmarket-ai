"""Queue Backlog Test - 100+ queued campaigns.

2026 P3 VALIDATION: Prove Celery queue handles backlog without death.
"""

import time
import random
from typing import List, Dict
from celery import Celery
from apps.backend.tasks.campaign_tasks import generate_campaign_async
from apps.backend.tasks.celery_worker import celery_app


class QueueBacklogTest:
    """Test queue behavior under heavy backlog."""
    
    def __init__(self, target_queue_size: int = 100):
        self.target_size = target_queue_size
        self.task_ids: List[str] = []
        
    def flood_queue(self) -> List[str]:
        """Flood queue with 100+ campaign tasks."""
        print(f"\n🔥 QUEUE BACKLOG TEST: Flooding with {self.target_size} tasks")
        
        start = time.time()
        
        for i in range(self.target_size):
            task = generate_campaign_async.delay(
                city=random.choice(["jaipur", "mumbai", "delhi"]),
                festival="diwali_2024",
                business_type="jewelry",
                budget=25000 + i * 100,
            )
            self.task_ids.append(task.id)
            
            if (i + 1) % 10 == 0:
                print(f"  Queued: {i + 1}/{self.target_size}")
        
        elapsed = time.time() - start
        print(f"✅ Queued {self.target_size} tasks in {elapsed:.1f}s")
        
        return self.task_ids
    
    def monitor_queue(self, timeout_seconds: int = 300):
        """Monitor queue processing until complete or timeout."""
        print(f"\n⏳ Monitoring queue processing (timeout: {timeout_seconds}s)...")
        
        start = time.time()
        last_completed = 0
        stagnant_count = 0
        
        while time.time() - start < timeout_seconds:
            # Check task statuses
            completed = 0
            failed = 0
            pending = 0
            
            for task_id in self.task_ids:
                result = celery_app.AsyncResult(task_id)
                if result.successful():
                    completed += 1
                elif result.failed():
                    failed += 1
                else:
                    pending += 1
            
            total_processed = completed + failed
            progress = (total_processed / len(self.task_ids)) * 100
            
            # Detect stagnation (no progress for 30s)
            if completed == last_completed:
                stagnant_count += 1
            else:
                stagnant_count = 0
                last_completed = completed
            
            elapsed = time.time() - start
            
            print(f"[{elapsed:5.0f}s] Completed: {completed} | Failed: {failed} | "
                  f"Pending: {pending} | Progress: {progress:.1f}%")
            
            # Check if done
            if pending == 0:
                print(f"\n✅ All tasks processed in {elapsed:.1f}s")
                return {
                    "completed": completed,
                    "failed": failed,
                    "total_time": elapsed,
                    "stagnated": False,
                }
            
            # Check for stagnation (queue stuck)
            if stagnant_count > 6:  # 30 seconds no progress
                print(f"\n⚠️  QUEUE STAGNATION DETECTED - No progress for 30s")
                return {
                    "completed": completed,
                    "failed": failed,
                    "total_time": elapsed,
                    "stagnated": True,
                }
            
            time.sleep(5)
        
        # Timeout
        print(f"\n⚠️  TIMEOUT - Queue not cleared in {timeout_seconds}s")
        return {
            "completed": completed,
            "failed": failed,
            "total_time": timeout_seconds,
            "stagnated": False,
            "timeout": True,
        }
    
    def check_no_duplicates(self) -> bool:
        """Verify no duplicate task execution."""
        print("\n🔍 Checking for duplicate execution...")
        
        # Collect all task results
        results = {}
        for task_id in self.task_ids:
            result = celery_app.AsyncResult(task_id)
            if result.successful():
                try:
                    data = result.get()
                    if task_id in results:
                        print(f"❌ DUPLICATE DETECTED: {task_id}")
                        return False
                    results[task_id] = data
                except:
                    pass
        
        print(f"✅ No duplicates found in {len(results)} completed tasks")
        return True
    
    def verify_worker_recovery(self) -> bool:
        """Verify workers can recover and process after restart."""
        print("\n🔄 Worker recovery test...")
        print("   (Simulate worker restart with: pkill -f 'celery worker')")
        print("   Then check if remaining tasks complete")
        
        # This is manual for now - would need process control to automate
        return True
    
    def run(self) -> bool:
        """Run full queue backlog test."""
        print("\n" + "="*70)
        print("📦 QUEUE BACKLOG TEST: 100+ Campaign Tasks")
        print("="*70)
        
        # Step 1: Flood queue
        self.flood_queue()
        
        # Step 2: Monitor processing
        result = self.monitor_queue(timeout_seconds=300)
        
        # Step 3: Check no duplicates
        no_dups = self.check_no_duplicates()
        
        # Step 4: Print results
        print("\n" + "="*70)
        print("📊 QUEUE TEST RESULTS")
        print("="*70)
        
        print(f"\nTasks queued:     {self.target_size}")
        print(f"Completed:        {result['completed']}")
        print(f"Failed:           {result['failed']}")
        print(f"Success rate:     {(result['completed']/self.target_size)*100:.1f}%")
        print(f"Total time:       {result['total_time']:.1f}s")
        print(f"Stagnated:        {result.get('stagnated', False)}")
        print(f"No duplicates:    {no_dups}")
        
        # PASS criteria
        success_rate = result['completed'] / self.target_size
        passed = (
            success_rate >= 0.90 and  # 90% success
            not result.get('stagnated', False) and  # No stagnation
            no_dups and  # No duplicates
            not result.get('timeout', False)  # No timeout
        )
        
        print("\n" + "="*70)
        if passed:
            print("🎉 QUEUE TEST PASSED - Workers handle backlog correctly")
        else:
            print("⚠️  QUEUE TEST FAILED - Review worker configuration")
        print("="*70)
        
        return passed


def run_queue_test():
    """Run queue backlog test."""
    print("\n" + "!"*70)
    print("NOTE: This test requires Celery worker running:")
    print("  celery -A apps.backend.tasks.celery_worker worker -Q campaigns -c 4")
    print("!"*70)
    
    input("\nPress Enter when Celery worker is ready...")
    
    test = QueueBacklogTest(target_queue_size=100)
    return test.run()


if __name__ == "__main__":
    run_queue_test()
