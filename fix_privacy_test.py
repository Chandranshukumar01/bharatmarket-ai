import re

with open("tests/api/test_privacy_routes_quality.py", "r", encoding="utf-8") as f:
    content = f.read()

new_content = re.sub(
    r"(\s+)with patch\('backend\.api\.routes\.privacy\.consent_manager'\) as mock_manager:",
    r"\1with patch('backend.api.routes.privacy.get_consent_manager') as mock_get_manager:\n\1    mock_manager = MagicMock()\n\1    mock_get_manager.return_value = mock_manager",
    content,
)

with open("tests/api/test_privacy_routes_quality.py", "w", encoding="utf-8") as f:
    f.write(new_content)
