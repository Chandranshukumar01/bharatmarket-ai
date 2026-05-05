import json
import time
import urllib.request

print("Polling Locust stats...")
for _ in range(5):
    try:
        res = urllib.request.urlopen("http://localhost:8089/stats/requests")
        data = json.loads(res.read())
        print(
            f"Users: {data.get('user_count')}, RPS: {data.get('total_rps')}, Failures: {data.get('fail_ratio', 0)*100:.2f}%, p95: {data.get('current_response_time_percentile_95', 'N/A')} ms",
            flush=True,
        )
    except Exception as e:
        print(e, flush=True)
    time.sleep(15)
