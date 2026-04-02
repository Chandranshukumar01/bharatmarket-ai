"""
BharatMarket AI Optimizer — Kubernetes Client
=============================================
Provides robust methods to read deployment state and safely apply
resource/replica patches via the Kubernetes API.
"""

import logging
from kubernetes import client, config
from kubernetes.client.rest import ApiException
from config import TargetConfig

logger = logging.getLogger("Optimizer.KubeClient")

class KubeClient:
    def __init__(self, target_config: TargetConfig):
        self.target = target_config
        try:
            # Try in-cluster config first (production)
            config.load_incluster_config()
            logger.info("Loaded in-cluster Kubernetes configuration.")
        except config.ConfigException:
            # Fallback to local kubeconfig (development)
            try:
                config.load_kube_config()
                logger.info("Loaded local Kubernetes configuration.")
            except Exception as e:
                logger.error(f"Failed to load any Kube config: {e}")
                raise
        
        self.apps_api = client.AppsV1Api()
        self.core_api = client.CoreV1Api()
        
    def get_deployment_state(self) -> dict:
        """Fetch current replicas and container resource definitions."""
        try:
            deployment = self.apps_api.read_namespaced_deployment(
                name=self.target.deployment_name,
                namespace=self.target.namespace
            )
            
            replicas = deployment.spec.replicas
            
            # Find the target container
            container = next(
                (c for c in deployment.spec.template.spec.containers 
                 if c.name == self.target.container_name), 
                None
            )
            
            if not container:
                raise ValueError(f"Container '{self.target.container_name}' not found.")
                
            resources = container.resources
            requests = resources.requests or {}
            limits = resources.limits or {}
            
            state = {
                "replicas": replicas,
                "cpu_request": requests.get("cpu", "0m"),
                "memory_request": requests.get("memory", "0Mi"),
                "cpu_limit": limits.get("cpu", "0m"),
                "memory_limit": limits.get("memory", "0Mi")
            }
            logger.debug(f"Current Deployment State: {state}")
            return state
            
        except ApiException as e:
            logger.error(f"Failed to read deployment: {e}")
            raise
            
    def patch_deployment(self, 
                         replicas: int = None, 
                         cpu_request: str = None, 
                         memory_request: str = None,
                         cpu_limit: str = None,
                         memory_limit: str = None) -> bool:
        """
        Safely patch the target deployment with new values.
        Only fields that are explicitly provided will be patched.
        """
        patch_body = {"spec": {}}
        
        if replicas is not None:
            # Enforce guardrails
            safe_replicas = max(self.target.min_replicas, min(replicas, self.target.max_replicas))
            patch_body["spec"]["replicas"] = safe_replicas
            
        # Build resource patch if requested
        if any([cpu_request, memory_request, cpu_limit, memory_limit]):
            resources_patch = {"requests": {}, "limits": {}}
            
            if cpu_request: resources_patch["requests"]["cpu"] = cpu_request
            if memory_request: resources_patch["requests"]["memory"] = memory_request
            if cpu_limit: resources_patch["limits"]["cpu"] = cpu_limit
            if memory_limit: resources_patch["limits"]["memory"] = memory_limit
            
            # Clean empty dicts
            resources_patch = {k: v for k, v in resources_patch.items() if v}
            
            template_patch = {
                "spec": {
                    "containers": [{
                        "name": self.target.container_name,
                        "resources": resources_patch
                    }]
                }
            }
            patch_body["spec"]["template"] = template_patch

        if not patch_body.get("spec"):
            logger.info("Empty patch requested, skipping.")
            return True
            
        try:
            logger.info(f"Applying patch to {self.target.deployment_name}: {patch_body}")
            self.apps_api.patch_namespaced_deployment(
                name=self.target.deployment_name,
                namespace=self.target.namespace,
                body=patch_body
            )
            return True
        except ApiException as e:
            logger.error(f"Failed to patch deployment: {e.body}")
            return False

# Utility functions for resource parsing
def parse_k8s_cpu(cpu_str: str) -> int:
    """Convert K8s CPU string (e.g., '500m', '1') to millicores (int)."""
    if not cpu_str: return 0
    if cpu_str.endswith('m'):
        return int(cpu_str[:-1])
    # Floating point CPUs (e.g. '0.5' -> 500m)
    return int(float(cpu_str) * 1000)

def parse_k8s_memory(mem_str: str) -> int:
    """Convert K8s Memory string (e.g., '512Mi', '1Gi') to MiB (int)."""
    if not mem_str: return 0
    mem_str = mem_str.upper()
    if mem_str.endswith('MI'):
        return int(mem_str[:-2])
    if mem_str.endswith('GI'):
        return int(mem_str[:-2]) * 1024
    if mem_str.endswith('G'):
        return int(float(mem_str[:-1]) * 1000 / 1.048576) # Approx conversion
    if mem_str.endswith('M'):
        return int(float(mem_str[:-1]) / 1.048576)
    # Assume bytes
    return int(mem_str) // (1024 * 1024)

def format_k8s_cpu(millicores: int) -> str:
    """Convert millicores to K8s string format."""
    return f"{int(millicores)}m"

def format_k8s_memory(mib: int) -> str:
    """Convert MiB to K8s string format."""
    return f"{int(mib)}Mi"
