import asyncio
import httpx
import time
import statistics

async def make_request(client, url):
    start = time.time()
    try:
        resp = await client.get(url)
        duration = (time.time() - start) * 1000
        return resp.status_code, duration
    except Exception as e:
        return 500, (time.time() - start) * 1000

async def run_stress_test(url, concurrency, total_requests):
    async with httpx.AsyncClient(timeout=10.0) as client:
        tasks = []
        # Distribute requests
        for _ in range(total_requests):
            tasks.append(make_request(client, url))
        
        # Limit concurrency
        semaphore = asyncio.Semaphore(concurrency)
        async def sem_task(task):
            async with semaphore:
                return await task
        
        start_time = time.time()
        results = await asyncio.gather(*(sem_task(t) for task in tasks for t in [task]))
        total_duration = time.time() - start_time
        
        status_codes = [r[0] for r in results]
        latencies = [r[1] for r in results]
        
        print(f"\nSTRESS TEST RESULTS: {url}")
        print(f"Total Requests: {total_requests}")
        print(f"Concurrency: {concurrency}")
        print(f"Total Time: {total_duration:.2f}s")
        print(f"RPS: {total_requests / total_duration:.2f}")
        print(f"Successful (200): {status_codes.count(200)}")
        print(f"Errors: {len(status_codes) - status_codes.count(200)}")
        print(f"Min Latency: {min(latencies):.2f}ms")
        print(f"Max Latency: {max(latencies):.2f}ms")
        print(f"Avg Latency: {statistics.mean(latencies):.2f}ms")
        print(f"P95 Latency: {statistics.quantiles(latencies, n=20)[18]:.2f}ms")

if __name__ == "__main__":
    URL = "http://localhost:8000/health/live"
    asyncio.run(run_stress_test(URL, concurrency=20, total_requests=1000))
