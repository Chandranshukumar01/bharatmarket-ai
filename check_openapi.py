import json
import urllib.request

url = "https://bharatmarket-ai.onrender.com/openapi.json"
try:
    response = urllib.request.urlopen(url)
    openapi = json.loads(response.read().decode())
    paths = openapi.get("paths", {})
    if "/api/v1/campaigns/generate/stream" in paths:
        print("ROUTE EXISTS!")
        print(json.dumps(paths["/api/v1/campaigns/generate/stream"], indent=2))
    else:
        print("ROUTE DOES NOT EXIST in openapi.json!")
        # Let's print related routes
        print("Similar routes:")
        for path in paths.keys():
            if "campaign" in path or "stream" in path:
                print(path)
except Exception as e:
    print(e)
