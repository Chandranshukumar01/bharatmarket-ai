#!/usr/bin/env python3
"""
P4 Enterprise Validation Runner

Orchestrates all critical enterprise validation layers:
- Load & Stress Testing
- Chaos Engineering
- SLA Validation
- Integration & Contract Testing
- Cost Guardrail Testing

This is the definitive enterprise readiness validation.
"""

import asyncio
import json
import logging
import subprocess
import sys
import time
from dataclasses import dataclass
from typing import Any

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class ValidationResult:
    """Result of an enterprise validation test."""

    test_name: str
    status: str  # PASS, FAIL, SKIP
    duration: float
    metrics: dict[str, Any]
    details: str
    critical: bool = True


class EnterpriseValidationRunner:
    """Enterprise validation orchestrator for P4 architecture."""

    def __init__(self):
        self.results: list[ValidationResult] = []
        self.start_time = time.time()

        # Test configuration
        self.test_suite = {
            "load_stress": {
                "script": "tests/enterprise/load_stress_test.py",
                "scenarios": ["sustained", "spike", "backlog"],
                "critical": True,
                "description": "Proves 1000+ users claim",
            },
            "chaos_engineering": {
                "script": "tests/enterprise/chaos_engineering.py",
                "scenarios": ["worker_kill", "redis_latency", "queue_delay"],
                "critical": True,
                "description": "Validates resilience under failure",
            },
            "sla_validation": {
                "script": "tests/enterprise/sla_validation.py",
                "scenarios": ["gold", "platinum"],
                "critical": True,
                "description": "Proves SLA guarantees under load",
            },
            "integration_testing": {
                "script": "tests/enterprise/integration_contract.py",
                "scenarios": ["api_worker_contract", "queue_schema", "idempotency"],
                "critical": True,
                "description": "Validates service interactions",
            },
            "cost_guardrail": {
                "script": "tests/enterprise/cost_guardrail.py",
                "scenarios": ["budget_exhaustion", "cost_spike", "cache_miss_storm"],
                "critical": False,
                "description": "Validates cost controls",
            },
        }

    async def run_test_suite(
        self, test_name: str, scenarios: list[str] = None
    ) -> list[ValidationResult]:
        """Run a specific test suite with given scenarios."""
        test_config = self.test_suite.get(test_name)
        if not test_config:
            raise ValueError(f"Unknown test suite: {test_name}")

        results = []

        for scenario in scenarios or test_config["scenarios"]:
            logger.info(f"🔄 Running {test_name}:{scenario}...")

            start_time = time.time()

            try:
                # Run the test script
                cmd = [sys.executable, test_config["script"], "--scenario", scenario]

                result = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    timeout=1800,  # 30 minutes timeout
                )

                duration = time.time() - start_time

                # Parse results (simplified - in real implementation would parse structured output)
                if result.returncode == 0:
                    status = "PASS"
                    details = "Test completed successfully"
                    metrics = self._parse_test_output(result.stdout)
                else:
                    status = "FAIL"
                    details = f"Test failed: {result.stderr[:200]}"
                    metrics = {"error": result.stderr}

                results.append(
                    ValidationResult(
                        test_name=f"{test_name}:{scenario}",
                        status=status,
                        duration=duration,
                        metrics=metrics,
                        details=details,
                        critical=test_config["critical"],
                    )
                )

            except subprocess.TimeoutExpired:
                results.append(
                    ValidationResult(
                        test_name=f"{test_name}:{scenario}",
                        status="FAIL",
                        duration=time.time() - start_time,
                        metrics={"timeout": True},
                        details="Test timed out after 30 minutes",
                        critical=test_config["critical"],
                    )
                )

            except Exception as e:
                results.append(
                    ValidationResult(
                        test_name=f"{test_name}:{scenario}",
                        status="FAIL",
                        duration=time.time() - start_time,
                        metrics={"exception": str(e)},
                        details=f"Test execution error: {str(e)}",
                        critical=test_config["critical"],
                    )
                )

        return results

    def _parse_test_output(self, output: str) -> dict[str, Any]:
        """Parse test output to extract metrics."""
        metrics = {}

        # Extract common metrics from output
        lines = output.split("\n")
        for line in lines:
            if "Requests/Second:" in line:
                try:
                    metrics["rps"] = float(line.split(":")[-1].strip())
                except:
                    pass
            elif "P95 Response Time:" in line:
                try:
                    metrics["p95_response_time"] = float(
                        line.split(":")[-1].replace("s", "").strip()
                    )
                except:
                    pass
            elif "Error Rate:" in line:
                try:
                    metrics["error_rate"] = float(line.split(":")[-1].replace("%", "").strip())
                except:
                    pass
            elif "Recovery Time:" in line:
                try:
                    metrics["recovery_time"] = float(line.split(":")[-1].replace("s", "").strip())
                except:
                    pass

        return metrics

    async def run_critical_validation(self) -> dict[str, Any]:
        """Run only critical validation tests."""
        logger.info("🚀 Running CRITICAL enterprise validation...")

        critical_tests = [
            "load_stress",
            "chaos_engineering",
            "sla_validation",
            "integration_testing",
        ]

        for test_name in critical_tests:
            try:
                results = await self.run_test_suite(test_name)
                self.results.extend(results)
            except Exception as e:
                logger.error(f"❌ Failed to run {test_name}: {e}")
                self.results.append(
                    ValidationResult(
                        test_name=test_name,
                        status="FAIL",
                        duration=0,
                        metrics={"error": str(e)},
                        details=f"Suite execution failed: {str(e)}",
                        critical=True,
                    )
                )

        return self._generate_summary()

    async def run_full_validation(self) -> dict[str, Any]:
        """Run complete enterprise validation suite."""
        logger.info("🔥 Running FULL enterprise validation suite...")

        for test_name in self.test_suite.keys():
            try:
                results = await self.run_test_suite(test_name)
                self.results.extend(results)
            except Exception as e:
                logger.error(f"❌ Failed to run {test_name}: {e}")
                self.results.append(
                    ValidationResult(
                        test_name=test_name,
                        status="FAIL",
                        duration=0,
                        metrics={"error": str(e)},
                        details=f"Suite execution failed: {str(e)}",
                        critical=self.test_suite[test_name]["critical"],
                    )
                )

        return self._generate_summary()

    def _generate_summary(self) -> dict[str, Any]:
        """Generate validation summary report."""
        total_tests = len(self.results)
        passed_tests = sum(1 for r in self.results if r.status == "PASS")
        failed_tests = sum(1 for r in self.results if r.status == "FAIL")
        critical_failed = sum(1 for r in self.results if r.status == "FAIL" and r.critical)

        # Calculate overall metrics
        total_duration = time.time() - self.start_time

        # Extract key metrics
        load_metrics = {}
        chaos_metrics = {}
        sla_metrics = {}

        for result in self.results:
            if "load_stress" in result.test_name:
                load_metrics[result.test_name] = result.metrics
            elif "chaos_engineering" in result.test_name:
                chaos_metrics[result.test_name] = result.metrics
            elif "sla_validation" in result.test_name:
                sla_metrics[result.test_name] = result.metrics

        summary = {
            "execution_time": total_duration,
            "total_tests": total_tests,
            "passed_tests": passed_tests,
            "failed_tests": failed_tests,
            "critical_failures": critical_failed,
            "success_rate": (passed_tests / total_tests * 100) if total_tests > 0 else 0,
            "enterprise_ready": critical_failed == 0 and passed_tests > 0,
            "load_metrics": load_metrics,
            "chaos_metrics": chaos_metrics,
            "sla_metrics": sla_metrics,
            "detailed_results": [
                {
                    "test": r.test_name,
                    "status": r.status,
                    "duration": r.duration,
                    "critical": r.critical,
                    "details": r.details,
                    "metrics": r.metrics,
                }
                for r in self.results
            ],
        }

        return summary

    def print_summary(self, summary: dict[str, Any]):
        """Print comprehensive validation summary."""
        print("\n🏁 P4 ENTERPRISE VALIDATION SUMMARY")
        print("=" * 80)

        print(f"Execution Time: {summary['execution_time']:.2f}s")
        print(f"Total Tests: {summary['total_tests']}")
        print(f"Passed: {summary['passed_tests']}")
        print(f"Failed: {summary['failed_tests']}")
        print(f"Critical Failures: {summary['critical_failures']}")
        print(f"Success Rate: {summary['success_rate']:.1f}%")

        print("\n🎯 ENTERPRISE READINESS ASSESSMENT")
        if summary["enterprise_ready"]:
            print("✅ ENTERPRISE-READY: System passed all critical validations")
            print("🚀 Ready for production deployment with confidence")
        else:
            print("❌ NOT ENTERPRISE-READY: Critical failures found")
            print("🔧 Address critical issues before production deployment")

        print("\n📊 VALIDATION BREAKDOWN")

        # Load & Stress Testing
        print("\n💪 LOAD & STRESS TESTING")
        load_passed = sum(
            1
            for r in summary["detailed_results"]
            if "load_stress" in r["test"] and r["status"] == "PASS"
        )
        load_total = sum(1 for r in summary["detailed_results"] if "load_stress" in r["test"])
        print(
            f"Status: {'✅ PASS' if load_passed == load_total else '❌ FAIL'} ({load_passed}/{load_total})"
        )

        if summary["load_metrics"]:
            for test, metrics in summary["load_metrics"].items():
                if "rps" in metrics:
                    print(f"  {test}: {metrics['rps']:.1f} RPS")
                if "p95_response_time" in metrics:
                    print(f"  {test}: P95 {metrics['p95_response_time']:.3f}s")

        # Chaos Engineering
        print("\n🔥 CHAOS ENGINEERING")
        chaos_passed = sum(
            1
            for r in summary["detailed_results"]
            if "chaos_engineering" in r["test"] and r["status"] == "PASS"
        )
        chaos_total = sum(
            1 for r in summary["detailed_results"] if "chaos_engineering" in r["test"]
        )
        print(
            f"Status: {'✅ RESILIENT' if chaos_passed == chaos_total else '❌ NOT RESILIENT'} ({chaos_passed}/{chaos_total})"
        )

        if summary["chaos_metrics"]:
            for test, metrics in summary["chaos_metrics"].items():
                if "recovery_time" in metrics:
                    print(f"  {test}: Recovery {metrics['recovery_time']:.1f}s")

        # SLA Validation
        print("\n🎯 SLA VALIDATION")
        sla_passed = sum(
            1
            for r in summary["detailed_results"]
            if "sla_validation" in r["test"] and r["status"] == "PASS"
        )
        sla_total = sum(1 for r in summary["detailed_results"] if "sla_validation" in r["test"])
        print(
            f"Status: {'✅ COMPLIANT' if sla_passed == sla_total else '❌ NON-COMPLIANT'} ({sla_passed}/{sla_total})"
        )

        # Failed Tests Details
        if summary["critical_failures"] > 0:
            print("\n❌ CRITICAL FAILURES (Must Fix)")
            for result in summary["detailed_results"]:
                if result["status"] == "FAIL" and result["critical"]:
                    print(f"  {result['test']}: {result['details']}")

        print("\n📈 PRODUCTION CONFIDENCE LEVEL")
        confidence_score = (summary["success_rate"] * 0.7) if summary["enterprise_ready"] else 0

        if confidence_score >= 90:
            print("🟢 HIGH CONFIDENCE (90%+): Ready for production")
        elif confidence_score >= 70:
            print("🟡 MEDIUM CONFIDENCE (70-89%): Production with monitoring")
        elif confidence_score >= 50:
            print("🟠 LOW CONFIDENCE (50-69%): Staging deployment only")
        else:
            print("🔴 VERY LOW CONFIDENCE (<50%): Not production-ready")

        return confidence_score


async def main():
    """Main enterprise validation entry point."""
    import argparse

    parser = argparse.ArgumentParser(description="P4 Enterprise Validation Runner")
    parser.add_argument(
        "--mode",
        choices=["critical", "full", "load", "chaos", "sla"],
        default="critical",
        help="Validation mode",
    )
    parser.add_argument("--scenarios", nargs="+", help="Specific scenarios to run")
    parser.add_argument("--output", help="Output file for results (JSON)")

    args = parser.parse_args()

    runner = EnterpriseValidationRunner()

    print("🚀 P4 Enterprise Validation Runner")
    print("Definitive production readiness validation")
    print("=" * 80)

    try:
        if args.mode == "critical":
            summary = await runner.run_critical_validation()
        elif args.mode == "full":
            summary = await runner.run_full_validation()
        elif args.mode in ["load", "chaos", "sla"]:
            summary = await runner.run_test_suite(f"{args.mode}_testing", args.scenarios)
            summary = runner._generate_summary()
        else:
            raise ValueError(f"Unknown mode: {args.mode}")

        # Print summary
        confidence_score = runner.print_summary(summary)

        # Save results if requested
        if args.output:
            with open(args.output, "w") as f:
                json.dump(summary, f, indent=2)
            print(f"\n💾 Results saved to {args.output}")

        # Exit with appropriate code
        sys.exit(0 if summary["enterprise_ready"] else 1)

    except KeyboardInterrupt:
        print("\n⚠️ Validation interrupted by user")
        sys.exit(2)
    except Exception as e:
        print(f"\n❌ Validation failed: {e}")
        sys.exit(3)


if __name__ == "__main__":
    asyncio.run(main())
