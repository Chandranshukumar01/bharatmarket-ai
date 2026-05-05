@echo off
REM P1 Fix: HPA Custom Metrics Adapter (Windows)
REM Run this to enable RPS-based autoscaling

echo Installing Prometheus Adapter for HPA custom metrics...

helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update

helm install prometheus-adapter prometheus-community/prometheus-adapter ^
  --namespace monitoring ^
  --set prometheus.url=http://prometheus.monitoring.svc.cluster.local ^
  --set prometheus.port=9090 ^
  --set logLevel=1

echo.
echo Waiting for adapter to be ready...
timeout /t 30 /nobreak >nul

echo.
echo Verifying custom metrics API...
kubectl get --raw /apis/custom.metrics.k8s.io/v1beta1

echo.
if %errorlevel% == 0 (
    echo ✅ HPA custom metrics adapter installed successfully
    echo Next: Deploy your application, then check HPA with:
    echo   kubectl get hpa bharatmarket-ai-api-hpa -n production -w
) else (
    echo ❌ Adapter installation may have failed
    echo Check logs: kubectl logs -n monitoring -l app=prometheus-adapter
)
