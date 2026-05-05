#!/usr/bin/env python3
"""
P3 Scaling Architecture Deployment Script

Automates the deployment of the horizontally scaled campaign generation system.
Includes multi-queue workers, Redis caching, and monitoring.
"""

import json
import logging
import subprocess
import sys
import time

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


class P3ScalingManager:
    """Manages P3 scaling architecture deployment and monitoring."""

    def __init__(self):
        self.compose_file = "docker-compose.p3.yml"
        self.services = [
            "redis",
            "postgres",
            "api",
            "worker-campaigns-1",
            "worker-campaigns-2",
            "worker-validation",
            "worker-notifications",
            "scheduler",
            "nginx",
            "prometheus",
            "grafana",
        ]

    def check_prerequisites(self) -> bool:
        """Check if prerequisites are met."""
        logger.info("Checking prerequisites...")

        # Check Docker
        try:
            subprocess.run(["docker", "--version"], check=True, capture_output=True)
            logger.info("✓ Docker is available")
        except subprocess.CalledProcessError:
            logger.error("❌ Docker is not installed or not running")
            return False

        # Check Docker Compose
        try:
            subprocess.run(["docker-compose", "--version"], check=True, capture_output=True)
            logger.info("✓ Docker Compose is available")
        except subprocess.CalledProcessError:
            logger.error("❌ Docker Compose is not installed")
            return False

        # Check if compose file exists
        try:
            with open(self.compose_file) as f:
                logger.info("✓ P3 compose file found")
        except FileNotFoundError:
            logger.error(f"❌ {self.compose_file} not found")
            return False

        return True

    def deploy_p3_architecture(self) -> bool:
        """Deploy the P3 scaling architecture."""
        logger.info("Deploying P3 scaling architecture...")

        try:
            # Stop existing services
            logger.info("Stopping existing services...")
            subprocess.run(["docker-compose", "-f", self.compose_file, "down"], check=True)

            # Build and start services
            logger.info("Building and starting services...")
            subprocess.run(
                ["docker-compose", "-f", self.compose_file, "up", "-d", "--build"], check=True
            )

            # Wait for services to be ready
            logger.info("Waiting for services to be ready...")
            time.sleep(30)

            # Check service health
            return self.check_service_health()

        except subprocess.CalledProcessError as e:
            logger.error(f"Deployment failed: {e}")
            return False

    def check_service_health(self) -> bool:
        """Check health of all services."""
        logger.info("Checking service health...")

        health_status = {}

        for service in self.services:
            try:
                result = subprocess.run(
                    ["docker-compose", "-f", self.compose_file, "ps", "-q", service],
                    capture_output=True,
                    text=True,
                )

                if result.returncode == 0 and result.stdout.strip():
                    # Check if container is healthy
                    container_id = result.stdout.strip()
                    health_result = subprocess.run(
                        ["docker", "inspect", "--format='{{.State.Health.Status}}'", container_id],
                        capture_output=True,
                        text=True,
                    )

                    health_status[service] = health_result.stdout.strip().replace("'", "")
                    logger.info(f"✓ {service}: {health_status[service]}")
                else:
                    health_status[service] = "not_running"
                    logger.warning(f"⚠ {service}: not running")

            except Exception as e:
                health_status[service] = f"error: {e}"
                logger.error(f"❌ {service}: {e}")

        # Check if critical services are healthy
        critical_services = ["redis", "postgres", "api"]
        for service in critical_services:
            if health_status.get(service) not in ["healthy", "running"]:
                logger.error(f"❌ Critical service {service} is not healthy")
                return False

        logger.info("✓ All critical services are healthy")
        return True

    def get_queue_metrics(self) -> dict[str, dict]:
        """Get current queue metrics."""
        logger.info("Getting queue metrics...")

        try:
            # Execute command in worker container to get queue stats
            result = subprocess.run(
                [
                    "docker-compose",
                    "-f",
                    self.compose_file,
                    "exec",
                    "worker-campaigns-1",
                    "python",
                    "-c",
                    """
import sys
sys.path.append('/app')
from apps.backend.tasks.celery_worker import get_worker_stats
from apps.backend.infrastructure.campaign_cache import QueueMetrics
import asyncio

async def get_metrics():
    stats = get_worker_stats()
    queue_metrics = {}

    queues = ['campaigns', 'validation', 'formatting', 'notifications', 'maintenance']
    for queue in queues:
        queue_metrics[queue] = await QueueMetrics.get_metrics(queue)

    return {'workers': stats, 'queues': queue_metrics}

result = asyncio.run(get_metrics())
print(json.dumps(result))
                """,
                ],
                capture_output=True,
                text=True,
            )

            if result.returncode == 0:
                return json.loads(result.stdout)
            else:
                logger.error(f"Failed to get queue metrics: {result.stderr}")
                return {}

        except Exception as e:
            logger.error(f"Error getting queue metrics: {e}")
            return {}

    def scale_workers(self, worker_type: str, count: int) -> bool:
        """Scale specific worker type."""
        logger.info(f"Scaling {worker_type} workers to {count}...")

        try:
            subprocess.run(
                [
                    "docker-compose",
                    "-f",
                    self.compose_file,
                    "up",
                    "-d",
                    "--scale",
                    f"{worker_type}={count}",
                ],
                check=True,
            )

            logger.info(f"✓ {worker_type} scaled to {count}")
            return True

        except subprocess.CalledProcessError as e:
            logger.error(f"Failed to scale {worker_type}: {e}")
            return False

    def run_load_test(self, concurrent_users: int = 20, duration: int = 60) -> dict:
        """Run load test against P3 architecture."""
        logger.info(f"Running load test: {concurrent_users} users for {duration}s...")

        try:
            # Use Locust for load testing
            locust_file = "tests/load_test_locust.py"

            result = subprocess.run(
                [
                    "locust",
                    "-f",
                    locust_file,
                    "--host",
                    "http://localhost",
                    "--users",
                    str(concurrent_users),
                    "--spawn-rate",
                    "5",
                    "--run-time",
                    f"{duration}s",
                    "--headless",
                    "--html",
                    "load_test_report.html",
                ],
                capture_output=True,
                text=True,
            )

            if result.returncode == 0:
                logger.info("✓ Load test completed successfully")
                return {"status": "success", "output": result.stdout}
            else:
                logger.error(f"Load test failed: {result.stderr}")
                return {"status": "failed", "error": result.stderr}

        except Exception as e:
            logger.error(f"Error running load test: {e}")
            return {"status": "error", "error": str(e)}

    def monitor_performance(self, duration: int = 300) -> dict:
        """Monitor system performance for specified duration."""
        logger.info(f"Monitoring performance for {duration}s...")

        start_time = time.time()
        metrics_history = []

        while time.time() - start_time < duration:
            metrics = self.get_queue_metrics()
            metrics_history.append({"timestamp": time.time(), "metrics": metrics})

            logger.info(
                f"Workers: {metrics.get('workers', {}).get('total_workers', 0)}, "
                f"Active tasks: {metrics.get('workers', {}).get('active_tasks', 0)}"
            )

            time.sleep(30)  # Collect metrics every 30 seconds

        return {"status": "completed", "history": metrics_history}

    def cleanup(self):
        """Clean up P3 deployment."""
        logger.info("Cleaning up P3 deployment...")

        try:
            subprocess.run(["docker-compose", "-f", self.compose_file, "down", "-v"], check=True)

            logger.info("✓ P3 deployment cleaned up")

        except subprocess.CalledProcessError as e:
            logger.error(f"Cleanup failed: {e}")


def main():
    """Main deployment script."""
    import argparse

    parser = argparse.ArgumentParser(description="P3 Scaling Architecture Manager")
    parser.add_argument(
        "action",
        choices=["deploy", "status", "scale", "load-test", "monitor", "cleanup"],
        help="Action to perform",
    )
    parser.add_argument("--workers", type=int, help="Number of workers to scale to")
    parser.add_argument("--worker-type", type=str, help="Type of worker to scale")
    parser.add_argument("--users", type=int, default=20, help="Concurrent users for load test")
    parser.add_argument("--duration", type=int, default=60, help="Duration in seconds")

    args = parser.parse_args()

    manager = P3ScalingManager()

    if not manager.check_prerequisites():
        sys.exit(1)

    if args.action == "deploy":
        success = manager.deploy_p3_architecture()
        if success:
            logger.info("✓ P3 architecture deployed successfully")

            # Show initial metrics
            metrics = manager.get_queue_metrics()
            logger.info(f"Initial metrics: {json.dumps(metrics, indent=2)}")
        else:
            logger.error("❌ P3 architecture deployment failed")
            sys.exit(1)

    elif args.action == "status":
        manager.check_service_health()
        metrics = manager.get_queue_metrics()
        logger.info(f"Current metrics: {json.dumps(metrics, indent=2)}")

    elif args.action == "scale":
        if not args.workers or not args.worker_type:
            logger.error("❌ --workers and --worker-type required for scaling")
            sys.exit(1)

        success = manager.scale_workers(args.worker_type, args.workers)
        if not success:
            sys.exit(1)

    elif args.action == "load-test":
        result = manager.run_load_test(args.users, args.duration)
        logger.info(f"Load test result: {json.dumps(result, indent=2)}")

    elif args.action == "monitor":
        result = manager.monitor_performance(args.duration)
        logger.info(f"Monitoring completed: {len(result['history'])} data points collected")

    elif args.action == "cleanup":
        manager.cleanup()


if __name__ == "__main__":
    main()
