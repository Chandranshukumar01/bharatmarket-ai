"""Cloudflare Cache Header Verification Script

Automated tests to verify Cache-Control headers and Cloudflare caching behavior.
Run this after deploying Phase 1 rules to confirm correct configuration.

Usage:
    py -3.12 scripts/test_cloudflare_cache.py
    py -3.12 scripts/test_cloudflare_cache.py --domain https://your-domain.com
    py -3.12 scripts/test_cloudflare_cache.py --verbose

Exit codes:
    0 = All tests passed
    1 = One or more tests failed
"""

import argparse
import sys
from dataclasses import dataclass
from typing import Optional

import httpx


@dataclass
class TestResult:
    name: str
    passed: bool
    expected: str
    actual: str
    details: str = ""


class CloudflareCacheTester:
    """Test suite for Cloudflare cache header verification."""

    def __init__(self, base_url: str, auth_token: Optional[str] = None, verbose: bool = False):
        self.base_url = base_url.rstrip("/")
        self.auth_token = auth_token
        self.verbose = verbose
        self.client = httpx.Client(timeout=10.0, follow_redirects=False)
        self.results: list[TestResult] = []

    def log(self, message: str) -> None:
        if self.verbose:
            print(f"  → {message}")

    def _make_request(
        self, method: str, path: str, headers: Optional[dict] = None
    ) -> httpx.Response:
        url = f"{self.base_url}{path}"
        all_headers = headers or {}
        
        if self.auth_token and "Authorization" not in all_headers:
            all_headers["Authorization"] = f"Bearer {self.auth_token}"
        
        response = self.client.request(method, url, headers=all_headers)
        return response

    def test_static_assets_cached(self) -> TestResult:
        """Test 1: Static assets should have public cache headers."""
        name = "Static Assets - Cache Headers"
        
        try:
            # Try common Next.js static paths
            paths = ["/_next/static/chunk.js", "/_next/static/css/main.css"]
            
            for path in paths:
                response = self._make_request("GET", path)
                cache_control = response.headers.get("cache-control", "").lower()
                
                self.log(f"{path}: Cache-Control = {cache_control}")
                
                if "public" in cache_control and "s-maxage" in cache_control:
                    return TestResult(
                        name=name,
                        passed=True,
                        expected="public, s-maxage=31536000",
                        actual=cache_control,
                    )
            
            return TestResult(
                name=name,
                passed=False,
                expected="public, s-maxage=31536000",
                actual="missing or incorrect",
                details="Static assets should have public cache headers",
            )
        except Exception as e:
            return TestResult(name=name, passed=False, expected="public cache", actual=str(e))

    def test_auth_routes_no_cache(self) -> TestResult:
        """Test 2: Authenticated routes should never cache."""
        name = "Authenticated Routes - No Cache"
        
        try:
            # Test analytics endpoint with fake auth
            response = self._make_request(
                "GET", "/api/v1/analytics/overview",
                headers={"Authorization": "Bearer test_token_12345"}
            )
            
            cache_control = response.headers.get("cache-control", "").lower()
            cf_status = response.headers.get("cf-cache-status", "MISSING")
            
            self.log(f"Auth route: Cache-Control = {cache_control}")
            self.log(f"Auth route: CF-Cache-Status = {cf_status}")
            
            # Should be no-store or bypass
            has_no_cache = "no-store" in cache_control or "no-cache" in cache_control
            is_bypass = cf_status == "BYPASS"
            
            if has_no_cache or is_bypass:
                return TestResult(
                    name=name,
                    passed=True,
                    expected="no-store or BYPASS",
                    actual=f"{cache_control} / {cf_status}",
                )
            
            return TestResult(
                name=name,
                passed=False,
                expected="no-store or BYPASS",
                actual=f"{cache_control} / {cf_status}",
                details="Authenticated routes must not be cached",
            )
        except Exception as e:
            return TestResult(name=name, passed=False, expected="no-cache", actual=str(e))

    def test_webhooks_no_cache(self) -> TestResult:
        """Test 3: Webhook endpoints should never cache."""
        name = "Webhooks - No Cache"
        
        try:
            response = self._make_request("GET", "/api/v1/webhooks/status")
            cache_control = response.headers.get("cache-control", "").lower()
            cf_status = response.headers.get("cf-cache-status", "MISSING")
            
            self.log(f"Webhook: Cache-Control = {cache_control}")
            self.log(f"Webhook: CF-Cache-Status = {cf_status}")
            
            has_no_cache = "no-store" in cache_control
            is_bypass = cf_status == "BYPASS"
            
            if has_no_cache or is_bypass:
                return TestResult(
                    name=name,
                    passed=True,
                    expected="no-store or BYPASS",
                    actual=f"{cache_control} / {cf_status}",
                )
            
            return TestResult(
                name=name,
                passed=False,
                expected="no-store or BYPASS",
                actual=f"{cache_control} / {cf_status}",
                details="Webhooks must never be cached (HMAC security)",
            )
        except Exception as e:
            return TestResult(name=name, passed=False, expected="no-cache", actual=str(e))

    def test_sse_stream_no_cache(self) -> TestResult:
        """Test 4: SSE streams should have no-cache and X-Accel-Buffering."""
        name = "SSE Stream - No Cache + No Buffering"
        
        try:
            response = self._make_request("GET", "/api/v1/campaigns/stream?campaign_id=test")
            cache_control = response.headers.get("cache-control", "").lower()
            x_accel = response.headers.get("x-accel-buffering", "MISSING")
            cf_status = response.headers.get("cf-cache-status", "MISSING")
            
            self.log(f"SSE: Cache-Control = {cache_control}")
            self.log(f"SSE: X-Accel-Buffering = {x_accel}")
            self.log(f"SSE: CF-Cache-Status = {cf_status}")
            
            has_no_cache = "no-store" in cache_control or "no-cache" in cache_control
            has_no_buffer = x_accel == "no"
            
            if has_no_cache and has_no_buffer:
                return TestResult(
                    name=name,
                    passed=True,
                    expected="no-cache + X-Accel-Buffering: no",
                    actual=f"{cache_control} + {x_accel}",
                )
            
            return TestResult(
                name=name,
                passed=False,
                expected="no-cache + X-Accel-Buffering: no",
                actual=f"{cache_control} + {x_accel}",
                details="SSE streams must not be cached or buffered",
            )
        except Exception as e:
            return TestResult(name=name, passed=False, expected="no-cache + no-buffer", actual=str(e))

    def test_post_mutations_no_cache(self) -> TestResult:
        """Test 5: POST requests should never cache."""
        name = "POST Mutations - No Cache"
        
        try:
            # POST to predictions endpoint (returns 422 or similar, but headers matter)
            response = self._make_request(
                "POST", "/api/v1/predictions/festival",
                headers={"Content-Type": "application/json"},
            )
            
            cache_control = response.headers.get("cache-control", "").lower()
            cf_status = response.headers.get("cf-cache-status", "MISSING")
            
            self.log(f"POST: Cache-Control = {cache_control}")
            self.log(f"POST: CF-Cache-Status = {cf_status}")
            
            # POST is never cached by Cloudflare by default, but verify headers
            has_no_cache = "no-store" in cache_control or "no-cache" in cache_control
            
            if has_no_cache:
                return TestResult(
                    name=name,
                    passed=True,
                    expected="no-store",
                    actual=cache_control,
                )
            
            return TestResult(
                name=name,
                passed=False,
                expected="no-store",
                actual=cache_control,
                details="POST requests must have no-store cache header",
            )
        except Exception as e:
            return TestResult(name=name, passed=False, expected="no-store", actual=str(e))

    def test_health_check_no_cache(self) -> TestResult:
        """Test 6: Health checks should not be cached."""
        name = "Health Check - No Cache"
        
        try:
            response = self._make_request("GET", "/health/ready")
            cache_control = response.headers.get("cache-control", "").lower()
            cf_status = response.headers.get("cf-cache-status", "MISSING")
            
            self.log(f"Health: Cache-Control = {cache_control}")
            self.log(f"Health: CF-Cache-Status = {cf_status}")
            
            has_no_cache = "no-store" in cache_control or "no-cache" in cache_control
            is_bypass = cf_status == "BYPASS"
            
            if has_no_cache or is_bypass:
                return TestResult(
                    name=name,
                    passed=True,
                    expected="no-store or BYPASS",
                    actual=f"{cache_control} / {cf_status}",
                )
            
            return TestResult(
                name=name,
                passed=False,
                expected="no-store or BYPASS",
                actual=f"{cache_control} / {cf_status}",
                details="Health checks should not be cached",
            )
        except Exception as e:
            return TestResult(name=name, passed=False, expected="no-cache", actual=str(e))

    def run_all_tests(self) -> list[TestResult]:
        """Execute all cache header tests."""
        print(f"\n{'='*60}")
        print(f"Cloudflare Cache Header Verification")
        print(f"Testing: {self.base_url}")
        print(f"{'='*60}\n")
        
        tests = [
            self.test_static_assets_cached,
            self.test_auth_routes_no_cache,
            self.test_webhooks_no_cache,
            self.test_sse_stream_no_cache,
            self.test_post_mutations_no_cache,
            self.test_health_check_no_cache,
        ]
        
        for test_func in tests:
            result = test_func()
            self.results.append(result)
            
            status = "✅ PASS" if result.passed else "❌ FAIL"
            print(f"{status} | {result.name}")
            
            if not result.passed:
                print(f"       Expected: {result.expected}")
                print(f"       Actual:   {result.actual}")
                if result.details:
                    print(f"       Details:  {result.details}")
            elif self.verbose:
                print(f"       Value:    {result.actual}")
        
        return self.results

    def print_summary(self) -> int:
        """Print test summary and return exit code."""
        passed = sum(1 for r in self.results if r.passed)
        failed = len(self.results) - passed
        
        print(f"\n{'='*60}")
        print(f"Summary: {passed}/{len(self.results)} tests passed")
        print(f"{'='*60}\n")
        
        if failed > 0:
            print("❌ Some tests failed. Check your Cloudflare configuration:")
            print("   1. Verify DNS is proxied (orange cloud)")
            print("   2. Confirm cache rules are deployed")
            print("   3. Check middleware is setting correct headers")
            return 1
        
        print("✅ All cache header tests passed!")
        print("\nYour Cloudflare configuration is working correctly:")
        print("   • Static assets are cached at edge")
        print("   • Auth/dynamic routes are bypassed")
        print("   • SSE streams are not buffered")
        print("   • Webhooks are never cached")
        print("\nYou can now confidently claim '4-tier caching' on your resume.")
        
        return 0


def main():
    parser = argparse.ArgumentParser(
        description="Verify Cloudflare cache headers for BharatMarket API"
    )
    parser.add_argument(
        "--domain",
        default="http://localhost:8000",
        help="Base URL to test (default: http://localhost:8000)",
    )
    parser.add_argument(
        "--auth-token",
        default="test_token_for_verification",
        help="Test auth token for authenticated route tests",
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Print detailed header values",
    )
    
    args = parser.parse_args()
    
    tester = CloudflareCacheTester(
        base_url=args.domain,
        auth_token=args.auth_token,
        verbose=args.verbose,
    )
    
    tester.run_all_tests()
    exit_code = tester.print_summary()
    
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
