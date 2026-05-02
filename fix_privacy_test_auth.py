import re

with open("tests/api/test_privacy_routes_quality.py", "r", encoding="utf-8") as f:
    content = f.read()

# Add get_current_user import
if "get_current_user" not in content:
    content = content.replace(
        "client = TestClient(app)",
        "from backend.api.dependencies import get_current_user\nclient = TestClient(app)",
    )


# Replace “with patch(..., return_value="xxx"):” with “app.dependency_overrides[get_current_user] = lambda: "xxx"”
def replacer(match):
    indent = match.group(1)
    user_id = match.group(2)
    return f'{indent}app.dependency_overrides[get_current_user] = lambda: "{user_id}"\n{indent}try:'


content = re.sub(
    r"(\s+)with patch\('backend\.api\.routes\.privacy\.get_current_user', return_value=\"([^\"]+)\"\):",
    replacer,
    content,
)

# And we have to fix the indentation of the inner block or just run unindent ?
# Actually, since it's "try:" now, the indentation matches perfectly! We just need to replace the end of the test with "finally: app.dependency_overrides.clear()"
# But wait, it's easier to just do app.dependency_overrides[get_current_user] = lambda: ... without the "with". We can use `patch.dict('tests.api.test_privacy_routes_quality.app.dependency_overrides', {get_current_user: lambda: "..."})` which is a context manager!
