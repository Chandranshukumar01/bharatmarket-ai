# Test Architecture Lock - Rule 1: Structure Check
# Fails if root-level test files exist

$rootTests = Get-ChildItem -Path . -Filter "test_*.py" -File 2>$null
$forbiddenPatterns = @(
    "test_*_coverage.py",
    "test_*_extended.py", 
    "test_*_boundary.py"
)

$errors = @()

# Check root-level tests
if ($rootTests) {
    $errors += "❌ Root-level tests found:"
    $rootTests | ForEach-Object { $errors += "   - $($_.Name)" }
}

# Check forbidden patterns
foreach ($pattern in $forbiddenPatterns) {
    $matches = Get-ChildItem -Path tests -Recurse -Filter $pattern -File 2>$null
    if ($matches) {
        $errors += "❌ Forbidden pattern '$pattern' found:"
        $matches | ForEach-Object { $errors += "   - $($_.FullName)" }
    }
}

if ($errors) {
    Write-Host "TEST ARCHITECTURE VIOLATIONS:" -ForegroundColor Red
    $errors | ForEach-Object { Write-Host $_ }
    exit 1
}

Write-Host "✅ Test structure valid" -ForegroundColor Green
exit 0
