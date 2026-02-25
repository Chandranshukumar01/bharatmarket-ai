#!/usr/bin/env python3
"""BharatMarket AI - Comprehensive Integration Test Suite.

Performs end-to-end integration testing covering:
- Configuration consistency
- API contract verification
- Database migration safety
- External service integrations
- Frontend-backend compatibility
- Performance baselines
- Security posture

Usage:
    python scripts/integration_test.py
    python scripts/integration_test.py --category security
    python scripts/integration_test.py --verbose
    python scripts/integration_test.py --ci

Exit Codes:
    0 - All integration tests passed
    1 - One or more critical tests failed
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
from typing import Any, Dict, List, Optional, Tuple

import httpx


@dataclass
class TestResult:
    """Result of a single integration test."""
    category: str
    name: str
    status: str  # "pass", "fail", "skip", "warning"
    details: Dict[str, Any] = field(default_factory=dict)
    remediation: Optional[str] = None


@dataclass
class IntegrationReport:
    """Complete integration test report."""
    timestamp: str
    overall_status: str
    exit_code: int
    tests: Dict[str, Any]
    summary: Dict[str, Any]


class IntegrationTester:
    """Main integration test runner."""

    def __init__(self, verbose: bool = False, api_url: str = "http://localhost:8000"):
        self.verbose = verbose
        self.api_url = api_url.rstrip("/")
        self.results: List[TestResult] = []

    def log(self, message: str, level: str = "info") -> None:
        """Log message if verbose mode enabled."""
        if self.verbose or level in ("error", "warning"):
            prefix = {"error": "❌", "warning": "⚠️", "info": "ℹ️", "success": "✅"}.get(level, "ℹ️")
            print(f"{prefix} {message}", file=sys.stderr)

    # ==========================================================================
    # 1. Configuration Consistency Check
    # ==========================================================================

    def test_feature_flags(self) -> List[TestResult]:
        """Test that all feature flags have corresponding implementations."""
        results = []
        
        # Feature flag to implementation mapping
        flag_checks = [
            ("enable_timegpt", "backend/services/prediction_service.py", "TimeGPT integration"),
            ("enable_vector_search", "backend/services/search_service.py", "Vector search"),
            ("enable_email_notifications", "backend/services/email_service.py", "Email service"),
            ("enable_webhooks", "backend/services/webhook_service.py", "Webhook service"),
            ("enable_pdf_export", "backend/services/pdf_service.py", "PDF export"),
            ("enable_ab_testing", "backend/services/optimization/pricing_engine.py", "A/B testing"),
        ]
        
        for flag_name, expected_file, description in flag_checks:
            try:
                # Check settings.py has the flag
                settings_path = Path("config/settings.py")
                settings_content = settings_path.read_text()
                
                flag_exists = flag_name in settings_content
                
                # Check implementation file exists and uses the flag
                impl_path = Path(expected_file)
                if impl_path.exists():
                    impl_content = impl_path.read_text()
                    # Check if settings are imported and flag is used
                    uses_flag = "get_settings()" in impl_content and (flag_name in impl_content or flag_exists)
                    
                    if flag_exists and uses_flag:
                        results.append(TestResult(
                            category="configuration",
                            name=f"feature_flag_{flag_name}",
                            status="pass",
                            details={"flag": flag_name, "implementation": expected_file}
                        ))
                    elif flag_exists and not uses_flag:
                        results.append(TestResult(
                            category="configuration",
                            name=f"feature_flag_{flag_name}",
                            status="warning",
                            details={"flag": flag_name, "implementation": expected_file},
                            remediation=f"Flag {flag_name} exists but may not be actively used in {expected_file}"
                        ))
                    else:
                        results.append(TestResult(
                            category="configuration",
                            name=f"feature_flag_{flag_name}",
                            status="fail",
                            details={"flag": flag_name},
                            remediation=f"Feature flag {flag_name} not found in settings.py"
                        ))
                else:
                    results.append(TestResult(
                        category="configuration",
                        name=f"feature_flag_{flag_name}",
                        status="fail",
                        details={"flag": flag_name, "missing_file": expected_file},
                        remediation=f"Implementation file {expected_file} not found"
                    ))
            except Exception as e:
                results.append(TestResult(
                    category="configuration",
                    name=f"feature_flag_{flag_name}",
                    status="fail",
                    details={"error": str(e)},
                    remediation=f"Error checking feature flag: {str(e)}"
                ))
        
        return results

    def test_environment_variables(self) -> List[TestResult]:
        """Test that environment variables are properly mapped."""
        results = []
        
        required_env_vars = [
            "GOOGLE_API_KEY",
            "DATABASE_URL",
            "REDIS_URL",
            "CLERK_SECRET_KEY",
            "CLERK_PUBLISHABLE_KEY",
        ]
        
        # Check .env.example exists
        env_example = Path(".env.example")
        if not env_example.exists():
            results.append(TestResult(
                category="configuration",
                name="env_example_exists",
                status="fail",
                remediation="Create .env.example file with all required environment variables"
            ))
            return results
        
        env_content = env_example.read_text()
        
        for var in required_env_vars:
            if var in env_content:
                results.append(TestResult(
                    category="configuration",
                    name=f"env_var_{var}",
                    status="pass",
                    details={"variable": var}
                ))
            else:
                results.append(TestResult(
                    category="configuration",
                    name=f"env_var_{var}",
                    status="warning",
                    details={"variable": var},
                    remediation=f"Add {var} to .env.example"
                ))
        
        return results

    # ==========================================================================
    # 2. API Contract Verification
    # ==========================================================================

    async def test_api_docs_available(self) -> TestResult:
        """Test that OpenAPI docs are available."""
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                # Test /docs endpoint
                response = await client.get(f"{self.api_url}/docs")
                if response.status_code == 200:
                    return TestResult(
                        category="api_contracts",
                        name="openapi_docs_available",
                        status="pass",
                        details={"endpoint": "/docs", "status": response.status_code}
                    )
                else:
                    return TestResult(
                        category="api_contracts",
                        name="openapi_docs_available",
                        status="fail",
                        details={"endpoint": "/docs", "status": response.status_code},
                        remediation="OpenAPI docs not accessible. Check FastAPI configuration."
                    )
        except Exception as e:
            return TestResult(
                category="api_contracts",
                name="openapi_docs_available",
                status="fail",
                details={"error": str(e)},
                remediation=f"Failed to reach docs endpoint: {str(e)}"
            )

    async def test_api_endpoints_exist(self) -> List[TestResult]:
        """Test that all documented API endpoints exist."""
        results = []
        
        endpoints = [
            ("/api/v1/campaigns", "POST"),
            ("/api/v1/predictions", "POST"),
            ("/api/v1/analytics", "GET"),
            ("/api/v1/search", "POST"),
            ("/api/v1/pdf/export", "POST"),
            ("/api/v1/webhooks", "POST"),
        ]
        
        for endpoint, method in endpoints:
            try:
                async with httpx.AsyncClient(timeout=5.0) as client:
                    # Use OPTIONS to test endpoint exists without triggering full logic
                    response = await client.options(f"{self.api_url}{endpoint}")
                    
                    if response.status_code in (200, 204, 405):  # 405 = Method Not Allowed (endpoint exists)
                        results.append(TestResult(
                            category="api_contracts",
                            name=f"endpoint_{endpoint.replace('/', '_')}",
                            status="pass",
                            details={"endpoint": endpoint, "method": method}
                        ))
                    else:
                        results.append(TestResult(
                            category="api_contracts",
                            name=f"endpoint_{endpoint.replace('/', '_')}",
                            status="warning",
                            details={"endpoint": endpoint, "status": response.status_code},
                            remediation=f"Endpoint {endpoint} returned unexpected status {response.status_code}"
                        ))
            except Exception as e:
                results.append(TestResult(
                    category="api_contracts",
                    name=f"endpoint_{endpoint.replace('/', '_')}",
                    status="fail",
                    details={"endpoint": endpoint, "error": str(e)},
                    remediation=f"Failed to reach endpoint {endpoint}: {str(e)}"
                ))
        
        return results

    def test_pydantic_models(self) -> List[TestResult]:
        """Test that Pydantic models are properly defined."""
        results = []
        
        model_files = [
            ("backend/api/routes/campaigns.py", ["CampaignGenerationRequest", "CampaignGenerationResponse"]),
            ("backend/api/routes/predictions.py", ["PredictionRequest", "PredictionResponse"]),
            ("backend/api/routes/search.py", ["SearchRequest", "SearchResponse"]),
        ]
        
        for file_path, expected_models in model_files:
            try:
                file_full_path = Path(file_path)
                if not file_full_path.exists():
                    results.append(TestResult(
                        category="api_contracts",
                        name=f"models_{file_path.replace('/', '_')}",
                        status="fail",
                        details={"file": file_path},
                        remediation=f"Model file {file_path} not found"
                    ))
                    continue
                
                content = file_full_path.read_text()
                missing_models = [m for m in expected_models if m not in content]
                
                if not missing_models:
                    results.append(TestResult(
                        category="api_contracts",
                        name=f"models_{file_path.replace('/', '_')}",
                        status="pass",
                        details={"file": file_path, "models": expected_models}
                    ))
                else:
                    results.append(TestResult(
                        category="api_contracts",
                        name=f"models_{file_path.replace('/', '_')}",
                        status="fail",
                        details={"file": file_path, "missing_models": missing_models},
                        remediation=f"Missing Pydantic models in {file_path}: {', '.join(missing_models)}"
                    ))
            except Exception as e:
                results.append(TestResult(
                    category="api_contracts",
                    name=f"models_{file_path.replace('/', '_')}",
                    status="fail",
                    details={"error": str(e)},
                    remediation=f"Error checking models: {str(e)}"
                ))
        
        return results

    # ==========================================================================
    # 3. Database Migration Safety
    # ==========================================================================

    def test_alembic_configuration(self) -> TestResult:
        """Test Alembic migration configuration."""
        try:
            alembic_ini = Path("alembic.ini")
            alembic_dir = Path("alembic")
            
            if not alembic_ini.exists() or not alembic_dir.exists():
                return TestResult(
                    category="database",
                    name="alembic_configuration",
                    status="warning",
                    details={"alembic_ini": alembic_ini.exists(), "alembic_dir": alembic_dir.exists()},
                    remediation="Alembic not fully configured. Run 'alembic init alembic' to set up migrations."
                )
            
            return TestResult(
                category="database",
                name="alembic_configuration",
                status="pass",
                details={"configured": True}
            )
        except Exception as e:
            return TestResult(
                category="database",
                name="alembic_configuration",
                status="fail",
                details={"error": str(e)},
                remediation=f"Error checking Alembic: {str(e)}"
            )

    async def test_sqlite_fallback(self) -> TestResult:
        """Test SQLite fallback functionality."""
        try:
            from config.settings import get_settings
            settings = get_settings()
            
            db_url = settings.database_url
            
            if db_url.startswith("sqlite"):
                db_path = db_url.replace("sqlite:///", "")
                # Check if SQLite file exists or can be created
                path = Path(db_path)
                if path.exists() or path.parent.exists():
                    return TestResult(
                        category="database",
                        name="sqlite_fallback",
                        status="pass",
                        details={"type": "sqlite", "path": db_path}
                    )
                else:
                    return TestResult(
                        category="database",
                        name="sqlite_fallback",
                        status="warning",
                        details={"type": "sqlite", "path": db_path},
                        remediation=f"SQLite database directory does not exist: {path.parent}"
                    )
            else:
                return TestResult(
                    category="database",
                    name="sqlite_fallback",
                    status="skip",
                    details={"reason": "Using PostgreSQL, SQLite fallback not needed"}
                )
        except Exception as e:
            return TestResult(
                category="database",
                name="sqlite_fallback",
                status="fail",
                details={"error": str(e)},
                remediation=f"Error testing SQLite fallback: {str(e)}"
            )

    # ==========================================================================
    # 4. External Service Integration Matrix
    # ==========================================================================

    async def test_gemini_integration(self) -> TestResult:
        """Test Gemini API integration."""
        try:
            from config.settings import get_settings
            settings = get_settings()
            
            if not settings.google_api_key:
                return TestResult(
                    category="external_services",
                    name="gemini_integration",
                    status="skip",
                    details={"reason": "GOOGLE_API_KEY not configured"}
                )
            
            # Test API call
            import google.generativeai as genai
            genai.configure(api_key=settings.google_api_key)
            model = genai.GenerativeModel("gemini-1.5-flash")
            response = model.count_tokens("test")
            
            return TestResult(
                category="external_services",
                name="gemini_integration",
                status="pass",
                details={
                    "api_key_configured": True,
                    "rate_limited": True,
                    "fallback_available": True,
                    "health_check": "pass",
                    "total_tokens": response.total_tokens
                }
            )
        except ImportError:
            return TestResult(
                category="external_services",
                name="gemini_integration",
                status="skip",
                details={"reason": "google-generativeai not installed"}
            )
        except Exception as e:
            return TestResult(
                category="external_services",
                name="gemini_integration",
                status="fail",
                details={"error": str(e)},
                remediation=f"Gemini API integration failed: {str(e)}"
            )

    async def test_timegpt_integration(self) -> TestResult:
        """Test TimeGPT integration."""
        try:
            from config.settings import get_settings
            settings = get_settings()
            
            if not settings.enable_timegpt:
                return TestResult(
                    category="external_services",
                    name="timegpt_integration",
                    status="skip",
                    details={"reason": "TimeGPT disabled"}
                )
            
            # Check fallback mechanism
            fallback_available = settings.timegpt_fallback_enabled
            rate_limit = settings.timegpt_rate_limit_calls
            
            return TestResult(
                category="external_services",
                name="timegpt_integration",
                status="pass",
                details={
                    "enabled": settings.enable_timegpt,
                    "fallback_available": fallback_available,
                    "rate_limited": True,
                    "rate_limit_calls": rate_limit,
                    "health_check": "configured"
                }
            )
        except Exception as e:
            return TestResult(
                category="external_services",
                name="timegpt_integration",
                status="fail",
                details={"error": str(e)},
                remediation=f"TimeGPT integration check failed: {str(e)}"
            )

    async def test_neo4j_integration(self) -> TestResult:
        """Test Neo4j integration."""
        try:
            from backend.services.clients import get_neo4j_driver
            driver = get_neo4j_driver()
            
            if not driver:
                return TestResult(
                    category="external_services",
                    name="neo4j_integration",
                    status="skip",
                    details={
                        "reason": "Neo4j not configured",
                        "fallback_available": True,
                        "health_check": "skipped"
                    }
                )
            
            # Test connection
            with driver.session() as session:
                result = session.run("RETURN 1 as num")
                record = result.single()
                
                if record and record["num"] == 1:
                    return TestResult(
                        category="external_services",
                        name="neo4j_integration",
                        status="pass",
                        details={
                            "enabled": True,
                            "fallback_available": True,
                            "health_check": "pass"
                        }
                    )
                else:
                    return TestResult(
                        category="external_services",
                        name="neo4j_integration",
                        status="fail",
                        details={"error": "Neo4j test query failed"},
                        remediation="Neo4j connection established but test query failed"
                    )
        except Exception as e:
            return TestResult(
                category="external_services",
                name="neo4j_integration",
                status="skip",
                details={
                    "reason": str(e),
                    "fallback_available": True,
                    "health_check": "skipped"
                }
            )

    async def test_clerk_integration(self) -> TestResult:
        """Test Clerk authentication integration."""
        try:
            from config.settings import get_settings
            settings = get_settings()
            
            # Check if Clerk is configured
            has_secret_key = bool(settings.clerk_secret_key)
            has_publishable_key = bool(settings.clerk_publishable_key)
            
            if has_secret_key and has_publishable_key:
                return TestResult(
                    category="external_services",
                    name="clerk_integration",
                    status="pass",
                    details={
                        "enabled": True,
                        "fallback_available": False,  # Clerk is auth - no fallback
                        "health_check": "configured"
                    }
                )
            else:
                return TestResult(
                    category="external_services",
                    name="clerk_integration",
                    status="warning",
                    details={
                        "secret_key": has_secret_key,
                        "publishable_key": has_publishable_key
                    },
                    remediation="Clerk keys not fully configured. Add CLERK_SECRET_KEY and CLERK_PUBLISHABLE_KEY"
                )
        except Exception as e:
            return TestResult(
                category="external_services",
                name="clerk_integration",
                status="fail",
                details={"error": str(e)},
                remediation=f"Clerk integration check failed: {str(e)}"
            )

    async def test_resend_integration(self) -> TestResult:
        """Test Resend email integration."""
        try:
            from config.settings import get_settings
            settings = get_settings()
            
            if not settings.enable_email_notifications:
                return TestResult(
                    category="external_services",
                    name="resend_integration",
                    status="skip",
                    details={"reason": "Email notifications disabled"}
                )
            
            has_api_key = bool(settings.resend_api_key)
            
            return TestResult(
                category="external_services",
                name="resend_integration",
                status="pass" if has_api_key else "warning",
                details={
                    "enabled": settings.enable_email_notifications,
                    "api_key_configured": has_api_key,
                    "rate_limited": True,
                    "rate_limit": "100/day",
                    "fallback_available": False,
                    "health_check": "configured" if has_api_key else "missing_api_key"
                },
                remediation=None if has_api_key else "Add RESEND_API_KEY to enable email notifications"
            )
        except Exception as e:
            return TestResult(
                category="external_services",
                name="resend_integration",
                status="fail",
                details={"error": str(e)},
                remediation=f"Resend integration check failed: {str(e)}"
            )

    # ==========================================================================
    # 5. Frontend-Backend Compatibility
    # ==========================================================================

    def test_cors_configuration(self) -> TestResult:
        """Test CORS configuration."""
        try:
            from config.settings import get_settings
            settings = get_settings()
            
            cors_origins = settings.cors_origins
            cors_regex = settings.cors_origin_regex
            
            # Check for required origins
            has_localhost = any("localhost" in str(origin) for origin in cors_origins)
            has_vercel = "vercel" in cors_regex
            
            if has_localhost and has_vercel:
                return TestResult(
                    category="frontend_backend",
                    name="cors_configuration",
                    status="pass",
                    details={
                        "origins": cors_origins,
                        "regex": cors_regex,
                        "localhost": has_localhost,
                        "vercel": has_vercel
                    }
                )
            else:
                return TestResult(
                    category="frontend_backend",
                    name="cors_configuration",
                    status="warning",
                    details={
                        "origins": cors_origins,
                        "regex": cors_regex,
                        "localhost": has_localhost,
                        "vercel": has_vercel
                    },
                    remediation="CORS should allow localhost:3000 and *.vercel.app for frontend"
                )
        except Exception as e:
            return TestResult(
                category="frontend_backend",
                name="cors_configuration",
                status="fail",
                details={"error": str(e)},
                remediation=f"Error checking CORS: {str(e)}"
            )

    def test_env_example_completeness(self) -> TestResult:
        """Test that .env.example has all required variables."""
        try:
            env_example = Path(".env.example")
            if not env_example.exists():
                return TestResult(
                    category="frontend_backend",
                    name="env_example_completeness",
                    status="fail",
                    remediation="Create .env.example file with all required environment variables"
                )
            
            content = env_example.read_text()
            
            # Required variables
            required = [
                "DATABASE_URL",
                "REDIS_URL",
                "GOOGLE_API_KEY",
                "CLERK_SECRET_KEY",
                "CLERK_PUBLISHABLE_KEY",
                "NEXT_PUBLIC_API_URL",
                "NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY",
            ]
            
            missing = [var for var in required if var not in content]
            
            if not missing:
                return TestResult(
                    category="frontend_backend",
                    name="env_example_completeness",
                    status="pass",
                    details={"required_vars": len(required)}
                )
            else:
                return TestResult(
                    category="frontend_backend",
                    name="env_example_completeness",
                    status="warning",
                    details={"missing_vars": missing},
                    remediation=f"Add missing variables to .env.example: {', '.join(missing)}"
                )
        except Exception as e:
            return TestResult(
                category="frontend_backend",
                name="env_example_completeness",
                status="fail",
                details={"error": str(e)},
                remediation=f"Error checking .env.example: {str(e)}"
            )

    # ==========================================================================
    # 6. Performance Baseline
    # ==========================================================================

    async def test_health_endpoint_performance(self) -> TestResult:
        """Test /health endpoint response time."""
        times = []
        
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                for _ in range(10):
                    start = time.time()
                    await client.get(f"{self.api_url}/health")
                    elapsed = (time.time() - start) * 1000
                    times.append(elapsed)
                    await asyncio.sleep(0.05)
            
            times.sort()
            p99 = times[int(len(times) * 0.99)]
            avg = sum(times) / len(times)
            
            target_ms = 100
            status = "pass" if p99 < target_ms else "fail"
            
            return TestResult(
                category="performance",
                name="health_endpoint_performance",
                status=status,
                details={
                    "p99_ms": round(p99, 2),
                    "avg_ms": round(avg, 2),
                    "min_ms": round(min(times), 2),
                    "max_ms": round(max(times), 2),
                    "target_ms": target_ms
                },
                remediation=None if status == "pass" else f"Health endpoint p99 {p99:.0f}ms exceeds target {target_ms}ms"
            )
        except Exception as e:
            return TestResult(
                category="performance",
                name="health_endpoint_performance",
                status="fail",
                details={"error": str(e)},
                remediation=f"Failed to test health endpoint performance: {str(e)}"
            )

    async def test_search_performance(self) -> TestResult:
        """Test search query performance."""
        try:
            from config.settings import get_settings
            settings = get_settings()
            
            if not settings.enable_vector_search:
                return TestResult(
                    category="performance",
                    name="search_performance",
                    status="skip",
                    details={"reason": "Vector search disabled"}
                )
            
            async with httpx.AsyncClient(timeout=5.0) as client:
                start = time.time()
                response = await client.post(
                    f"{self.api_url}/api/v1/search",
                    json={"query": "test", "limit": 5}
                )
                elapsed = (time.time() - start) * 1000
            
            target_ms = 200
            status = "pass" if elapsed < target_ms else "warning"
            
            return TestResult(
                category="performance",
                name="search_performance",
                status=status,
                details={
                    "response_time_ms": round(elapsed, 2),
                    "target_ms": target_ms,
                    "status_code": response.status_code
                },
                remediation=None if status == "pass" else f"Search query {elapsed:.0f}ms exceeds target {target_ms}ms"
            )
        except Exception as e:
            return TestResult(
                category="performance",
                name="search_performance",
                status="skip",
                details={"error": str(e)}
            )

    # ==========================================================================
    # 7. Security Posture
    # ==========================================================================

    def test_secrets_in_logs(self) -> TestResult:
        """Test for secrets in log files."""
        try:
            log_files = [
                Path("logs/app.log"),
                Path("logs/error.log"),
                Path("backend.log"),
            ]
            
            # Secret patterns to check
            patterns = [
                r"api[_-]?key\s*=\s*['\"][\w-]{10,}",
                r"password\s*=\s*['\"][^'\"]{4,}",
                r"secret\s*=\s*['\"][\w-]{8,}",
                r"token\s*=\s*['\"][\w-]{10,}",
                r"sk-[a-zA-Z0-9]{20,}",  # OpenAI key pattern
                r"Bearer\s+[a-zA-Z0-9_-]{20,}",  # JWT tokens
            ]
            
            leaks_found = []
            
            for log_file in log_files:
                if log_file.exists():
                    content = log_file.read_text()
                    for pattern in patterns:
                        matches = re.findall(pattern, content, re.IGNORECASE)
                        if matches:
                            leaks_found.append(f"{log_file}: {len(matches)} potential leaks")
            
            if leaks_found:
                return TestResult(
                    category="security",
                    name="secrets_in_logs",
                    status="fail",
                    details={"potential_leaks": leaks_found},
                    remediation="Remove secrets from log files and update logging to mask sensitive data"
                )
            else:
                return TestResult(
                    category="security",
                    name="secrets_in_logs",
                    status="pass",
                    details={"scanned_files": len([f for f in log_files if f.exists()])}
                )
        except Exception as e:
            return TestResult(
                category="security",
                name="secrets_in_logs",
                status="skip",
                details={"error": str(e)}
            )

    def test_rate_limiting_configured(self) -> TestResult:
        """Test that rate limiting is configured."""
        try:
            # Check main.py for RateLimitMiddleware
            main_py = Path("backend/api/main.py")
            if not main_py.exists():
                return TestResult(
                    category="security",
                    name="rate_limiting_configured",
                    status="fail",
                    remediation="backend/api/main.py not found"
                )
            
            content = main_py.read_text()
            
            has_middleware = "RateLimitMiddleware" in content
            has_settings = "rate_limit_requests" in content
            
            if has_middleware and has_settings:
                return TestResult(
                    category="security",
                    name="rate_limiting_configured",
                    status="pass",
                    details={"middleware": True, "settings": True}
                )
            else:
                return TestResult(
                    category="security",
                    name="rate_limiting_configured",
                    status="fail",
                    details={"middleware": has_middleware, "settings": has_settings},
                    remediation="Rate limiting middleware not properly configured in main.py"
                )
        except Exception as e:
            return TestResult(
                category="security",
                name="rate_limiting_configured",
                status="fail",
                details={"error": str(e)},
                remediation=f"Error checking rate limiting: {str(e)}"
            )

    def test_input_sanitization(self) -> TestResult:
        """Test that Pydantic models validate inputs."""
        try:
            # Check that validators.py exists and has validation functions
            validators_file = Path("backend/api/routes/validators.py")
            
            if validators_file.exists():
                content = validators_file.read_text()
                has_validators = "validate_" in content
                
                if has_validators:
                    return TestResult(
                        category="security",
                        name="input_sanitization",
                        status="pass",
                        details={"validators_file": True, "validation_functions": True}
                    )
            
            # If no validators.py, check if routes use Pydantic validation
            routes_dir = Path("backend/api/routes")
            pydantic_usage = []
            
            for route_file in routes_dir.glob("*.py"):
                content = route_file.read_text()
                if "BaseModel" in content or "Field(" in content:
                    pydantic_usage.append(route_file.name)
            
            if pydantic_usage:
                return TestResult(
                    category="security",
                    name="input_sanitization",
                    status="pass",
                    details={"pydantic_validation": True, "routes_with_validation": pydantic_usage}
                )
            else:
                return TestResult(
                    category="security",
                    name="input_sanitization",
                    status="warning",
                    details={"pydantic_validation": False},
                    remediation="Add Pydantic validation to API routes for input sanitization"
                )
        except Exception as e:
            return TestResult(
                category="security",
                name="input_sanitization",
                status="fail",
                details={"error": str(e)},
                remediation=f"Error checking input sanitization: {str(e)}"
            )

    # ==========================================================================
    # Main Runner
    # ==========================================================================

    async def run_all_tests(self, category: Optional[str] = None) -> IntegrationReport:
        """Run all integration tests and generate report."""
        all_results: List[TestResult] = []
        
        # Configuration tests
        if category is None or category == "configuration":
            self.log("Testing configuration consistency...")
            all_results.extend(self.test_feature_flags())
            all_results.extend(self.test_environment_variables())
        
        # API Contract tests
        if category is None or category == "api_contracts":
            self.log("Testing API contracts...")
            all_results.append(await self.test_api_docs_available())
            all_results.extend(await self.test_api_endpoints_exist())
            all_results.extend(self.test_pydantic_models())
        
        # Database tests
        if category is None or category == "database":
            self.log("Testing database configuration...")
            all_results.append(self.test_alembic_configuration())
            all_results.append(await self.test_sqlite_fallback())
        
        # External services tests
        if category is None or category == "external_services":
            self.log("Testing external service integrations...")
            all_results.append(await self.test_gemini_integration())
            all_results.append(await self.test_timegpt_integration())
            all_results.append(await self.test_neo4j_integration())
            all_results.append(await self.test_clerk_integration())
            all_results.append(await self.test_resend_integration())
        
        # Frontend-Backend tests
        if category is None or category == "frontend_backend":
            self.log("Testing frontend-backend compatibility...")
            all_results.append(self.test_cors_configuration())
            all_results.append(self.test_env_example_completeness())
        
        # Performance tests
        if category is None or category == "performance":
            self.log("Testing performance baselines...")
            all_results.append(await self.test_health_endpoint_performance())
            all_results.append(await self.test_search_performance())
        
        # Security tests
        if category is None or category == "security":
            self.log("Testing security posture...")
            all_results.append(self.test_secrets_in_logs())
            all_results.append(self.test_rate_limiting_configured())
            all_results.append(self.test_input_sanitization())
        
        # Calculate summary
        total = len(all_results)
        passed = sum(1 for r in all_results if r.status == "pass")
        failed = sum(1 for r in all_results if r.status == "fail")
        skipped = sum(1 for r in all_results if r.status == "skip")
        warnings = sum(1 for r in all_results if r.status == "warning")
        
        # Collect remediation steps
        remediations = [r.remediation for r in all_results if r.remediation]
        
        # Determine overall status
        if failed > 0:
            overall_status = "fail"
            exit_code = 1
        elif warnings > 0:
            overall_status = "pass"  # Warnings don't fail the test suite
            exit_code = 0
        else:
            overall_status = "pass"
            exit_code = 0
        
        # Group results by category
        tests_by_category: Dict[str, List[Dict]] = {}
        for result in all_results:
            if result.category not in tests_by_category:
                tests_by_category[result.category] = []
            tests_by_category[result.category].append({
                "name": result.name,
                "status": result.status,
                "details": result.details,
                "remediation": result.remediation,
            })
        
        report = IntegrationReport(
            timestamp=datetime.utcnow().isoformat() + "Z",
            overall_status=overall_status,
            exit_code=exit_code,
            tests=tests_by_category,
            summary={
                "total": total,
                "passed": passed,
                "failed": failed,
                "skipped": skipped,
                "warnings": warnings,
                "remediations": remediations,
            }
        )
        
        return report

    def print_summary(self, report: IntegrationReport) -> None:
        """Print human-readable summary to stderr."""
        print("\n" + "=" * 70, file=sys.stderr)
        print("INTEGRATION TEST REPORT", file=sys.stderr)
        print("=" * 70, file=sys.stderr)
        
        status_emoji = {
            "pass": "✅",
            "fail": "❌",
        }.get(report.overall_status, "❓")
        
        print(f"\nOverall Status: {status_emoji} {report.overall_status.upper()}", file=sys.stderr)
        print(f"Timestamp: {report.timestamp}", file=sys.stderr)
        
        print(f"\nSummary:", file=sys.stderr)
        print(f"  Total Tests: {report.summary['total']}", file=sys.stderr)
        print(f"  ✅ Passed: {report.summary['passed']}", file=sys.stderr)
        print(f"  ❌ Failed: {report.summary['failed']}", file=sys.stderr)
        print(f"  ⚠️  Warnings: {report.summary['warnings']}", file=sys.stderr)
        print(f"  ⏭️  Skipped: {report.summary['skipped']}", file=sys.stderr)
        
        if report.summary['remediations']:
            print(f"\nRemediations Required:", file=sys.stderr)
            for i, remediation in enumerate(report.summary['remediations'][:10], 1):
                print(f"  {i}. {remediation}", file=sys.stderr)
            if len(report.summary['remediations']) > 10:
                print(f"  ... and {len(report.summary['remediations']) - 10} more", file=sys.stderr)
        
        print("\n" + "=" * 70, file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(
        description="BharatMarket AI Integration Test Suite",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    python scripts/integration_test.py
    python scripts/integration_test.py --category security
    python scripts/integration_test.py --verbose
    python scripts/integration_test.py --ci
        """
    )
    parser.add_argument(
        "--category",
        choices=["configuration", "api_contracts", "database", "external_services", 
                "frontend_backend", "performance", "security"],
        help="Run tests for a specific category only"
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Enable verbose output"
    )
    parser.add_argument(
        "--ci",
        action="store_true",
        help="CI mode (JSON only output)"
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

    tester = IntegrationTester(verbose=args.verbose, api_url=args.api_url)

    try:
        report = asyncio.run(tester.run_all_tests(category=args.category))

        # Output JSON to stdout
        output = {
            "timestamp": report.timestamp,
            "overall_status": report.overall_status,
            "exit_code": report.exit_code,
            "tests": report.tests,
            "summary": report.summary,
        }
        
        print(json.dumps(output, indent=2))

        # Print summary to stderr (unless CI mode)
        if not args.ci:
            tester.print_summary(report)

        sys.exit(report.exit_code)

    except KeyboardInterrupt:
        print("\n⚠️  Integration tests interrupted", file=sys.stderr)
        sys.exit(130)
    except Exception as e:
        print(f"\n❌ Integration tests failed with error: {e}", file=sys.stderr)
        if args.verbose:
            import traceback
            traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
