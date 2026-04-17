# Test Intelligence Dashboard - Quality Audit
# Detects: drift, dead tests, duplication, missing assertions

param(
    [string]$OutputPath = "test_audit_report.json",
    [switch]$FailOnIssues
)

$issues = @()
$metrics = @{}

Write-Host "`n🔍 TEST QUALITY AUDIT`n" -ForegroundColor Cyan

# 1. Dead Test Detector (collected vs defined)
Write-Host "1. Checking for dead/uncollected tests..." -ForegroundColor Yellow
$definedTests = (Select-String -Path "tests" -Pattern "^\s*(async\s+)?def\s+test_" -Recurse).Count
$collectedRaw = pytest --collect-only -q 2>$null | Select-String -Pattern "test session starts" -Context 0,1
$collectedTests = if ($collectedRaw) { [int]($collectedRaw -split '\s+')[0] } else { 0 }

$metrics['defined_tests'] = $definedTests
$metrics['collected_tests'] = $collectedTests
$metrics['dead_tests'] = $definedTests - $collectedTests

if ($metrics['dead_tests'] -gt 0) {
    $issues += "⚠️  $($metrics['dead_tests']) dead/uncollected tests detected"
}
Write-Host "   Defined: $definedTests | Collected: $collectedTests | Dead: $($metrics['dead_tests'])" -ForegroundColor $(if($metrics['dead_tests'] -gt 0){'Red'}else{'Green'})

# 2. No Assertion Detector
Write-Host "`n2. Checking for tests without assertions..." -ForegroundColor Yellow
$filesWithoutAssert = @()
Get-ChildItem -Path tests -Filter "test_*.py" -Recurse | ForEach-Object {
    $content = Get-Content $_.FullName -Raw
    if ($content -match "def test_" -and -not ($content -match "assert\s+\w")) {
        $filesWithoutAssert += $_.Name
    }
}
$metrics['files_without_assert'] = $filesWithoutAssert.Count
if ($filesWithoutAssert) {
    $issues += "❌ $($filesWithoutAssert.Count) test files without assertions: $($filesWithoutAssert -join ', ')"
    Write-Host "   Found: $($filesWithoutAssert -join ', ')" -ForegroundColor Red
} else {
    Write-Host "   ✅ All test files have assertions" -ForegroundColor Green
}

# 3. Duplicate Test Detection (name-based)
Write-Host "`n3. Checking for duplicate test names..." -ForegroundColor Yellow
$testNames = Select-String -Path tests -Pattern "def\s+(test_\w+)" -Recurse | ForEach-Object { $_.Matches.Groups[1].Value }
$duplicates = $testNames | Group-Object | Where-Object { $_.Count -gt 1 }
$metrics['duplicate_names'] = $duplicates.Count
if ($duplicates) {
    $issues += "⚠️  $($duplicates.Count) duplicate test names found"
    $duplicates | ForEach-Object { Write-Host "   - $($_.Name) ($($_.Count)x)" -ForegroundColor Red }
} else {
    Write-Host "   ✅ No duplicate test names" -ForegroundColor Green
}

# 4. Coverage Drift Check (per-module)
Write-Host "`n4. Checking coverage per critical module..." -ForegroundColor Yellow
try {
    $covOutput = pytest --cov=backend --cov-report=term-missing -q 2>&1 | Out-String
    $moduleLines = $covOutput -split "\n" | Select-String -Pattern "backend\/(services|domain|api)"
    
    $lowCoverageModules = @()
    foreach ($line in $moduleLines) {
        if ($line -match "(\d+)%") {
            $pct = [int]$Matches[1]
            if ($pct -lt 70 -and $line -match "backend/(services|domain|api)/") {
                $lowCoverageModules += "$($line.ToString().Trim())"
            }
        }
    }
    
    $metrics['low_coverage_modules'] = $lowCoverageModules.Count
    if ($lowCoverageModules) {
        $issues += "⚠️  $($lowCoverageModules.Count) critical modules with <70% coverage"
        $lowCoverageModules | Select-Object -First 3 | ForEach-Object { Write-Host "   $_" -ForegroundColor Red }
    } else {
        Write-Host "   ✅ Critical modules adequately covered" -ForegroundColor Green
    }
} catch {
    Write-Host "   ⚠️  Coverage check skipped (pytest-cov not available)" -ForegroundColor Yellow
}

# 5. Flaky Test Check (run tests twice, compare)
Write-Host "`n5. Checking for flaky tests (sample run)..." -ForegroundColor Yellow
try {
    # Run a quick sample to detect obvious flakiness
    $firstRun = pytest tests/unit -q --tb=no 2>&1 | Select-String -Pattern "passed|failed" | Select-Object -Last 1
    if ($firstRun -match "(\d+) passed.*?(\d+) failed") {
        Write-Host "   First run: $($Matches[1]) passed, $($Matches[2]) failed" -ForegroundColor $(if([int]$Matches[2] -gt 0){'Red'}else{'Green'})
    }
} catch {
    Write-Host "   ⚠️  Flaky test check skipped" -ForegroundColor Yellow
}

# 6. INTELLIGENCE SIGNALS (Trend-Based Metrics)
Write-Host "`n6. Intelligence Signals (Trend-Based)..." -ForegroundColor Cyan

# 6.1 Test-to-Code Ratio
$sourceFiles = (Get-ChildItem -Path "apps/backend" -Filter "*.py" -Recurse -ErrorAction SilentlyContinue | Where-Object { $_.Name -notmatch "test_|__init__|conftest" }).Count
$testFiles = (Get-ChildItem -Path "tests" -Filter "test_*.py" -Recurse -ErrorAction SilentlyContinue).Count
$metrics['source_files'] = $sourceFiles
$metrics['test_files'] = $testFiles
if ($sourceFiles -gt 0) {
    $metrics['test_to_code_ratio'] = [math]::Round($testFiles / $sourceFiles, 2)
    $color = if ($metrics['test_to_code_ratio'] -lt 0.5) { 'Red' } elseif ($metrics['test_to_code_ratio'] -lt 1.0) { 'Yellow' } else { 'Green' }
    Write-Host "   📊 Test-to-Code Ratio: $($metrics['test_to_code_ratio']) ($testFiles tests / $sourceFiles source)" -ForegroundColor $color
    if ($metrics['test_to_code_ratio'] -lt 0.5) {
        $issues += "🚨 Low test-to-code ratio: $($metrics['test_to_code_ratio']) (threshold: 0.5) - Coverage illusion risk"
    }
} else {
    $metrics['test_to_code_ratio'] = 0
}

# 6.2 Test Growth vs Code Growth (Weekly Delta)
$historyPath = "test_audit_history.json"
if (Test-Path $historyPath) {
    $history = Get-Content $historyPath | ConvertFrom-Json
    $lastWeek = $history[-1]
    $testDelta = $testFiles - $lastWeek.test_files
    $codeDelta = $sourceFiles - $lastWeek.source_files
    $metrics['test_growth_weekly'] = $testDelta
    $metrics['code_growth_weekly'] = $codeDelta
    
    Write-Host "   📈 Weekly Delta: Tests $([char]0x2206)$testDelta | Code $([char]0x2206)$codeDelta" -ForegroundColor Gray
    
    # Risk: Code growing faster than tests
    if ($codeDelta -gt 0 -and $testDelta -lt $codeDelta) {
        $issues += "⚠️  Code growing faster than tests ($codeDelta vs $testDelta) - Silent coverage gap"
        Write-Host "   🚨 RISK: Code ↑$codeDelta but Tests ↑$testDelta" -ForegroundColor Red
    } elseif ($testDelta -ge $codeDelta -and $codeDelta -gt 0) {
        Write-Host "   ✅ Tests keeping pace with code" -ForegroundColor Green
    }
} else {
    Write-Host "   ℹ️  No history yet - baseline established" -ForegroundColor Yellow
}

# Save current for next comparison
$historyEntry = @{
    timestamp = (Get-Date -Format "yyyy-MM-dd")
    test_files = $testFiles
    source_files = $sourceFiles
}
if (Test-Path $historyPath) {
    $history = Get-Content $historyPath | ConvertFrom-Json
    if ($history -isnot [array]) { $history = @($history) }
    $history += $historyEntry
    # Keep only last 12 weeks
    if ($history.Count -gt 12) { $history = $history[-12..-1] }
} else {
    $history = @($historyEntry)
}
$history | ConvertTo-Json -Depth 3 | Set-Content $historyPath

# 6.3 Flaky Rate Trend (if rerun data available)
Write-Host "   🔁 Flaky Rate: Track with --reruns flag in CI" -ForegroundColor Gray

# 7. Generate Report
$report = @{
    timestamp = (Get-Date -Format "yyyy-MM-dd HH:mm:ss")
    metrics = $metrics
    issues = $issues
    status = if ($issues.Count -eq 0) { "PASS" } else { "WARNINGS" }
}

$report | ConvertTo-Json -Depth 3 | Set-Content $OutputPath

Write-Host "`n📊 AUDIT SUMMARY" -ForegroundColor Cyan
Write-Host "   Status: $($report.status)" -ForegroundColor $(if($report.status -eq 'PASS'){'Green'}else{'Yellow'})
Write-Host "   Issues: $($issues.Count)" -ForegroundColor $(if($issues.Count -eq 0){'Green'}else{'Yellow'})
Write-Host "   Report: $OutputPath`n" -ForegroundColor Gray

if ($FailOnIssues -and $issues.Count -gt 0) {
    exit 1
}
exit 0
