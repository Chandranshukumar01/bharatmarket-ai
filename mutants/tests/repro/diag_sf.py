import asyncio
import time
import sys
import os

# Add the project root to sys.path
sys.path.append(os.getcwd())

from backend.utils.async_singleflight import AsyncSingleflight

async def test_concurrency():
    sf = AsyncSingleflight()
    count = 0

    async def slow_work():
        nonlocal count
        count += 1
        print(f"  [slow_work] execution start, current count={count}")
        await asyncio.sleep(0.1)
        print(f"  [slow_work] execution end")
        return count

    print("Starting 10 concurrent requests...")
    tasks = [asyncio.create_task(sf.do("test_key", slow_work)) for _ in range(10)]
    
    # Wait for tasks to reach the lock (yield)
    await asyncio.sleep(0.01)
    
    results = await asyncio.gather(*tasks)
    
    print(f"Results: {results}")
    print(f"Final Count: {count}")
    
    if count == 1:
        print("SUCCESS: Deduplication worked!")
    else:
        print(f"FAILURE: Deduplication FAILED with count={count}")

if __name__ == "__main__":
    asyncio.run(test_concurrency())
