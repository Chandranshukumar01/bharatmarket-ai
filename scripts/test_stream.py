import asyncio
import json
import httpx
import os
import sys

async def test_streaming_campaign():
    url = "http://127.0.0.1:8000/api/v1/campaigns/generate/stream"
    payload = {
        "city": "jaipur",
        "business_type": "jewelry",
        "festival": "diwali",
        "budget": 50000,
        "languages": ["hindi", "english"],
        "user_id": "test_user_123"
    }
    
    # Use API Key for bypass
    headers = {
        "Content-Type": "application/json",
        "X-API-Key": "test_api_key_123"
    }
    
    print(f"Connecting to {url}...", flush=True)
    
    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            print("Sending request...", flush=True)
            async with client.stream("POST", url, json=payload, headers=headers) as response:
                print(f"Status received: {response.status_code}", flush=True)
                if response.status_code != 200:
                    print(f"Error content: {await response.aread()}", flush=True)
                    return

                print("Starting to iterate over lines...", flush=True)
                async for line in response.aiter_lines():
                    if not line:
                        continue
                    
                    if line.startswith("data: "):
                        data_str = line[6:].strip()
                        if data_str == "null":
                            print("\n[DONE]", flush=True)
                            continue
                        
                        try:
                            data = json.loads(data_str)
                            status = data.get("status")
                            msg = data.get("message", "")
                            lang = data.get("language", "")
                            
                            if lang:
                                print(f"\n[EVENT] Language: {lang}", flush=True)
                                print(f"  Result sample: {str(data.get('templates', {}))[:100]}...", flush=True)
                            else:
                                print(f"[STATUS] {status}: {msg}", flush=True)
                                
                        except json.JSONDecodeError:
                            print(f"[RAW] {line}", flush=True)
                    elif line.startswith("event: "):
                        print(f"\n[TYPE] {line[7:].strip()}", flush=True)
                    else:
                        print(f"[DEBUG] {line}", flush=True)

    except Exception as e:
        print(f"Failed with exception: {e}", flush=True)

if __name__ == "__main__":
    asyncio.run(test_streaming_campaign())
