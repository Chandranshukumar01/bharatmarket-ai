import urllib.request

url = "https://bharatmarket-ai.onrender.com/api/v1/campaigns/generate/stream"
headers = {
    "Access-Control-Request-Method": "POST",
    "Access-Control-Request-Headers": "content-type, authorization, x-auth-token",
    "Origin": "https://bharatmarket-ai.vercel.app",
}
req = urllib.request.Request(url, method="OPTIONS", headers=headers)
try:
    response = urllib.request.urlopen(req)
    print("SUCCESS OPTIONS")
    print("Status:", response.status)
    print(response.info())
except urllib.error.HTTPError as e:
    print(f"HTTPError: {e.code}")
    print(e.info())
except Exception as e:
    print(e)
