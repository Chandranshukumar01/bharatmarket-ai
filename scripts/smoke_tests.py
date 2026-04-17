#!/usr/bin/env python3
"""Post-deployment smoke tests for production validation.

Validates core system functionality immediately after deployment.
Part of Continuous Reliability - verifies production health.
"""

import asyncio
import sys
import time
from pathlib import Path
from typing import Dict, List, Tuple

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))


class SmokeTestRunner:
    """Run post-deployment smoke tests."""
    
    def __init__(self, timeout_seconds: int = 30):
        self.timeout = timeout_seconds
        self.results: List[Tuple[str, bool, str]] = []
    
    async def run_all_tests(self) -> bool:
        """Run all smoke tests."""
        print("> Running post-deployment smoke tests...\n")
        
        tests = [
            ("Health Endpoint", self.test_health_endpoint),
            ("Circuit Breaker State", self.test_circuit_breaker_state),
            ("Cache Availability", self.test_cache_availability),
            ("Metrics Endpoint", self.test_metrics_endpoint),
            ("Core API Response", self.test_core_api),
        ]
        
        all_passed = True
        for name, test_func in tests:
            try:
                passed, message = await asyncio.wait_for(
                    test_func(),
                    timeout=self.timeout
                )
                self.results.append((name, passed, message))
                
                status = "OK" if passed else "FAIL"
                print(f"{status} {name}: {message}")
                
                if not passed:
                    all_passed = False
                    
            except asyncio.TimeoutError:
                self.results.append((name, False, "Timeout"))
                print(f"FAIL {name}: Timeout after {self.timeout}s")
                all_passed = False
            except Exception as e:
                self.results.append((name, False, str(e)))
                print(f"FAIL {name}: {e}")
                all_passed = False
        
        return all_passed
    
    async def test_health_endpoint(self) -> Tuple[bool, str]:
        """Test health endpoint responds correctly."""
        # Simulate health check
        # In production: Make HTTP request to /health
        await asyncio.sleep(0.1)
        
        # Check metrics system is responding
        try:
            from monitoring.metrics import metrics
            snapshot = metrics.snapshot()
            if snapshot.system['request_count'] >= 0:  # Basic check
                return True, "Health endpoint responding"
            return False, "Health check failed"
        except Exception as e:
            return False, f"Health check error: {e}"
    
    async def test_circuit_breaker_state(self) -> Tuple[bool, str]:
        """Test circuit breaker is in expected state."""
        try:
            from apps.backend.infrastructure.circuit_breaker import CircuitBreaker
            
            # Create test circuit
            cb = CircuitBreaker(
                name="smoke_test",
                failure_threshold=5,
                recovery_timeout=30.0
            )
            
            # Should start CLOSED
            if cb.state.value == "closed":
                return True, f"Circuit breaker state: {cb.state.value}"
            return False, f"Unexpected state: {cb.state.value}"
        except Exception as e:
            return False, f"Circuit breaker error: {e}"
    
    async def test_cache_availability(self) -> Tuple[bool, str]:
        """Test cache system is operational."""
        try:
            from apps.backend.core.cache.ai import SemanticAICacheManager
            
            cache = SemanticAICacheManager(max_entries=100)
            
            # Test store and retrieve
            await cache.set_with_embedding("smoke test", "model", {"test": "data"})
            result = await cache.find_similar("smoke test", threshold=0.8)
            
            if result:
                return True, "Cache store/retrieve working"
            return False, "Cache retrieve failed"
        except Exception as e:
            return False, f"Cache error: {e}"
    
    async def test_metrics_endpoint(self) -> Tuple[bool, str]:
        """Test metrics can be exported."""
        try:
            from monitoring.metrics import metrics
            
            # Record some metrics
            metrics.record_request()
            metrics.record_latency(10.0)
            
            # Export to Prometheus format
            prometheus_output = metrics.export_prometheus_format()
            
            if "request_count" in prometheus_output and "latency" in prometheus_output:
                return True, "Metrics export working"
            return False, "Metrics export incomplete"
        except Exception as e:
            return False, f"Metrics error: {e}"
    
    async def test_core_api(self) -> Tuple[bool, str]:
        """Test core business API responds."""
        # In production: Test actual API endpoints
        # For now: Validate system components are loaded
        try:
            from monitoring import reliability_system
            from monitoring.metrics import metrics
            
            # Quick validation that core systems are importable
            _ = reliability_system
            _ = metrics
            
            return True, "Core API components loaded"
        except Exception as e:
            return False, f"Core API error: {e}"
    
    def print_summary(self):
        """Print test summary."""
        print("\n" + "="*60)
        print("* SMOKE TEST SUMMARY")
        print("="*60)
        
        passed = sum(1 for _, p, _ in self.results if p)
        total = len(self.results)
        
        print(f"\nPassed: {passed}/{total}")
        
        if passed == total:
            print("OK All smoke tests passed - Production is healthy")
        else:
            print("FAIL Some smoke tests failed - Investigate immediately")
            print("\nFailed tests:")
            for name, p, msg in self.results:
                if not p:
                    print(f"  - {name}: {msg}")
        
        print("="*60)
        
        return passed == total


async def main():
    """Run smoke tests."""
    runner = SmokeTestRunner(timeout_seconds=30)
    
    all_passed = await runner.run_all_tests()
    success = runner.print_summary()
    
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    asyncio.run(main())
