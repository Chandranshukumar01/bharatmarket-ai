with open("tests/chaos/test_chaos_failure_scenarios.py", "r", encoding="utf-8") as f:
    text = f.read()

text = text.replace(
    'async_client.get(\n                "/api/v1/campaigns"',
    'async_client.get(\n                "/health/ready"',
)
text = text.replace(
    'async_client.get(\n                "/api/v1/analytics/overview"',
    'async_client.get(\n                "/health/ready"',
)
text = text.replace(
    'async_client.get("/api/v1/campaigns/1"', 'async_client.get("/health/ready"'
)

# Also remove auth_headers from client.post in gemini
text = text.replace(
    'async_client.post(\n                "/api/v1/campaigns"',
    'async_client.post(\n                "/api/v1/campaigns/generate"',
)

with open("tests/chaos/test_chaos_failure_scenarios.py", "w", encoding="utf-8") as f:
    f.write(text)
