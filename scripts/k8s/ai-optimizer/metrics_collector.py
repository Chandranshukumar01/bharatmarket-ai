"""
BharatMarket AI Optimizer — Metrics Collector
==============================================
Prometheus query layer. Executes PromQL queries to gather performance
and resource metrics, formatting them into RL state vectors.
"""

import logging
import requests
from urllib.parse import urlencode
from typing import Dict, Any, Optional

logger = logging.getLogger("Optimizer.MetricsCollector")

class MetricsCollector:
    def __init__(self, prometheus_url: str, timeout_seconds: int = 30):
        self.base_url = prometheus_url.rstrip("/")
        self.query_ep = f"{self.base_url}/api/v1/query"
        self.timeout = timeout_seconds
        
    def _execute_query(self, query: str) -> Optional[float]:
        """Execute a PromQL query and return the scalar value."""
        params = {"query": query}
        url = f"{self.query_ep}?{urlencode(params)}"
        try:
            response = requests.get(url, timeout=self.timeout)
            response.raise_for_status()
            data = response.json()
            
            if data.get("status") != "success":
                logger.error(f"Prometheus query failed: {data}")
                return None
                
            results = data.get("data", {}).get("result", [])
            if not results:
                # Query returned no data (e.g. no traffic, or component missing)
                return 0.0
                
            # Expecting a single scalar/vector for the overall sum/avg
            value_pair = results[0].get("value", [])
            if len(value_pair) == 2:
                # value_pair is [timestamp, "string_value"]
                return float(value_pair[1])
            return 0.0
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Connection error to Prometheus: {e}")
            return None
        except (ValueError, IndexError, KeyError) as e:
            logger.error(f"Error parsing Prometheus response: {e}")
            return None

    def get_current_metrics(self, namespace: str, container_name: str) -> Dict[str, float]:
        """
        Pull raw instantaneous metrics to build the RL state.
        These queries leverage the `kube-prometheus-stack` defaults.
        """
        logger.debug("Collecting current metrics from Prometheus...")
        
        # 1. Total RPS (Traffic)
        q_rps = f'sum(rate(http_requests_total{{namespace="{namespace}"}}[5m]))'
        
        # 2. Error Rate (%)
        q_err_rate = (
            f'sum(rate(http_requests_total{{namespace="{namespace}", status=~"5.."}}[5m])) '
            f'/ sum(rate(http_requests_total{{namespace="{namespace}"}}[5m]))'
        )
        
        # 3. Latency p95 (Requires histogram recording rules)
        # Using the standard kube-prometheus-stack / python client histogram names
        # Fallback to an average if histogram is tricky
        q_lat_p95 = (
            f'histogram_quantile(0.95, sum by(le) (rate(http_request_duration_seconds_bucket{{namespace="{namespace}"}}[5m])))'
        )
        
        # 4. CPU Utilization (Cores used)
        q_cpu_usage = (
            f'sum(rate(container_cpu_usage_seconds_total{{namespace="{namespace}", container="{container_name}"}}[5m]))'
        )
        
        # 5. Memory Working Set (Bytes -> MiB)
        q_mem_usage = (
            f'sum(container_memory_working_set_bytes{{namespace="{namespace}", container="{container_name}"}}) / 1024 / 1024'
        )
        
        # 6. CPU Throttling (%)
        # Time throttled / (time throttled + time not throttled)
        q_throttling = (
            f'sum(rate(container_cpu_cfs_throttled_seconds_total{{namespace="{namespace}", container="{container_name}"}}[5m])) '
            f'/ sum(rate(container_cpu_usage_seconds_total{{namespace="{namespace}", container="{container_name}"}}[5m]) > 0 or vector(1))'
        )
        
        # 7. OOM Kills
        q_oom_kills = (
            f'sum(increase(kube_pod_container_status_terminated_reason{{namespace="{namespace}", container="{container_name}", reason="OOMKilled"}}[5m]))'
        )

        metrics = {
            "rps": self._execute_query(q_rps) or 0.0,
            "error_rate": self._execute_query(q_err_rate) or 0.0,
            "latency_p95": (self._execute_query(q_lat_p95) or 0.0) * 1000.0, # sec to ms
            "cpu_util_cores": self._execute_query(q_cpu_usage) or 0.0,
            "memory_util_mi": self._execute_query(q_mem_usage) or 0.0,
            "cpu_throttling_pct": self._execute_query(q_throttling) or 0.0,
            "oom_kills_5m": self._execute_query(q_oom_kills) or 0.0
        }
        
        # Handle NaN values returned by Prometheus (e.g. 0/0 error rates)
        for k, v in metrics.items():
            if str(v).lower() == 'nan':
                metrics[k] = 0.0
                
        logger.debug(f"Collected Metrics: {metrics}")
        return metrics
