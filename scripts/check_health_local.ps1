#!/usr/bin/env pwsh
# Health Endpoint Diagnostic for Local Development
# Run: .\scripts\check_health_local.ps1

Write-Host "=" -ForegroundColor Cyan -NoNewline; Write-Host "=" -ForegroundColor Cyan -NoNewline; Write-Host "=" -ForegroundColor Cyan -NoNewline; Write-Host "=" -ForegroundColor Cyan -NoNewline; Write-Host "=" -ForegroundColor Cyan -NoNewline; Write-Host "=" -ForegroundColor Cyan
Write-Host "HEALTH ENDPOINT DIAGNOSTIC" -ForegroundColor Cyan
Write-Host "=" -ForegroundColor Cyan -NoNewline; Write-Host "=" -ForegroundColor Cyan -NoNewline; Write-Host "=" -ForegroundColor Cyan -NoNewline; Write-Host "=" -ForegroundColor Cyan -NoNewline; Write-Host "=" -ForegroundColor Cyan -NoNewline; Write-Host "=" -ForegroundColor Cyan
Write-Host ""

# Check if server is running
Write-Host "Checking if server is running on localhost:8000..." -ForegroundColor Yellow
$serverRunning = $false
try {
    $response = Invoke-WebRequest -Uri "http://localhost:8000/health" -Method GET -TimeoutSec 2 -ErrorAction Stop
    $serverRunning = $true
    Write-Host "✅ Server is RUNNING" -ForegroundColor Green
    Write-Host "   Status: $($response.StatusCode)" -ForegroundColor Gray
    Write-Host "   Response: $($response.Content)" -ForegroundColor Gray
} catch {
    Write-Host "❌ Server is NOT running or not accessible" -ForegroundColor Red
    Write-Host "   Error: $($_.Exception.Message)" -ForegroundColor Gray
}

Write-Host ""

# Check Docker services
Write-Host "Checking Docker services..." -ForegroundColor Yellow
$dockerServices = docker ps --format "{{.Names}}" 2>$null
if ($dockerServices -match "postgres|redis|neo4j") {
    Write-Host "✅ Docker services found:" -ForegroundColor Green
    docker ps --format "table {{.Names}}	{{.Status}}" | Select-String -Pattern "postgres|redis|neo4j" | ForEach-Object { Write-Host "   $_" -ForegroundColor Gray }
} else {
    Write-Host "❌ Docker services NOT running" -ForegroundColor Red
}

Write-Host ""

# Check environment variables
Write-Host "Checking environment variables..." -ForegroundColor Yellow
$envVars = @(
    "DATABASE_URL",
    "REDIS_URL", 
    "NEO4J_URI",
    "NEO4J_USER",
    "NEO4J_PASSWORD",
    "TEST_MODE"
)

foreach ($var in $envVars) {
    $value = [Environment]::GetEnvironmentVariable($var)
    if ($value) {
        # Mask sensitive values
        $displayValue = if ($var -match "PASSWORD|SECRET|TOKEN") { "***MASKED***" } else { $value }
        Write-Host "✅ $var = $displayValue" -ForegroundColor Green
    } else {
        Write-Host "❌ $var NOT SET" -ForegroundColor Red
    }
}

Write-Host ""
Write-Host "=" -ForegroundColor Cyan -NoNewline; Write-Host "=" -ForegroundColor Cyan -NoNewline; Write-Host "=" -ForegroundColor Cyan -NoNewline; Write-Host "=" -ForegroundColor Cyan -NoNewline; Write-Host "=" -ForegroundColor Cyan -NoNewline; Write-Host "=" -ForegroundColor Cyan
Write-Host "ANALYSIS & FIX" -ForegroundColor Cyan
Write-Host "=" -ForegroundColor Cyan -NoNewline; Write-Host "=" -ForegroundColor Cyan -NoNewline; Write-Host "=" -ForegroundColor Cyan -NoNewline; Write-Host "=" -ForegroundColor Cyan -NoNewline; Write-Host "=" -ForegroundColor Cyan -NoNewline; Write-Host "=" -ForegroundColor Cyan
Write-Host ""

if (-not $serverRunning) {
    Write-Host "ISSUE: Server is not running" -ForegroundColor Red
    Write-Host ""
    Write-Host "TO FIX:" -ForegroundColor Yellow
    Write-Host "1. Start Docker services:" -ForegroundColor White
    Write-Host "   docker-compose -f docker-compose.integration.yml up -d postgres redis neo4j" -ForegroundColor Cyan
    Write-Host ""
    Write-Host "2. Set environment variables:" -ForegroundColor White
    Write-Host '   $env:DATABASE_URL="postgresql://postgres:testpassword@localhost:5432/bharatmarket_test"' -ForegroundColor Cyan
    Write-Host '   $env:REDIS_URL="redis://localhost:6379"' -ForegroundColor Cyan
    Write-Host '   $env:NEO4J_URI="bolt://localhost:7687"' -ForegroundColor Cyan
    Write-Host '   $env:NEO4J_USER="neo4j"' -ForegroundColor Cyan
    Write-Host '   $env:NEO4J_PASSWORD="testpassword"' -ForegroundColor Cyan
    Write-Host '   $env:TEST_MODE="true"' -ForegroundColor Cyan
    Write-Host ""
    Write-Host "3. Start uvicorn:" -ForegroundColor White
    Write-Host "   uvicorn apps.backend.api.main:app --host 0.0.0.0 --port 8000 --reload" -ForegroundColor Cyan
    Write-Host ""
    Write-Host "4. Test in new terminal:" -ForegroundColor White
    Write-Host "   curl http://localhost:8000/health/ready" -ForegroundColor Cyan
} else {
    Write-Host "Server is running but may return 503 if dependencies aren't connected." -ForegroundColor Yellow
    Write-Host "Check that DATABASE_URL, REDIS_URL point to localhost (not Docker internal network)." -ForegroundColor White
}

Write-Host ""
