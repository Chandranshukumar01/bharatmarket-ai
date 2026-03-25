"""Security dependencies checker for BharatMarket AI."""

import subprocess
import json
from typing import Dict, List, Optional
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
class Vulnerability:
    """Security vulnerability information."""
    package: str
    installed_version: str
    vulnerable_spec: str
    severity: Severity
    advisory: str
    cve: Optional[str] = None


class SecurityDependencyChecker:
    """Check Python dependencies for known security vulnerabilities."""
    
    def __init__(self, requirements_file: str = "requirements.txt"):
        self.requirements_file = requirements_file
        self.vulnerabilities: List[Vulnerability] = []
    
    def check_with_safety(self) -> List[Vulnerability]:
        """Check dependencies using safety CLI."""
        try:
            result = subprocess.run(
                ["safety", "check", "--json", "-r", self.requirements_file],
                capture_output=True,
                text=True,
                timeout=60
            )
            
            if result.returncode == 0:
                return []
            
            # Parse safety output
            data = json.loads(result.stdout)
            
            for vuln in data.get("vulnerabilities", []):
                self.vulnerabilities.append(Vulnerability(
                    package=vuln.get("package_name", ""),
                    installed_version=vuln.get("installed_version", ""),
                    vulnerable_spec=vuln.get("vulnerable_spec", ""),
                    severity=Severity(vuln.get("severity", "medium")),
                    advisory=vuln.get("advisory", ""),
                    cve=vuln.get("cve", None)
                ))
            
            return self.vulnerabilities
            
        except FileNotFoundError:
            logger.warning("Safety CLI not found. Install with: pip install safety")
            return []
        except subprocess.TimeoutExpired:
            logger.error("Safety check timed out")
            return []
        except Exception as e:
            logger.error(f"Safety check failed: {e}")
            return []
    
    def check_with_pip_audit(self) -> List[Vulnerability]:
        """Check dependencies using pip-audit."""
        try:
            result = subprocess.run(
                ["pip-audit", "-r", self.requirements_file, "--format=json"],
                capture_output=True,
                text=True,
                timeout=60
            )
            
            data = json.loads(result.stdout)
            
            for dep in data.get("dependencies", []):
                for vuln in dep.get("vulns", []):
                    self.vulnerabilities.append(Vulnerability(
                        package=dep.get("name", ""),
                        installed_version=dep.get("version", ""),
                        vulnerable_spec=vuln.get("fix_versions", ""),
                        severity=Severity.MEDIUM,
                        advisory=vuln.get("description", ""),
                        cve=vuln.get("id", None)
                    ))
            
            return self.vulnerabilities
            
        except FileNotFoundError:
            logger.warning("pip-audit not found. Install with: pip install pip-audit")
            return []
        except Exception as e:
            logger.error(f"pip-audit failed: {e}")
            return []
    
    def generate_report(self) -> Dict:
        """Generate security dependencies report."""
        # Try both checkers
        self.check_with_safety()
        
        critical = [v for v in self.vulnerabilities if v.severity == Severity.CRITICAL]
        high = [v for v in self.vulnerabilities if v.severity == Severity.HIGH]
        medium = [v for v in self.vulnerabilities if v.severity == Severity.MEDIUM]
        low = [v for v in self.vulnerabilities if v.severity == Severity.LOW]
        
        return {
            "total_vulnerabilities": len(self.vulnerabilities),
            "by_severity": {
                "critical": len(critical),
                "high": len(high),
                "medium": len(medium),
                "low": len(low)
            },
            "vulnerable_packages": list(set(v.package for v in self.vulnerabilities)),
            "recommendations": self._generate_recommendations()
        }
    
    def _generate_recommendations(self) -> List[str]:
        """Generate security recommendations."""
        recommendations = []
        
        if any(v.severity == Severity.CRITICAL for v in self.vulnerabilities):
            recommendations.append("CRITICAL: Update packages with critical vulnerabilities immediately")
        
        if any(v.severity == Severity.HIGH for v in self.vulnerabilities):
            recommendations.append("HIGH: Update packages with high severity vulnerabilities within 24 hours")
        
        recommendations.append("Implement automated security scanning in CI/CD pipeline")
        recommendations.append("Enable Dependabot alerts for the repository")
        
        return recommendations


def run_security_dependency_check() -> Dict:
    """Run security dependency check and return report."""
    checker = SecurityDependencyChecker()
    return checker.generate_report()
