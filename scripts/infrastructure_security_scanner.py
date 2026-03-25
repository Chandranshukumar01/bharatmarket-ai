"""Infrastructure security scanning and validation."""

import yaml
import json
from typing import Dict, List, Any
from pathlib import Path
from dataclasses import dataclass
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class Severity(Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


@dataclass
class SecurityIssue:
    severity: Severity
    category: str
    message: str
    file: str
    line: int = 0


class InfrastructureSecurityScanner:
    """Scan infrastructure files for security issues."""
    
    def __init__(self, project_root: str = "."):
        self.project_root = Path(project_root)
        self.issues: List[SecurityIssue] = []
    
    def scan_dockerfile(self) -> List[SecurityIssue]:
        """Scan Dockerfile for security issues."""
        dockerfile_path = self.project_root / "Dockerfile"
        if not dockerfile_path.exists():
            return []
        
        with open(dockerfile_path, "r") as f:
            content = f.read()
            lines = content.split("\n")
        
        issues = []
        
        for i, line in enumerate(lines, 1):
            # Check for root user
            if "USER root" in line or ("USER" in line and "root" in line.lower()):
                issues.append(SecurityIssue(
                    severity=Severity.HIGH,
                    category="privilege",
                    message="Container running as root user",
                    file="Dockerfile",
                    line=i
                ))
            
            # Check for hardcoded secrets
            if any(pattern in line.upper() for pattern in ["PASSWORD", "SECRET", "API_KEY", "TOKEN"]):
                if "=" in line and self._looks_like_hardcoded_secret(line):
                    issues.append(SecurityIssue(
                        severity=Severity.CRITICAL,
                        category="secrets",
                        message="Potential hardcoded secret detected",
                        file="Dockerfile",
                        line=i
                    ))
            
            # Check for latest tag
            if ":latest" in line:
                issues.append(SecurityIssue(
                    severity=Severity.MEDIUM,
                    category="versioning",
                    message="Using 'latest' tag instead of specific version",
                    file="Dockerfile",
                    line=i
                ))
        
        return issues
    
    def scan_docker_compose(self) -> List[SecurityIssue]:
        """Scan docker-compose.yml for security issues."""
        compose_path = self.project_root / "docker-compose.yml"
        if not compose_path.exists():
            return []
        
        with open(compose_path, "r") as f:
            try:
                compose = yaml.safe_load(f)
            except yaml.YAMLError as exc:
                logger.error("Failed to parse docker-compose.yml: %s", exc)
                return []
        
        issues = []
        
        services = compose.get("services", {})
        for service_name, service_config in services.items():
            # Check for default passwords
            env = service_config.get("environment", {})
            if isinstance(env, dict):
                for key, value in env.items():
                    if any(pattern in key.upper() for pattern in ["PASSWORD", "SECRET"]):
                        if isinstance(value, str) and ("change_me" in value.lower() or "default" in value.lower() or len(value) < 8):
                            issues.append(SecurityIssue(
                                severity=Severity.HIGH,
                                category="credentials",
                                message=f"Service {service_name} has weak/default password",
                                file="docker-compose.yml"
                            ))
            
            # Check for exposed ports without IP binding
            ports = service_config.get("ports", [])
            for port in ports:
                if isinstance(port, str) and not port.startswith("127.0.0.1"):
                    issues.append(SecurityIssue(
                        severity=Severity.MEDIUM,
                        category="network",
                        message=f"Service {service_name} port exposed to all interfaces",
                        file="docker-compose.yml"
                    ))
        
        return issues

    @staticmethod
    def _looks_like_hardcoded_secret(line: str) -> bool:
        """Detect inline secret assignments while ignoring env references/placeholders."""
        key, _, value = line.partition("=")
        if not _:
            return False
        value = value.strip().strip('"').strip("'")
        if not value:
            return False
        # Safe patterns: env interpolation and common placeholders.
        if value.startswith("${") and value.endswith("}"):
            return False
        safe_placeholders = {
            "changeme",
            "change_me",
            "replace_me",
            "your_secret_here",
            "your_api_key_here",
        }
        if value.lower() in safe_placeholders:
            return False
        return True
    
    def scan_github_workflows(self) -> List[SecurityIssue]:
        """Scan GitHub Actions workflows for security issues."""
        workflows_dir = self.project_root / ".github" / "workflows"
        if not workflows_dir.exists():
            return []
        
        issues = []
        
        for workflow_file in workflows_dir.glob("*.yml"):
            with open(workflow_file, "r") as f:
                try:
                    workflow = yaml.safe_load(f)
                except yaml.YAMLError:
                    continue
            
            jobs = workflow.get("jobs", {})
            for job_name, job_config in jobs.items():
                steps = job_config.get("steps", [])
                for step in steps:
                    uses = step.get("uses", "")
                    
                    # Check for unpinned actions
                    if uses and "@" in uses:
                        ref = uses.split("@")[-1]
                        if ref in ["main", "master", "latest"]:
                            issues.append(SecurityIssue(
                                severity=Severity.MEDIUM,
                                category="supply-chain",
                                message=f"Unpinned action reference: {uses}",
                                file=str(workflow_file)
                            ))
                    
                    # Check for secrets in env
                    env = step.get("env", {})
                    for key, value in env.items():
                        if isinstance(value, str) and not value.startswith("${{"):
                            if any(pattern in key.upper() for pattern in ["PASSWORD", "SECRET", "KEY", "TOKEN"]):
                                issues.append(SecurityIssue(
                                    severity=Severity.CRITICAL,
                                    category="secrets",
                                    message=f"Hardcoded secret in workflow: {key}",
                                    file=str(workflow_file)
                                ))
        
        return issues
    
    def generate_report(self) -> Dict[str, Any]:
        """Generate comprehensive security scan report."""
        self.issues = []
        
        self.issues.extend(self.scan_dockerfile())
        self.issues.extend(self.scan_docker_compose())
        self.issues.extend(self.scan_github_workflows())
        
        by_severity = {
            "critical": len([i for i in self.issues if i.severity == Severity.CRITICAL]),
            "high": len([i for i in self.issues if i.severity == Severity.HIGH]),
            "medium": len([i for i in self.issues if i.severity == Severity.MEDIUM]),
            "low": len([i for i in self.issues if i.severity == Severity.LOW])
        }
        
        return {
            "total_issues": len(self.issues),
            "by_severity": by_severity,
            "issues": [
                {
                    "severity": i.severity.value,
                    "category": i.category,
                    "message": i.message,
                    "file": i.file,
                    "line": i.line
                }
                for i in self.issues
            ],
            "recommendations": self._generate_recommendations()
        }
    
    def _generate_recommendations(self) -> List[str]:
        """Generate security recommendations."""
        recs = []
        
        critical_count = len([i for i in self.issues if i.severity == Severity.CRITICAL])
        if critical_count > 0:
            recs.append(f"URGENT: Fix {critical_count} critical security issues immediately")
        
        if any(i.category == "secrets" for i in self.issues):
            recs.append("Use environment variables or secret management for all credentials")
        
        if any(i.category == "privilege" for i in self.issues):
            recs.append("Run containers as non-root user")
        
        recs.append("Implement infrastructure as code scanning in CI/CD")
        recs.append("Use Trivy for container image scanning")
        
        return recs


def run_infrastructure_security_scan() -> Dict:
    """Run infrastructure security scan."""
    scanner = InfrastructureSecurityScanner()
    return scanner.generate_report()
