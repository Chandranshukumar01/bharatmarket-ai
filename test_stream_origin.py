import json
import urllib.request

url = "https://bharatmarket-ai.onrender.com/api/v1/campaigns/generate/stream"
data = {
    "business_type": "jewelry",
    "city": "mumbai",
    "languages": ["hindi"],
    "festival": "diwali",
    "budget": 5000,
    "tone": "balanced",
    "optimize_revenue": True,
}
headers = {
    "Content-Type": "application/json",
    "Authorization": "Bearer eyJhbGciOi...",
    "x-auth-token": "Bearer eyJhbGciOi...",
    "Origin": "https://bharatmarket-ai.vercel.app",
    "Referer": "https://bharatmarket-ai.vercel.app/",
}
req = urllib.request.Request(url, data=json.dumps(data).encode(), headers=headers)
try:
    response = urllib.request.urlopen(req)
    print(response.read().decode())
except urllib.error.HTTPError as e:
    print(f"HTTPError: {e.code}")
    print(e.read().decode())
except Exception as e:
    print(e)
