#!/usr/bin/env python3
"""Comprehensive Health Check Script for BharatMarket AI.

Validates backend health, frontend build, security posture, and performance metrics.

Usage:
    python scripts/health_check.py
    python scripts/health_check.py --verbose
    python scripts/health_check.py --skip-security
    python scripts/health_check.py --skip-performance

Exit Codes:
    0 - All checks passed (healthy)
    1 - One or more critical checks failed
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import subprocess
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx


@dataclass
class CheckResult:
    """Result of a single health check."""
    name: str
    status: str  # "pass", "fail", "skip", "warning"
    response_time_ms: Optional[float] = None
    details: Dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None


@dataclass
class HealthReport:
    """Complete health check report."""
    timestamp: str
    overall_status: str
    exit_code: int
    checks: Dict[str, Any]
    summary: Dict[str, int]


class HealthChecker:
    """Main health checker class."""

    def __init__(self, verbose: bool = False, api_url: str = "http://localhost:8000"):
        self.verbose = verbose
        self.api_url = api_url.rstrip("/")
        self.results: List[CheckResult] = []

    def log(self, message: str, level: str = "info") -> None:
        """Log message if verbose mode enabled."""
        if self.verbose or level in ("error", "warning"):
            prefix = {"error": "❌", "warning": "⚠️", "info": "ℹ️", "success": "✅"}.get(level, "ℹ️")
            print(f"{prefix} {message}", file=sys.stderr)

    async def check_api_health(self) -> CheckResult:
        """Check API health endpoint."""
        start = time.time()
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(5.0, connect=2.0)) as client:
                response = await client.get(f"{self.api_url}/health/ready")
                elapsed = (time.time() - start) * 1000

                if response.status_code == 200:
                    data = response.json()
                    return CheckResult(
                        name="api_health",
                        status="pass",
                        response_time_ms=round(elapsed, 2),
                        details={
                            "status": data.get("status"),
                            "simulation_mode": data.get("simulation_mode"),
                            "dependencies": data.get("dependencies"),
                        }
                    )
                else:
                    return CheckResult(
                        name="api_health",
                        status="fail",
                        response_time_ms=round(elapsed, 2),
                        error=f"HTTP {response.status_code}",
                    )
        except httpx.TimeoutException:
            return CheckResult(
                name="api_health",
                status="fail",
                error="Connection timeout (>5s)",
            )
        except Exception as e:
            return CheckResult(
                name="api_health",
                status="fail",
                error=str(e),
            )

    async def check_database(self) -> CheckResult:
        """Check database connectivity."""
        start = time.time()
        try:
            from config.settings import get_settings
            settings = get_settings()
            db_url = settings.database_url

            if db_url.startswith("postgres"):
                try:
                    import asyncpg
                    conn = await asyncpg.connect(dsn=db_url, timeout=3)
                    await conn.fetch("SELECT 1")
                    await conn.close()
                    elapsed = (time.time() - start) * 1000
                    return CheckResult(
                        name="database",
                        status="pass",
                        response_time_ms=round(elapsed, 2),
                        details={"type": "postgresql"},
                    )
                except ImportError:
                    return CheckResult(
                        name="database",
                        status="skip",
                        details={"type": "postgresql", "reason": "asyncpg not installed"},
                    )
            else:
                # SQLite check
                db_path = db_url.replace("sqlite:///", "")
                if Path(db_path).exists():
                    elapsed = (time.time() - start) * 1000
                    return CheckResult(
                        name="database",
                        status="pass",
                        response_time_ms=round(elapsed, 2),
                        details={"type": "sqlite"},
                    )
                return CheckResult(
                    name="database",
                    status="fail",
                    error=f"SQLite database not found: {db_path}",
                )
        except Exception as e:
            return CheckResult(
                name="database",
                status="fail",
                error=str(e),
            )

    async def check_redis(self) -> CheckResult:
        """Check Redis connection."""
        start = time.time()
        try:
            from backend.services.clients import get_redis_client
            client = get_redis_client()
            if not client:
                return CheckResult(
                    name="redis",
                    status="skip",
                    details={"reason": "Redis not configured"},
                )

            # Run sync ping with timeout so health check can't hang indefinitely.
            await asyncio.wait_for(asyncio.to_thread(client.ping), timeout=3.0)
            elapsed = (time.time() - start) * 1000
            return CheckResult(
                name="redis",
                status="pass",
                response_time_ms=round(elapsed, 2),
            )
        except asyncio.TimeoutError:
            return CheckResult(
                name="redis",
                status="fail",
                error="Redis ping timeout (>3s)",
            )
        except Exception as e:
            return CheckResult(
                name="redis",
                status="fail",
                error=str(e),
            )

    async def check_neo4j(self) -> CheckResult:
        """Check Neo4j availability."""
        start = time.time()
        try:
            from backend.services.clients import get_neo4j_driver
            driver = get_neo4j_driver()
            if not driver:
                return CheckResult(
                    name="neo4j",
                    status="skip",
                    details={"reason": "Neo4j not configured"},
                )

            def _neo4j_probe() -> None:
                with driver.session() as session:
                    session.run("RETURN 1").single()
            await asyncio.wait_for(asyncio.to_thread(_neo4j_probe), timeout=3.0)

            elapsed = (time.time() - start) * 1000
            return CheckResult(
                name="neo4j",
                status="pass",
                response_time_ms=round(elapsed, 2),
            )
        except asyncio.TimeoutError:
            return CheckResult(
                name="neo4j",
                status="skip",
                details={"reason": "Connection timeout (>3s)"},
            )
        except Exception as e:
            return CheckResult(
                name="neo4j",
                status="skip",
                details={"reason": f"Connection failed: {str(e)}"},
            )

    async def check_gemini_api(self) -> CheckResult:
        """Check Gemini API key validity."""
        start = time.time()
        try:
            from config.settings import get_settings
            settings = get_settings()
            api_key = settings.google_api_key

            if not api_key:
                return CheckResult(
                    name="gemini_api",
                    status="skip",
                    details={"reason": "GOOGLE_API_KEY not set"},
                )

            # Test with minimal request
            import google.generativeai as genai
            genai.configure(api_key=api_key)
            model = genai.GenerativeModel("gemini-1.5-flash")
            # Just count tokens to validate auth (cheaper than generating)
            response = model.count_tokens("test")

            elapsed = (time.time() - start) * 1000
            return CheckResult(
                name="gemini_api",
                status="pass",
                response_time_ms=round(elapsed, 2),
                details={"total_tokens": response.total_tokens},
            )
        except ImportError:
            return CheckResult(
                name="gemini_api",
                status="skip",
                details={"reason": "google-generativeai not installed"},
            )
        except Exception as e:
            return CheckResult(
                name="gemini_api",
                status="fail",
                error=f"API validation failed: {str(e)}",
            )

    def check_frontend_build(self) -> CheckResult:
        """Check Next.js build status."""
        try:
            frontend_dir = Path("frontend/next-app")
            build_dir = frontend_dir / ".next"
            build_id_file = build_dir / "BUILD_ID"

            if not build_dir.exists():
                return CheckResult(
                    name="frontend_build",
                    status="warning",
                    details={"reason": ".next directory not found - run 'npm run build'"},
                )

            if not build_id_file.exists():
                return CheckResult(
                    name="frontend_build",
                    status="warning",
                    details={"reason": "BUILD_ID not found - build may be incomplete"},
                )

            build_id = build_id_file.read_text().strip()
            return CheckResult(
                name="frontend_build",
                status="pass",
                details={"build_id": build_id[:8] + "..."},
            )
        except Exception as e:
            return CheckResult(
                name="frontend_build",
                status="fail",
                error=str(e),
            )

    def check_frontend_env(self) -> CheckResult:
        """Check frontend environment variables."""
        required_vars = [
            "NEXT_PUBLIC_API_URL",
            "NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY",
        ]

        missing = []
        for var in required_vars:
            if not os.getenv(var):
                missing.append(var)

        if missing:
            return CheckResult(
                name="frontend_env",
                status="warning",
                details={"missing_vars": missing},
            )

        return CheckResult(
            name="frontend_env",
            status="pass",
            details={"vars_checked": len(required_vars)},
        )

    async def check_frontend_api_connectivity(self) -> CheckResult:
        """Check frontend can reach backend API."""
        start = time.time()
        try:
            from config.settings import get_settings
            settings = get_settings()
            cors_origins = settings.cors_origins

            async with httpx.AsyncClient(timeout=httpx.Timeout(5.0, connect=2.0)) as client:
                # Test preflight
                response = await client.options(
                    f"{self.api_url}/api/v1/health",
                    headers={
                        "Origin": cors_origins[0] if cors_origins else "http://localhost:3000",
                        "Access-Control-Request-Method": "GET",
                    }
                )
                elapsed = (time.time() - start) * 1000

                cors_ok = response.status_code == 200 or response.status_code == 204

                return CheckResult(
                    name="frontend_api_connectivity",
                    status="pass",
                    response_time_ms=round(elapsed, 2),
                    details={"cors_ok": cors_ok},
                )
        except Exception as e:
            return CheckResult(
                name="frontend_api_connectivity",
                status="fail",
                error=str(e),
            )

    def check_bandit(self) -> CheckResult:
        """Run Bandit security scan."""
        try:
            result = subprocess.run(
                ["bandit", "-r", "backend/", "-f", "json", "-ll"],
                capture_output=True,
                text=True,
                timeout=60,
            )

            if result.returncode == 0:
                return CheckResult(
                    name="bandit",
                    status="pass",
                    details={"issues_found": 0},
                )

            # Parse output for severity
            output = json.loads(result.stdout) if result.stdout else {}
            results = output.get("results", [])
            high_severity = sum(1 for r in results if r.get("issue_severity") == "HIGH")
            medium_severity = sum(1 for r in results if r.get("issue_severity") == "MEDIUM")

            if high_severity > 0:
                return CheckResult(
                    name="bandit",
                    status="fail",
                    error=f"{high_severity} high severity issues found",
                    details={"high": high_severity, "medium": medium_severity},
                )

            return CheckResult(
                name="bandit",
                status="warning",
                details={"high": high_severity, "medium": medium_severity},
            )

        except FileNotFoundError:
            return CheckResult(
                name="bandit",
                status="skip",
                details={"reason": "bandit not installed"},
            )
        except subprocess.TimeoutExpired:
            return CheckResult(
                name="bandit",
                status="skip",
                details={"reason": "scan timeout"},
            )
        except Exception as e:
            return CheckResult(
                name="bandit",
                status="fail",
                error=str(e),
            )

    def check_pip_audit(self) -> CheckResult:
        """Run pip-audit for dependency vulnerabilities."""
        try:
            result = subprocess.run(
                ["pip-audit", "--format=json", "--desc"],
                capture_output=True,
                text=True,
                timeout=120,
            )

            output = json.loads(result.stdout) if result.stdout else {"vulnerabilities": []}
            vulns = output.get("vulnerabilities", [])

            critical = sum(1 for v in vulns if any(
                alias.get("id", "").startswith("CVE-") for alias in v.get("aliases", [])
            ))

            if critical > 0:
                return CheckResult(
                    name="pip_audit",
                    status="fail",
                    error=f"{critical} critical vulnerabilities found",
                    details={"total": len(vulns), "critical": critical},
                )

            return CheckResult(
                name="pip_audit",
                status="pass" if len(vulns) == 0 else "warning",
                details={"total": len(vulns), "critical": critical},
            )

        except FileNotFoundError:
            return CheckResult(
                name="pip_audit",
                status="skip",
                details={"reason": "pip-audit not installed"},
            )
        except subprocess.TimeoutExpired:
            return CheckResult(
                name="pip_audit",
                status="skip",
                details={"reason": "scan timeout"},
            )
        except Exception as e:
            return CheckResult(
                name="pip_audit",
                status="fail",
                error=str(e),
            )

    def check_secrets_in_logs(self) -> CheckResult:
        """Check for potential secrets in recent logs."""
        try:
            log_file = Path("logs/app.log")
            if not log_file.exists():
                return CheckResult(
                    name="secrets_scan",
                    status="skip",
                    details={"reason": "No log file found"},
                )

            patterns = [
                r"api[_-]?key\s*=\s*['\"][\w-]+",
                r"password\s*=\s*['\"][^'\"]+",
                r"secret\s*=\s*['\"][\w-]+",
                r"token\s*=\s*['\"][\w-]+",
            ]

            leaks = 0
            log_content = log_file.read_text()

            for pattern in patterns:
                matches = re.findall(pattern, log_content, re.IGNORECASE)
                leaks += len(matches)

            return CheckResult(
                name="secrets_scan",
                status="pass" if leaks == 0 else "fail",
                details={"potential_leaks": leaks},
            )

        except Exception as e:
            return CheckResult(
                name="secrets_scan",
                status="skip",
                details={"reason": str(e)},
            )

    async def check_api_performance(self) -> CheckResult:
        """Check API response time (p95 over 10 requests)."""
        times = []
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(5.0, connect=2.0)) as client:
                for _ in range(10):
                    start = time.time()
                    await client.get(f"{self.api_url}/health/live")
                    elapsed = (time.time() - start) * 1000
                    times.append(elapsed)
                    await asyncio.sleep(0.1)  # Small delay between requests

            times.sort()
            p95 = times[int(len(times) * 0.95)]

            return CheckResult(
                name="api_performance",
                status="pass" if p95 < 500 else "warning",
                response_time_ms=round(p95, 2),
                details={
                    "p95_ms": round(p95, 2),
                    "avg_ms": round(sum(times) / len(times), 2),
                    "min_ms": round(min(times), 2),
                    "max_ms": round(max(times), 2),
                }
            )
        except Exception as e:
            return CheckResult(
                name="api_performance",
                status="fail",
                error=str(e),
            )

    async def check_db_performance(self) -> CheckResult:
        """Check database query performance."""
        start = time.time()
        try:
            from config.settings import get_settings
            settings = get_settings()
            db_url = settings.database_url

            if db_url.startswith("postgres"):
                import asyncpg
                conn = await asyncpg.connect(dsn=db_url, timeout=3)
                await conn.fetch("SELECT 1")
                await conn.close()
            else:
                # SQLite - no async, just check file
                pass

            elapsed = (time.time() - start) * 1000
            return CheckResult(
                name="db_performance",
                status="pass" if elapsed < 100 else "warning",
                response_time_ms=round(elapsed, 2),
                details={"target_ms": 100},
            )
        except Exception as e:
            return CheckResult(
                name="db_performance",
                status="skip",
                details={"reason": str(e)},
            )

    async def run_all_checks(
        self,
        skip_security: bool = False,
        skip_performance: bool = False,
    ) -> HealthReport:
        """Run all health checks and generate report."""
        self.log("Starting health checks...", "info")

        # Backend checks
        self.log("Checking backend health...")
        backend_tasks = [
            self.check_api_health(),
            self.check_database(),
            self.check_redis(),
            self.check_neo4j(),
            self.check_gemini_api(),
        ]
        backend_results = await asyncio.gather(*backend_tasks)

        # Frontend checks
        self.log("Checking frontend build...")
        frontend_results = [
            self.check_frontend_build(),
            self.check_frontend_env(),
            await self.check_frontend_api_connectivity(),
        ]

        # Security checks
        security_results = []
        if not skip_security:
            self.log("Running security checks...")
            security_results = [
                self.check_bandit(),
                self.check_pip_audit(),
                self.check_secrets_in_logs(),
            ]

        # Performance checks
        performance_results = []
        if not skip_performance:
            self.log("Running performance checks...")
            performance_results = await asyncio.gather(
                self.check_api_performance(),
                self.check_db_performance(),
            )

        all_results = backend_results + frontend_results + security_results + list(performance_results)

        # Calculate summary
        total = len(all_results)
        passed = sum(1 for r in all_results if r.status == "pass")
        failed = sum(1 for r in all_results if r.status == "fail")
        skipped = sum(1 for r in all_results if r.status == "skip")
        warnings = sum(1 for r in all_results if r.status == "warning")
        critical = sum(1 for r in all_results if r.status == "fail")

        # Determine overall status
        if failed > 0:
            overall_status = "unhealthy"
            exit_code = 1
        elif warnings > 0:
            overall_status = "degraded"
            exit_code = 0
        else:
            overall_status = "healthy"
            exit_code = 0

        from datetime import timezone
        report = HealthReport(
            timestamp=datetime.now(timezone.utc).isoformat(),
            overall_status=overall_status,
            exit_code=exit_code,
            checks={
                "backend": {r.name: self._result_to_dict(r) for r in backend_results},
                "frontend": {r.name: self._result_to_dict(r) for r in frontend_results},
                "security": {r.name: self._result_to_dict(r) for r in security_results} if security_results else {},
                "performance": {r.name: self._result_to_dict(r) for r in performance_results} if performance_results else {},
            },
            summary={
                "total_checks": total,
                "passed": passed,
                "failed": failed,
                "skipped": skipped,
                "warnings": warnings,
                "critical_issues": critical,
            }
        )

        return report

    def _result_to_dict(self, result: CheckResult) -> Dict[str, Any]:
        """Convert CheckResult to dictionary."""
        return {
            "status": result.status,
            "response_time_ms": result.response_time_ms,
            "details": result.details,
            "error": result.error,
        }

    def print_summary(self, report: HealthReport) -> None:
        """Print human-readable summary to stderr."""
        print("\n" + "=" * 60, file=sys.stderr)
        print("HEALTH CHECK SUMMARY", file=sys.stderr)
        print("=" * 60, file=sys.stderr)

        status_emoji = {
            "healthy": "✅",
            "degraded": "⚠️",
            "unhealthy": "❌",
        }.get(report.overall_status, "❓")

        print(f"\nOverall Status: {status_emoji} {report.overall_status.upper()}", file=sys.stderr)
        print(f"Timestamp: {report.timestamp}", file=sys.stderr)

        print(f"\nSummary:", file=sys.stderr)
        print(f"  Total Checks: {report.summary['total_checks']}", file=sys.stderr)
        print(f"  ✅ Passed: {report.summary['passed']}", file=sys.stderr)
        print(f"  ❌ Failed: {report.summary['failed']}", file=sys.stderr)
        print(f"  ⚠️  Warnings: {report.summary['warnings']}", file=sys.stderr)
        print(f"  ⏭️  Skipped: {report.summary['skipped']}", file=sys.stderr)

        if report.summary['critical_issues'] > 0:
            print(f"\n⚠️  {report.summary['critical_issues']} critical issues found!", file=sys.stderr)

        print("\n" + "=" * 60, file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(
        description="Comprehensive health check for BharatMarket AI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    python scripts/health_check.py
    python scripts/health_check.py --verbose
    python scripts/health_check.py --skip-security
    python scripts/health_check.py --api-url http://api.example.com
        """
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Enable verbose output"
    )
    parser.add_argument(
        "--skip-security",
        action="store_true",
        help="Skip security scans (faster)"
    )
    parser.add_argument(
        "--skip-performance",
        action="store_true",
        help="Skip performance checks"
    )
    parser.add_argument(
        "--api-url",
        default="http://localhost:8000",
        help="Backend API URL (default: http://localhost:8000)"
    )

    args = parser.parse_args()

    # Ensure we're in the project root
    project_root = Path(__file__).parent.parent
    os.chdir(project_root)

    # Add backend to path for imports
    sys.path.insert(0, str(project_root))

    checker = HealthChecker(verbose=args.verbose, api_url=args.api_url)

    try:
        report = asyncio.run(checker.run_all_checks(
            skip_security=args.skip_security,
            skip_performance=args.skip_performance,
        ))

        # Output JSON to stdout
        print(json.dumps({
            "timestamp": report.timestamp,
            "overall_status": report.overall_status,
            "exit_code": report.exit_code,
            "checks": report.checks,
            "summary": report.summary,
        }, indent=2))

        # Print summary to stderr
        checker.print_summary(report)

        sys.exit(report.exit_code)

    except KeyboardInterrupt:
        print("\n⚠️  Health check interrupted", file=sys.stderr)
        sys.exit(130)
    except Exception as e:
        print(f"\n❌ Health check failed with error: {e}", file=sys.stderr)
        if args.verbose:
            import traceback
            traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
