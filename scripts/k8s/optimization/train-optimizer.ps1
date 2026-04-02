# BharatMarket AI Optimizer — Training Orchestration
# Compiles the Python AI Optimizer, deploys it to the K8s cluster,
# and unleashes the k6 training harness to populate the AI's Q-table.

$ErrorActionPreference = "Stop"

Write-Host "===========================================================" -ForegroundColor Cyan
Write-Host "🚀 INITIALIZING AI OPTIMIZER TRAINING SEQUENCE" -ForegroundColor Cyan
Write-Host "===========================================================" -ForegroundColor Cyan

# 1. Build the Docker Image
Write-Host "`n[1/4] Building AI Optimizer Docker Container..." -ForegroundColor Yellow
cd "$PSScriptRoot\..\..\.."
docker build -t bharatmarket-ai-optimizer:latest ./scripts/k8s/ai-optimizer/
if ($LASTEXITCODE -ne 0) { throw "Docker build failed." }

# 2. Deploy infrastructure to K8s
Write-Host "`n[2/4] Deploying to Kubernetes cluster..." -ForegroundColor Yellow
kubectl create namespace monitoring --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f ./k8s/observability/ai-optimizer-rbac.yaml
kubectl apply -f ./k8s/observability/ai-optimizer-configmap.yaml
kubectl apply -f ./k8s/observability/ai-optimizer-deployment.yaml

# 3. Wait for start
Write-Host "`n[3/4] Waiting for AI Optimizer Pod to initialize..." -ForegroundColor Yellow
kubectl rollout status deployment bharatmarket-ai-optimizer -n monitoring

# Provide a tail on the logs so the user can watch the AI "learn"
Write-Host "`n👀 AI Optimizer is running. You can watch its brain work in a separate terminal with:" -ForegroundColor Green
Write-Host "kubectl logs -f deployment/bharatmarket-ai-optimizer -n monitoring" -ForegroundColor Green

# 4. Trigger the Stress Harness
Write-Host "`n[4/4] Activating IN-CLUSTER k6 Training Harness..." -ForegroundColor Yellow
Write-Host "Migrating k6 to a native Kubernetes Job to eliminate proxy latency."

# Create benchmark namespace
kubectl create namespace benchmark --dry-run=client -o yaml | kubectl apply -f -

# Package the JavaScript synthetic tests into a ConfigMap
Write-Host "Packaging k6 Javascript into ConfigMap..."
kubectl create configmap k6-training-config --from-file=script.js=./k8s/benchmarks/k6/k6-training-traffic.js -n benchmark --dry-run=client -o yaml | kubectl apply -f -

# Clean up any ghost jobs from previous failed runs
kubectl delete job k6-training-harness -n benchmark --ignore-not-found

# Launch the In-Cluster Load Generator
Write-Host "Deploying native k6 Job into cluster network..."
kubectl apply -f ./k8s/benchmarks/k6/k6-training-job.yaml

Write-Host "Waiting 5 seconds for Job scheduling..."
Start-Sleep -Seconds 5

Write-Host "`n👀 Streaming live in-cluster k6 logs... The AI is learning from TRUE RED metrics now." -ForegroundColor Green
# Stream the job's logs out to the user
kubectl logs -f job/k6-training-harness -n benchmark

Write-Host "`n===========================================================" -ForegroundColor Cyan
Write-Host "✅ TRAINING SEQUENCE COMPLETE" -ForegroundColor Cyan
Write-Host "The Q-table has been populated. The AI is now optimized." -ForegroundColor Cyan
Write-Host "===========================================================" -ForegroundColor Cyan
