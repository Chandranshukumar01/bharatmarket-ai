#!/usr/bin/env python3
"""Production Smoke Test for BharatMarket AI.

Quick validation that deployed services are working correctly.
Run this after deployment to verify everything is operational.

Usage:
    python scripts/smoke_test.py
    python scripts/smoke_test.py --api-url https://api.example.com
    python scripts/smoke_test.py --verbose
"""

import argparse
import sys
import time
from typing import List, Tuple

import requests


class SmokeTest:
    """Production smoke test runner."""

    def __init__(self, api_url: str, verbose: bool = False):
        self.api_url = api_url.rstrip("/")
        self.verbose = verbose
        self.passed = 0
        self.failed = 0

    def log(self, message: str, level: str = "info") -> None:
        """Log message if verbose."""
        if self.verbose or level == "error":
            prefix = {"error": "❌", "success": "✅", "info": "ℹ️"}.get(level, "ℹ️")
            print(f"{prefix} {message}")

    def test_endpoint(
        self,
        method: str,
        endpoint: str,
        expected_status: int,
        timeout: int = 10
    ) -> bool:
        """Test a single endpoint."""
        url = f"{self.api_url}{endpoint}"
        start = time.time()

        try:
            if method == "GET":
                response = requests.get(url, timeout=timeout)
            elif method == "POST":
                response = requests.post(url, timeout=timeout)
            elif method == "OPTIONS":
                response = requests.options(url, timeout=timeout)
            else:
                self.log(f"Unsupported method: {method}", "error")
                return False

            elapsed = (time.time() - start) * 1000

            if response.status_code == expected_status:
                self.log(f"{method} {endpoint}: {response.status_code} ({elapsed:.0f}ms)", "success")
                self.passed += 1
                return True
            else:
                self.log(
                    f"{method} {endpoint}: {response.status_code} (expected {expected_status})",
                    "error"
                )
                self.failed += 1
                return False

        except requests.Timeout:
            self.log(f"{method} {endpoint}: Timeout (> {timeout}s)", "error")
            self.failed += 1
            return False
        except Exception as e:
            self.log(f"{method} {endpoint}: {str(e)}", "error")
            self.failed += 1
            return False

    def run_tests(self) -> bool:
        """Run all smoke tests."""
        print(f"🧪 Smoke Testing: {self.api_url}")
        print("=" * 50)

        tests: List[Tuple[str, str, int]] = [
            # Basic health
            ("GET", "/health", 200),
            ("GET", "/docs", 200),
            ("GET", "/openapi.json", 200),

            # API health
            ("GET", "/api/v1/search/health", 200),

            # CORS preflight
            ("OPTIONS", "/api/v1/health", 200),

            # Campaign endpoints (OPTIONS only - no auth needed)
            ("OPTIONS", "/api/v1/campaigns", 200),

            # Analytics
            ("OPTIONS", "/api/v1/analytics", 200),
        ]

        for method, endpoint, expected in tests:
            self.test_endpoint(method, endpoint, expected)

        print("=" * 50)
        print(f"Results: {self.passed} passed, {self.failed} failed")

        return self.failed == 0


def main():
    parser = argparse.ArgumentParser(description="Production Smoke Test")
    parser.add_argument(
        "--api-url",
        default="https://bharatmarket-api.onrender.com",
        help="API base URL"
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="Verbose output")

    args = parser.parse_args()

    tester = SmokeTest(api_url=args.api_url, verbose=args.verbose)
    success = tester.run_tests()

    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
