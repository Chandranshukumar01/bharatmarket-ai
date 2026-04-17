<#
.SYNOPSIS
    Rotates METRICS_SECRET_TOKEN for /metrics endpoint authentication.

.DESCRIPTION
    Automates the monthly rotation of the metrics secret token used by Prometheus
    to scrape the /metrics endpoint. Generates new token, updates K8s secret,
    reloads Prometheus, and verifies success.

.PARAMETER Namespace
    Kubernetes namespace for the metrics-token secret (default: monitoring)

.PARAMETER PrometheusDeployment
    Name of the Prometheus deployment (default: prometheus)

.PARAMETER BackendDeployment
    Name of the backend API deployment (default: bharatmarket-api)

.PARAMETER SkipBackendRestart
    Skip backend restart if METRICS_SECRET_TOKEN is not passed as env var

.PARAMETER DryRun
    Show what would be done without making any changes

.EXAMPLE
    .\rotate-metrics-token.ps1 -DryRun
    Shows the rotation plan without executing

.EXAMPLE
    .\rotate-metrics-token.ps1
    Performs full token rotation

.EXAMPLE
    .\rotate-metrics-token.ps1 -SkipBackendRestart
    Rotates token without restarting backend pods

.NOTES
    Requires: kubectl configured for cluster, access to Prometheus
    Schedule: Run monthly (first Monday recommended)
    Impact: Brief Prometheus scrape gap (30-60s) if restart required

.LINK
    https://github.com/Chandranshukumar01/bharatmarket-ai/blob/main/docs/on-call-runbook.md
#>

[CmdletBinding()]
param(
    [string]$Namespace = "monitoring",
    [string]$PrometheusDeployment = "prometheus",
    [string]$BackendDeployment = "bharatmarket-api",
    [string]$BackendNamespace = "production",
    [string]$TestUrl = "https://api.bharatmarket.ai/metrics",
    [switch]$SkipBackendRestart,
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"

# Colors for output
$colors = @{
    Success = "Green"
    Warning = "Yellow"
    Error = "Red"
    Info = "Cyan"
    Step = "Magenta"
}

function Write-Step {
    param([string]$Message, [int]$Step, [int]$Total)
    Write-Host "`n[$Step/$Total] $Message" -ForegroundColor $colors.Step
}

function Write-Success {
    param([string]$Message)
    Write-Host "    ✅ $Message" -ForegroundColor $colors.Success
}

function Write-Warning {
    param([string]$Message)
    Write-Host "    ⚠️  $Message" -ForegroundColor $colors.Warning
}

function Write-Error {
    param([string]$Message)
    Write-Host "    ❌ $Message" -ForegroundColor $colors.Error
}

function Write-Info {
    param([string]$Message)
    Write-Host "    ℹ️  $Message" -ForegroundColor $colors.Info
}

# =============================================================================
# HEADER
# =============================================================================

Write-Host "`n🔑 METRICS_SECRET_TOKEN Rotation Script" -ForegroundColor $colors.Info
Write-Host "========================================" -ForegroundColor $colors.Info
Write-Host "Namespace: $Namespace"
Write-Host "Prometheus: $PrometheusDeployment"
Write-Host "Backend: $BackendDeployment (ns: $BackendNamespace)"
Write-Host "Test URL: $TestUrl"

if ($DryRun) {
    Write-Host "`n🔍 DRY RUN MODE - No changes will be made" -ForegroundColor $colors.Warning
}

# =============================================================================
# STEP 1: Generate new secure token
# =============================================================================

Write-Step "Generating new secure token" 1 6

try {
    # Generate 32 bytes of random data and encode as base64
    $randomBytes = New-Object byte[] 32
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    $rng.GetBytes($randomBytes)
    $newToken = [System.Convert]::ToBase64String($randomBytes)
    $rng.Dispose()

    Write-Success "New token generated (length: $($newToken.Length))"
    Write-Info "Token format: base64-encoded 32 bytes"

    if ($DryRun) {
        Write-Host "    Token preview: $($newToken.Substring(0, 10))..." -ForegroundColor $colors.Warning
    }
} catch {
    Write-Error "Failed to generate token: $($_.Exception.Message)"
    exit 1
}

# =============================================================================
# STEP 2: Get current token (for backup/verification)
# =============================================================================

Write-Step "Retrieving current token for backup" 2 6

$oldToken = $null
try {
    $result = kubectl get secret metrics-token -n $Namespace -o jsonpath='{.data.token}' 2>&1
    if ($LASTEXITCODE -eq 0 -and $result) {
        $oldToken = [System.Text.Encoding]::UTF8.GetString([System.Convert]::FromBase64String($result))
        Write-Success "Current token found (length: $($oldToken.Length))"
    } else {
        Write-Warning "No existing token found - this may be first rotation"
    }
} catch {
    Write-Warning "Could not retrieve old token: $($_.Exception.Message)"
}

if ($DryRun) {
    Write-Host "    Dry run - skipping secret update" -ForegroundColor $colors.Warning
    Write-Host "`n📋 Summary of changes that would be made:" -ForegroundColor $colors.Info
    Write-Host "    • Update secret 'metrics-token' in namespace '$Namespace'"
    Write-Host "    • Restart deployment '$BackendDeployment' (unless -SkipBackendRestart)"
    Write-Host "    • Reload/restart Prometheus '$PrometheusDeployment'"
    Write-Host "    • Verify new token works against $TestUrl"
    exit 0
}

# =============================================================================
# STEP 3: Update Kubernetes secret
# =============================================================================

Write-Step "Updating Kubernetes secret" 3 6

try {
    # Encode new token to base64
    $newTokenB64 = [System.Convert]::ToBase64String([System.Text.Encoding]::UTF8.GetBytes($newToken))

    # Create patch JSON
    $patchJson = @"
[{"op": "replace", "path": "/data/token", "value": "$newTokenB64"}]
"@

    # Apply patch
    $result = $patchJson | kubectl patch secret metrics-token -n $Namespace --type='json' -p=- 2>&1
    if ($LASTEXITCODE -ne 0) {
        throw "kubectl patch failed: $result"
    }

    Write-Success "Secret 'metrics-token' updated in namespace '$Namespace'"
} catch {
    Write-Error "Failed to update secret: $($_.Exception.Message)"
    exit 1
}

# =============================================================================
# STEP 4: Restart backend (if needed)
# =============================================================================

if (-not $SkipBackendRestart) {
    Write-Step "Restarting backend to pick up new env var" 4 6

    try {
        Write-Info "Triggering rollout restart for $BackendDeployment..."
        $result = kubectl rollout restart deployment/$BackendDeployment -n $BackendNamespace 2>&1
        if ($LASTEXITCODE -ne 0) {
            throw "Rollout restart failed: $result"
        }

        Write-Info "Waiting for rollout to complete (timeout: 120s)..."
        $result = kubectl rollout status deployment/$BackendDeployment -n $BackendNamespace --timeout=120s 2>&1
        if ($LASTEXITCODE -ne 0) {
            throw "Rollout status failed: $result"
        }

        Write-Success "Backend restarted successfully"
    } catch {
        Write-Error "Backend restart failed: $($_.Exception.Message)"
        Write-Info "You may need to manually restart: kubectl rollout restart deployment/$BackendDeployment -n $BackendNamespace"
        exit 1
    }
} else {
    Write-Step "Skipping backend restart (as requested)" 4 6
    Write-Info "Backend will continue using cached token until next restart"
}

# =============================================================================
# STEP 5: Reload Prometheus
# =============================================================================

Write-Step "Reloading Prometheus configuration" 5 6

$reloadSuccess = $false

# Try graceful reload first
Write-Info "Attempting graceful reload (SIGHUP)..."
try {
    $result = kubectl exec deployment/$PrometheusDeployment -n $Namespace -- kill -HUP 1 2>&1
    if ($LASTEXITCODE -eq 0) {
        Write-Success "Prometheus reloaded gracefully (SIGHUP)"
        $reloadSuccess = $true

        # Give Prometheus a moment to reload
        Start-Sleep -Seconds 2
    } else {
        Write-Warning "Graceful reload returned non-zero: $result"
    }
} catch {
    Write-Warning "Graceful reload failed: $($_.Exception.Message)"
}

# Fall back to restart if reload failed
if (-not $reloadSuccess) {
    Write-Warning "Falling back to pod restart..."
    try {
        Write-Info "Restarting Prometheus deployment..."
        $result = kubectl rollout restart deployment/$PrometheusDeployment -n $Namespace 2>&1
        if ($LASTEXITCODE -ne 0) {
            throw "Restart failed: $result"
        }

        Write-Info "Waiting for restart to complete (timeout: 120s)..."
        $result = kubectl rollout status deployment/$PrometheusDeployment -n $Namespace --timeout=120s 2>&1
        if ($LASTEXITCODE -ne 0) {
            throw "Rollout status failed: $result"
        }

        Write-Success "Prometheus restarted successfully"
    } catch {
        Write-Error "Prometheus reload/restart failed: $($_.Exception.Message)"
        exit 1
    }
}

# =============================================================================
# STEP 6: Verify rotation
# =============================================================================

Write-Step "Verifying token rotation" 6 6

# Test new token
Write-Info "Testing new token against $TestUrl..."
try {
    $headers = @{ "Authorization" = "Bearer $newToken" }
    $response = Invoke-WebRequest -Uri $TestUrl -Headers $headers -Method GET -TimeoutSec 10 -ErrorAction Stop

    if ($response.StatusCode -eq 200) {
        Write-Success "New token works (HTTP 200)"
    } else {
        Write-Warning "Unexpected status code: $($response.StatusCode)"
    }
} catch {
    Write-Error "New token verification failed: $($_.Exception.Message)"
    Write-Info "Token may not be active yet - wait 30s and retry manually"
    exit 1
}

# Test old token (should fail)
if ($oldToken) {
    Write-Info "Verifying old token is rejected..."
    try {
        $headers = @{ "Authorization" = "Bearer $oldToken" }
        $response = Invoke-WebRequest -Uri $TestUrl -Headers $headers -Method GET -TimeoutSec 10 -ErrorAction Stop

        if ($response.StatusCode -eq 200) {
            Write-Warning "Old token still works - backend may need restart"
        } else {
            Write-Success "Old token rejected (HTTP $($response.StatusCode))"
        }
    } catch {
        $statusCode = $_.Exception.Response.StatusCode.value__
        if ($statusCode -eq 401) {
            Write-Success "Old token properly rejected (HTTP 401)"
        } else {
            Write-Warning "Unexpected response for old token: HTTP $statusCode"
        }
    }
}

# =============================================================================
# SUMMARY
# =============================================================================

Write-Host "`n═══════════════════════════════════════════════════════════════" -ForegroundColor $colors.Success
Write-Host "  ✅ ROTATION COMPLETE" -ForegroundColor $colors.Success
Write-Host "═══════════════════════════════════════════════════════════════" -ForegroundColor $colors.Success

Write-Host "`n📋 Next steps:" -ForegroundColor $colors.Info
Write-Host "   1. Update team password vault (1Password/Bitwarden)"
Write-Host "   2. Verify Prometheus targets at:" -NoNewline
Write-Host " http://prometheus:9090/targets" -ForegroundColor $colors.Warning
Write-Host "   3. Check that 'bharatmarket-ai-api' job shows UP status"
Write-Host "   4. Document rotation in #ops channel"
Write-Host "   5. Update 'Last rotation' date in docs/on-call-runbook.md"

Write-Host "`n🔐 New token:" -ForegroundColor $colors.Warning
Write-Host "   $newToken" -ForegroundColor $colors.Warning

Write-Host "`n📅 Schedule next rotation:" -ForegroundColor $colors.Info
$nextRotation = (Get-Date).AddDays(30).ToString("yyyy-MM-dd")
Write-Host "   $nextRotation (30 days from today)" -ForegroundColor $colors.Warning

Write-Host "`n═══════════════════════════════════════════════════════════════" -ForegroundColor $colors.Success

# Output token for capture
return $newToken
