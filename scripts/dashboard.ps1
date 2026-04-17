#!/usr/bin/env pwsh
# Test Intelligence Dashboard - Local Viewer
# Run: ./scripts/dashboard.ps1

param(
    [switch]$RunAudit,
    [switch]$OpenBrowser
)

$banner = @"
╔══════════════════════════════════════════════════════════════╗
║           🧪 TEST INTELLIGENCE DASHBOARD                      ║
║              BharatMarket AI - Test Architecture               ║
╚══════════════════════════════════════════════════════════════╝
"@

Write-Host $banner -ForegroundColor Cyan

# Run audit if requested or report missing
if ($RunAudit -or -not (Test-Path "test_audit_report.json")) {
    Write-Host "Running quality audit..." -ForegroundColor Yellow
    ./scripts/test_quality_audit.ps1 -OutputPath test_audit_report.json
}

# Load report
if (Test-Path "test_audit_report.json") {
    $report = Get-Content "test_audit_report.json" | ConvertFrom-Json
    
    Write-Host "`n📊 AUDIT RESULTS" -ForegroundColor Cyan
    Write-Host "   Timestamp: $($report.timestamp)" -ForegroundColor Gray
    Write-Host "   Status: " -NoNewline
    if ($report.status -eq "PASS") {
        Write-Host "✅ $($report.status)" -ForegroundColor Green
    } else {
        Write-Host "⚠️  $($report.status)" -ForegroundColor Yellow
    }
    
    Write-Host "`n📈 METRICS" -ForegroundColor Cyan
    $report.metrics.PSObject.Properties | ForEach-Object {
        $color = switch ($_.Name) {
            "dead_tests" { if ($_.Value -gt 0) { "Red" } else { "Green" } }
            "duplicate_names" { if ($_.Value -gt 0) { "Red" } else { "Green" } }
            "files_without_assert" { if ($_.Value -gt 0) { "Red" } else { "Green" } }
            "low_coverage_modules" { if ($_.Value -gt 0) { "Yellow" } else { "Green" } }
            "test_to_code_ratio" { if ($_.Value -lt 0.5) { "Red" } elseif ($_.Value -lt 1.0) { "Yellow" } else { "Green" } }
            "test_growth_weekly" { if ($_.Value -lt 0) { "Red" } else { "Green" } }
            "code_growth_weekly" { "White" }
            default { "White" }
        }
        $displayValue = if ($_.Value -is [double]) { "{0:N2}" -f $_.Value } else { $_.Value }
        Write-Host "   $($_.Name): $displayValue" -ForegroundColor $color
    }
    
    if ($report.issues.Count -gt 0) {
        Write-Host "`n⚠️  ISSUES FOUND" -ForegroundColor Yellow
        $report.issues | ForEach-Object { Write-Host "   $_" -ForegroundColor Yellow }
    } else {
        Write-Host "`n✅ No issues detected" -ForegroundColor Green
    }
} else {
    Write-Host "❌ No audit report found. Run with -RunAudit flag." -ForegroundColor Red
}

# Quick status checks
Write-Host "`n🔒 ARCHITECTURE LOCK STATUS" -ForegroundColor Cyan

# Check root tests
$rootTests = Get-ChildItem -Path . -Filter "test_*.py" -File -ErrorAction SilentlyContinue
if ($rootTests) {
    Write-Host "   ❌ Root tests: $($rootTests.Count) found" -ForegroundColor Red
} else {
    Write-Host "   ✅ Root tests: None (clean)" -ForegroundColor Green
}

# Check forbidden patterns
$forbidden = Get-ChildItem -Path tests -Recurse -Include "*coverage.py","*extended.py","*boundary.py" -File -ErrorAction SilentlyContinue
if ($forbidden) {
    Write-Host "   ❌ Forbidden files: $($forbidden.Count) found" -ForegroundColor Red
} else {
    Write-Host "   ✅ Forbidden files: None (clean)" -ForegroundColor Green
}

# Check archived stale tests
$archived = Get-ChildItem -Path tests/_archived* -Recurse -Filter "*.py" -File -ErrorAction SilentlyContinue
if ($archived) {
    Write-Host "   📁 Archived stale tests: $($archived.Count) files" -ForegroundColor Yellow
}

# Intelligence Signals (Trend-Based)
if ($report -and $report.metrics.test_to_code_ratio) {
    Write-Host "`n🧠 INTELLIGENCE SIGNALS (Trend-Based)" -ForegroundColor Cyan
    
    $ratio = $report.metrics.test_to_code_ratio
    $ratioStatus = if ($ratio -lt 0.5) { "🚨 RISK: Coverage illusion" } elseif ($ratio -lt 1.0) { "⚠️  WARNING: Below optimal" } else { "✅ HEALTHY" }
    Write-Host "   📊 Test-to-Code Ratio: $ratio $ratioStatus" -ForegroundColor $(if($ratio -lt 0.5){'Red'}elseif($ratio -lt 1.0){'Yellow'}else{'Green'})
    
    if ($report.metrics.ContainsKey('test_growth_weekly') -and $report.metrics.ContainsKey('code_growth_weekly')) {
        $testDelta = $report.metrics.test_growth_weekly
        $codeDelta = $report.metrics.code_growth_weekly
        $growthStatus = if ($testDelta -ge $codeDelta -or $codeDelta -le 0) { "✅ Keeping pace" } else { "🚨 Code outpacing tests" }
        Write-Host "   📈 Weekly Growth: ΔTests=$testDelta ΔCode=$codeDelta $growthStatus" -ForegroundColor $(if($testDelta -ge $codeDelta -or $codeDelta -le 0){'Green'}else{'Red'})
    }
    
    if ($report.metrics.ContainsKey('flaky_rate')) {
        $flakyRate = $report.metrics.flaky_rate
        $flakyStatus = if ($flakyRate -gt 0.1) { "🚨 High instability" } elseif ($flakyRate -gt 0) { "⚠️  Some flakiness" } else { "✅ Stable" }
        Write-Host "   🔁 Flaky Rate: $([math]::Round($flakyRate * 100, 1))% $flakyStatus" -ForegroundColor $(if($flakyRate -gt 0.1){'Red'}elseif($flakyRate -gt 0){'Yellow'}else{'Green'})
    }
}

Write-Host "`n💡 COMMANDS" -ForegroundColor Cyan
Write-Host "   Run full audit:    ./scripts/dashboard.ps1 -RunAudit" -ForegroundColor Gray
Write-Host "   Run tests:         pytest tests/ -x --tb=line" -ForegroundColor Gray
Write-Host "   Coverage check:    pytest --cov=backend --cov-report=term" -ForegroundColor Gray
Write-Host "   Duplicate check:   pytest --deduplicate" -ForegroundColor Gray

Write-Host ""
