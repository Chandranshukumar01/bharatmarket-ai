import re

with open("tests/api/test_privacy_routes_quality.py", "r", encoding="utf-8") as f:
    content = f.read()

if "from backend.api.dependencies import get_current_user" not in content:
    content = content.replace(
        "client = TestClient(app)",
        "from backend.api.dependencies import get_current_user\nclient = TestClient(app)",
    )


def replacer(match):
    indent = match.group(1)
    user_id = match.group(2)
    # Return context manager using patch.dict
    return f'{indent}app.dependency_overrides[get_current_user] = lambda: "{user_id}"\n{indent}try:'


# We will use try...finally to clear overrides
# Wait, replacing with patch is better if we patch app.dependency_overrides directly
def replacer_patch(match):
    indent = match.group(1)
    user = match.group(2)
    return f'{indent}with patch.dict(app.dependency_overrides, {{get_current_user: lambda: "{user}"}}):'


content = re.sub(
    r"(\s+)with patch\('backend\.api\.routes\.privacy\.get_current_user', return_value=\"([^\"]+)\"\):",
    replacer_patch,
    content,
)

with open("tests/api/test_privacy_routes_quality.py", "w", encoding="utf-8") as f:
    f.write(content)
