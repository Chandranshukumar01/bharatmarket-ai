<#
.SYNOPSIS
Simulates cloud free-tier limits, runs a load test, and performs chaos testing.

.DESCRIPTION
This script starts the free-tier docker compose stack, applies network latency 
(if requested and supported), runs basic load tests (using apache bench or similar), 
and demonstrates container failure.
#>

param(
    [switch]$StartStack,
    [switch]$LoadTest,
    [switch]$SoakTest,
    [switch]$ChaosTest,
    [switch]$StarvationTest,
    [switch]$StopStack
)

$ComposeFile = "infrastructure/validation/docker-compose.freetier.yml"

if ($StartStack) {
    Write-Host "[START] Starting Docker Compose with Free Tier Limits..." -ForegroundColor Green
    docker compose -f $ComposeFile up -d --build
    Write-Host "Waiting 15 seconds for services to become healthy..."
    Start-Sleep -Seconds 15
    docker compose -f $ComposeFile ps
}

if ($LoadTest) {
    Write-Host "[LOAD] Running Advanced Load Test (Spike, Burst, Sustained)..." -ForegroundColor Green
    Write-Host "This requires k6 installed (https://k6.io/)"
    
    try {
        k6 run scripts/k6_load_test.js
    } catch {
        Write-Host "k6 not found. Please install k6 to run the advanced load tests." -ForegroundColor Red
        Write-Host "Fallback to basic health checks..." -ForegroundColor Yellow
        1..100 | ForEach-Object {
            Invoke-WebRequest -Uri "http://localhost:8000/health/" -UseBasicParsing | Out-Null
            Write-Host "." -NoNewline
        }
        Write-Host ""
    }
}

if ($SoakTest) {
    Write-Host "[SOAK] Running 1-Hour Soak Test..." -ForegroundColor Green
    Write-Host "This test will look for memory creep, latency drift, and DB degradation."
    try {
        k6 run -e K6_DURATION=1h scripts/k6_load_test.js
    } catch {
        Write-Host "Please install k6 (https://k6.io/) to run the soak test." -ForegroundColor Red
    }
}

if ($ChaosTest) {
    Write-Host "[CHAOS] Running Chaos & Cold Start Testing..." -ForegroundColor Red
    
    Write-Host "1. Simulating Redis Failure (killing redis container)..."
    docker compose -f $ComposeFile kill redis
    
    Write-Host "Testing endpoint without Redis (should degrade gracefully):"
    try {
        $response = Invoke-WebRequest -Uri "http://localhost:8000/health/" -UseBasicParsing -TimeoutSec 5
        Write-Host "Status Code: $($response.StatusCode)" -ForegroundColor Green
    } catch {
        Write-Host "Endpoint failed: $_" -ForegroundColor Red
    }
    
    Write-Host "Restarting Redis..."
    docker compose -f $ComposeFile start redis
    Start-Sleep -Seconds 5
    
    Write-Host "2. Simulating Cold Start & Serverless Wakeups..."
    1..3 | ForEach-Object {
        Write-Host "Restarting backend container (Loop $_/3)..."
        docker compose -f $ComposeFile restart backend
        $measure = Measure-Command { 
            try { Invoke-WebRequest -Uri "http://localhost:8000/health/" -UseBasicParsing } catch {}
        }
        Write-Host "Recovery + Latency Spike: $($measure.TotalMilliseconds) ms" -ForegroundColor Yellow
        Start-Sleep -Seconds 10
    }
    
    Write-Host "3. Simulating Network Delay (Pumba or tc if on linux)..."
    Write-Host "Applying 200ms delay to backend container..."
    try {
        docker compose -f $ComposeFile exec backend tc qdisc add dev eth0 root netem delay 200ms
        Write-Host "Delay applied. Test latency."
        $measure = Measure-Command { Invoke-WebRequest -Uri "http://localhost:8000/health/" -UseBasicParsing }
        Write-Host "Latency: $($measure.TotalMilliseconds) ms" -ForegroundColor Yellow
        docker compose -f $ComposeFile exec backend tc qdisc del dev eth0 root netem delay 200ms
        Write-Host "Delay removed."
    } catch {
        Write-Host "Note: 'tc' command not available in the container. To use network throttling, ensure 'iproute2' is installed in your Dockerfile." -ForegroundColor Yellow
    }
}

if ($StarvationTest) {
    Write-Host "[STARVE] Running CPU Starvation Simulation (Noisy Neighbor)..." -ForegroundColor Red
    Write-Host "Starting a 'stress' container to steal CPU from the shared host..."
    docker run -d --name cpu-stress --rm progrium/stress --cpu 2
    Write-Host "CPU Starvation active. Run your load tests now to see how the containers behave." -ForegroundColor Yellow
    Write-Host "To stop starvation, run: docker stop cpu-stress"
}

if ($StopStack) {
    Write-Host "[STOP] Stopping stack..." -ForegroundColor Green
    docker compose -f $ComposeFile down -v
}

Write-Host "[DONE] Done!" -ForegroundColor Green
