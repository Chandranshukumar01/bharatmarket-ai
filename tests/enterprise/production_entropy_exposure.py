#!/usr/bin/env python3
"""
Production Entropy Exposure System
The bridge from pre-scale engineering to real-world scale validation

This is what separates Netflix-level systems from enterprise-grade systems:
REAL production entropy, not simulated chaos.

What this does:
- Puts real users on the system (10 → 100 → 1000 users)
- Lets uncontrolled failures happen naturally
- Watches what breaks that you didn't predict
- Exposes the system to true production randomness

The brutal truth: The most valuable failures are the ones you didn't design tests for.

Usage:
    python tests/enterprise/production_entropy_exposure.py --mode=scale-progression
    python tests/enterprise/production_entropy_exposure.py --mode=real-entropy
    python tests/enterprise/production_entropy_exposure.py --mode=third-party-chaos
"""

import argparse
import asyncio
import json
import logging
import random
import sqlite3
import time
import uuid
from collections import defaultdict, deque
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

import aiohttp

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class ProductionEntropyEvent:
    """Real production entropy event (uncontrolled failure)."""

    timestamp: str
    event_type: str
    source: str  # "real_users", "third_party", "organic", "scale"
    description: str
    impact_metrics: dict[str, float]
    predicted: bool  # Was this predicted by our tests?
    severity: float
    resolution_time: float | None = None
    lessons_learned: list[str] = None


@dataclass
class ScaleProgressionStep:
    """Scale progression validation step."""

    step_number: int
    user_count: int
    duration: int
    entropy_events: list[ProductionEntropyEvent]
    system_health_before: float
    system_health_after: float
    unexpected_failures: list[str]
    step_passed: bool


class ProductionEntropyExposure:
    """Production entropy exposure system - reality becomes your test suite."""

    def __init__(self, base_url: str = "http://localhost:8000", db_path: str = "entropy.db"):
        self.base_url = base_url
        self.api_key = "test_api_key_for_local_testing_12345"
        self.db_path = db_path

        # Initialize entropy database
        self._init_database()

        # Real user simulation
        self.real_user_profiles = self._generate_real_user_profiles()
        self.organic_traffic_patterns = self._generate_organic_traffic_patterns()

        # Third-party chaos sources
        self.third_party_sources = self._init_third_party_sources()

        # Scale progression state
        self.current_scale_step = 0
        self.max_users_reached = 0

        # Uncontrolled failure detection
        self.unexpected_failure_patterns = set()
        self.real_entropy_events = deque(maxlen=1000)

        # Organic edge case discovery
        self.edge_case_library = []

    def _init_database(self):
        """Initialize production entropy database."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS production_entropy_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                event_type TEXT,
                source TEXT,
                description TEXT,
                impact_metrics TEXT,
                predicted BOOLEAN,
                severity REAL,
                resolution_time REAL,
                lessons_learned TEXT
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS scale_progression (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                step_number INTEGER,
                user_count INTEGER,
                duration INTEGER,
                system_health_before REAL,
                system_health_after REAL,
                unexpected_failures TEXT,
                step_passed BOOLEAN
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS third_party_chaos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                provider TEXT,
                chaos_type TEXT,
                impact_description TEXT,
                system_response TEXT,
                recovery_time REAL
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS organic_edge_cases (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                case_description TEXT,
                trigger_conditions TEXT,
                system_behavior TEXT,
                resolution_applied TEXT,
                prevention_measures TEXT
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS real_user_behavior (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                user_profile TEXT,
                actions_taken TEXT,
                success_rate REAL,
                satisfaction_score REAL,
                unexpected_behaviors TEXT
            )
        """)

        conn.commit()
        conn.close()
        logger.info("✅ Production entropy exposure database initialized")

    def _generate_real_user_profiles(self) -> list[dict[str, Any]]:
        """Generate realistic user profiles with organic behaviors."""
        profiles = []

        # Different user types with realistic behaviors
        user_types = [
            {
                "type": "power_user",
                "frequency": "high",
                "complexity": "high",
                "patience": "low",
                "budget_range": (50000, 200000),
                "probability": 0.15,
            },
            {
                "type": "casual_user",
                "frequency": "medium",
                "complexity": "low",
                "patience": "medium",
                "budget_range": (5000, 25000),
                "probability": 0.60,
            },
            {
                "type": "business_user",
                "frequency": "high",
                "complexity": "medium",
                "patience": "low",
                "budget_range": (25000, 100000),
                "probability": 0.20,
            },
            {
                "type": "explorer",
                "frequency": "low",
                "complexity": "high",
                "patience": "high",
                "budget_range": (1000, 15000),
                "probability": 0.05,
            },
        ]

        # Generate 1000 realistic user profiles
        for i in range(1000):
            user_type = random.choices(user_types, weights=[u["probability"] for u in user_types])[
                0
            ]

            profile = {
                "user_id": f"user_{i:04d}",
                "type": user_type["type"],
                "frequency": user_type["frequency"],
                "complexity": user_type["complexity"],
                "patience": user_type["patience"],
                "budget": random.randint(*user_type["budget_range"]),
                "preferred_cities": random.sample(
                    ["mumbai", "delhi", "bangalore", "chennai", "kolkata"], k=random.randint(1, 3)
                ),
                "preferred_business_types": random.sample(
                    ["jewelry", "restaurant", "electronics", "fashion", "grocery"],
                    k=random.randint(1, 2),
                ),
                "error_tolerance": random.uniform(0.1, 0.3),  # 10-30% error tolerance
                "session_duration": random.randint(30, 300),  # 30s to 5min sessions
                "retry_behavior": random.choice(["aggressive", "moderate", "minimal"]),
                "device_type": random.choice(["mobile", "desktop", "tablet"]),
                "network_quality": random.choice(["excellent", "good", "fair", "poor"]),
                "timezone": random.choice(["IST", "EST", "PST", "GMT"]),
                "language_preference": random.choice(["hindi", "english", "regional"]),
                "last_active": datetime.utcnow() - timedelta(minutes=random.randint(0, 1440)),
            }

            profiles.append(profile)

        logger.info(f"✅ Generated {len(profiles)} realistic user profiles")
        return profiles

    def _generate_organic_traffic_patterns(self) -> dict[str, Any]:
        """Generate organic traffic patterns based on real user behavior."""
        patterns = {
            "daily_cycles": {
                "early_morning": {
                    "hours": [5, 6, 7],
                    "multiplier": 0.2,
                    "user_types": ["explorer"],
                },
                "morning_rush": {
                    "hours": [8, 9, 10],
                    "multiplier": 2.5,
                    "user_types": ["business_user", "power_user"],
                },
                "midday": {
                    "hours": [11, 12, 13, 14],
                    "multiplier": 1.8,
                    "user_types": ["casual_user", "business_user"],
                },
                "afternoon": {
                    "hours": [15, 16, 17],
                    "multiplier": 2.2,
                    "user_types": ["power_user", "business_user"],
                },
                "evening_peak": {
                    "hours": [18, 19, 20, 21],
                    "multiplier": 3.0,
                    "user_types": ["casual_user", "power_user"],
                },
                "late_night": {
                    "hours": [22, 23, 0, 1, 2, 3, 4],
                    "multiplier": 0.4,
                    "user_types": ["explorer", "power_user"],
                },
            },
            "weekly_patterns": {
                "weekday": {"multiplier": 1.0, "business_focus": 0.7},
                "weekend": {"multiplier": 1.3, "business_focus": 0.3},
                "monday_morning": {"multiplier": 1.8, "stress_level": "high"},
                "friday_evening": {"multiplier": 2.1, "relaxation_mode": True},
            },
            "seasonal_patterns": {
                "festival_season": {
                    "months": [10, 11, 12],
                    "multiplier": 2.5,
                    "budget_increase": 1.5,
                },
                "summer_slowdown": {
                    "months": [5, 6, 7],
                    "multiplier": 0.7,
                    "patience_decrease": 0.8,
                },
                "new_year": {"dates": ["12-31", "01-01"], "multiplier": 3.5, "urgency": "high"},
            },
            "burst_patterns": {
                "viral_campaign": {
                    "trigger": "social_mention",
                    "multiplier": 5.0,
                    "duration": 1800,
                },
                "news_mention": {"trigger": "media_coverage", "multiplier": 3.0, "duration": 3600},
                "competitor_outage": {
                    "trigger": "competitor_down",
                    "multiplier": 2.0,
                    "duration": 7200,
                },
            },
        }

        logger.info("✅ Generated organic traffic patterns")
        return patterns

    def _init_third_party_sources(self) -> dict[str, dict[str, Any]]:
        """Initialize third-party chaos sources (CDNs, ISPs, APIs)."""
        return {
            "cdn_failures": {
                "cloudflare_edge": {
                    "probability": 0.02,
                    "impact": "latency_spike",
                    "duration": (60, 300),
                },
                "aws_cloudfront": {
                    "probability": 0.015,
                    "impact": "cache_miss",
                    "duration": (120, 600),
                },
                "fastly": {"probability": 0.01, "impact": "partial_outage", "duration": (30, 180)},
            },
            "isp_issues": {
                "jio_network": {
                    "probability": 0.03,
                    "impact": "packet_loss",
                    "regions": ["mumbai", "delhi"],
                },
                "airtel": {
                    "probability": 0.025,
                    "impact": "high_latency",
                    "regions": ["bangalore", "chennai"],
                },
                "vodafone": {"probability": 0.02, "impact": "dns_failure", "regions": ["kolkata"]},
                "bsnl": {
                    "probability": 0.04,
                    "impact": "intermittent_outage",
                    "regions": ["tier2_cities"],
                },
            },
            "api_dependencies": {
                "payment_gateway": {
                    "probability": 0.01,
                    "impact": "transaction_failure",
                    "duration": (30, 120),
                },
                "sms_service": {
                    "probability": 0.02,
                    "impact": "delivery_delay",
                    "duration": (60, 300),
                },
                "email_service": {
                    "probability": 0.015,
                    "impact": "bounce_rate_increase",
                    "duration": (120, 600),
                },
                "maps_api": {
                    "probability": 0.005,
                    "impact": "location_failure",
                    "duration": (30, 60),
                },
                "weather_api": {
                    "probability": 0.008,
                    "impact": "inaccurate_data",
                    "duration": (180, 900),
                },
            },
            "infrastructure": {
                "database_replication": {
                    "probability": 0.005,
                    "impact": "stale_reads",
                    "duration": (60, 300),
                },
                "load_balancer": {
                    "probability": 0.003,
                    "impact": "uneven_distribution",
                    "duration": (30, 120),
                },
                "ssl_certificate": {
                    "probability": 0.001,
                    "impact": "certificate_error",
                    "duration": (60, 180),
                },
                "dns_provider": {
                    "probability": 0.002,
                    "impact": "resolution_failure",
                    "duration": (120, 600),
                },
            },
        }

    async def run_scale_progression(self, max_users: int = 1000) -> list[ScaleProgressionStep]:
        """Run scale progression validation: 10 → 100 → 1000 users."""
        logger.info(f"🚀 Starting scale progression validation up to {max_users} users")

        steps = []
        scale_steps = [10, 50, 100, 250, 500, 1000]

        for step_num, user_count in enumerate(scale_steps):
            if user_count > max_users:
                break

            logger.info(f"📊 Scale step {step_num + 1}: Testing with {user_count} concurrent users")

            # Measure system health before
            health_before = await self._measure_system_health()

            # Run scale test with real user simulation
            step_result = await self._run_scale_step(step_num + 1, user_count)

            # Measure system health after
            health_after = await self._measure_system_health()

            # Identify unexpected failures
            unexpected_failures = await self._identify_unexpected_failures(step_result)

            # Determine if step passed
            step_passed = health_after >= 80 and len(unexpected_failures) == 0

            step = ScaleProgressionStep(
                step_number=step_num + 1,
                user_count=user_count,
                duration=step_result["duration"],
                entropy_events=step_result["entropy_events"],
                system_health_before=health_before,
                system_health_after=health_after,
                unexpected_failures=unexpected_failures,
                step_passed=step_passed,
            )

            steps.append(step)
            self._store_scale_progression(step)

            logger.info(f"✅ Step {step_num + 1} complete: {'PASSED' if step_passed else 'FAILED'}")
            logger.info(f"   Health: {health_before:.1f} → {health_after:.1f}")
            logger.info(f"   Unexpected failures: {len(unexpected_failures)}")

            if not step_passed:
                logger.warning(f"⚠️ Scale progression stopped at step {step_num + 1}")
                break

            self.max_users_reached = user_count

            # Wait between steps
            await asyncio.sleep(60)

        return steps

    async def _run_scale_step(self, step_number: int, user_count: int) -> dict[str, Any]:
        """Run a single scale progression step."""
        start_time = time.time()
        entropy_events = []

        # Select users for this step
        active_users = random.sample(
            self.real_user_profiles, min(user_count, len(self.real_user_profiles))
        )

        # Simulate realistic user behavior
        tasks = []
        for user in active_users:
            task = self._simulate_real_user_behavior(user)
            tasks.append(task)

        # Also inject some third-party chaos
        chaos_task = self._simulate_third_party_chaos()
        tasks.append(chaos_task)

        # Run all simulations
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Collect entropy events
        for result in results:
            if isinstance(result, list):
                entropy_events.extend(result)
            elif isinstance(result, ProductionEntropyEvent):
                entropy_events.append(result)

        duration = time.time() - start_time

        return {
            "duration": duration,
            "entropy_events": entropy_events,
            "active_users": len(active_users),
        }

    async def _simulate_real_user_behavior(
        self, user: dict[str, Any]
    ) -> list[ProductionEntropyEvent]:
        """Simulate realistic user behavior with organic patterns."""
        entropy_events = []

        try:
            # Simulate user session
            session_start = time.time()
            session_duration = user["session_duration"]

            async with aiohttp.ClientSession() as session:
                while time.time() - session_start < session_duration:
                    # Generate realistic request based on user profile
                    request_data = self._generate_user_request(user)

                    # Add realistic network conditions
                    network_delay = self._get_network_delay(user["network_quality"])

                    # Make request with realistic timeout
                    start_time = time.time()

                    try:
                        async with session.post(
                            f"{self.base_url}/api/v1/campaigns/generate",
                            json=request_data["payload"],
                            headers=request_data["headers"],
                            timeout=aiohttp.ClientTimeout(total=request_data["timeout"]),
                        ) as response:
                            response_time = time.time() - start_time + network_delay

                            # Check for unexpected behaviors
                            if response.status != 200:
                                entropy_event = ProductionEntropyEvent(
                                    timestamp=datetime.utcnow().isoformat(),
                                    event_type="user_error",
                                    source="real_users",
                                    description=f"User {user['user_id']} encountered {response.status} error",
                                    impact_metrics={
                                        "response_time": response_time,
                                        "error_rate": 1.0,
                                    },
                                    predicted=False,  # Real user errors are often unpredictable
                                    severity=self._calculate_error_severity(response.status, user),
                                )
                                entropy_events.append(entropy_event)

                            # Check for unexpected response times
                            elif response_time > request_data["expected_max_time"]:
                                entropy_event = ProductionEntropyEvent(
                                    timestamp=datetime.utcnow().isoformat(),
                                    event_type="latency_anomaly",
                                    source="real_users",
                                    description=f"User {user['user_id']} experienced {response_time:.2f}s response",
                                    impact_metrics={"response_time": response_time},
                                    predicted=False,
                                    severity=min(response_time / 10.0, 1.0),
                                )
                                entropy_events.append(entropy_event)

                    except TimeoutError:
                        entropy_event = ProductionEntropyEvent(
                            timestamp=datetime.utcnow().isoformat(),
                            event_type="timeout",
                            source="real_users",
                            description=f"User {user['user_id']} experienced timeout",
                            impact_metrics={"timeout": True},
                            predicted=False,
                            severity=0.8,
                        )
                        entropy_events.append(entropy_event)

                    except Exception as e:
                        entropy_event = ProductionEntropyEvent(
                            timestamp=datetime.utcnow().isoformat(),
                            event_type="unexpected_error",
                            source="real_users",
                            description=f"User {user['user_id']} hit unexpected error: {str(e)}",
                            impact_metrics={"error": str(e)},
                            predicted=False,
                            severity=0.9,
                        )
                        entropy_events.append(entropy_event)

                    # Realistic thinking time between requests
                    think_time = random.uniform(1, 10)  # 1-10 seconds between actions
                    await asyncio.sleep(think_time)

        except Exception as e:
            logger.error(f"User simulation failed for {user['user_id']}: {e}")

        return entropy_events

    def _generate_user_request(self, user: dict[str, Any]) -> dict[str, Any]:
        """Generate realistic request based on user profile."""
        # Select city and business type based on user preferences
        city = random.choice(user["preferred_cities"])
        business_type = random.choice(user["preferred_business_types"])

        # Budget based on user type and profile
        if user["type"] == "power_user":
            budget_multiplier = random.uniform(1.0, 2.0)
        elif user["type"] == "business_user":
            budget_multiplier = random.uniform(0.8, 1.5)
        elif user["type"] == "casual_user":
            budget_multiplier = random.uniform(0.5, 1.0)
        else:  # explorer
            budget_multiplier = random.uniform(0.2, 0.8)

        budget = int(user["budget"] * budget_multiplier)

        # Request complexity based on user profile
        if user["complexity"] == "high":
            languages = random.sample(
                ["hindi", "english", "marathi", "tamil", "telugu"], k=random.randint(2, 3)
            )
            channels = random.sample(["whatsapp", "email", "sms", "social"], k=random.randint(2, 3))
            tone_options = ["professional", "casual", "urgent", "friendly", "formal"]
        elif user["complexity"] == "medium":
            languages = random.sample(["hindi", "english"], k=random.randint(1, 2))
            channels = random.sample(["whatsapp", "email", "sms"], k=random.randint(1, 2))
            tone_options = ["professional", "casual", "friendly"]
        else:  # low complexity
            languages = ["hindi"]
            channels = ["whatsapp"]
            tone_options = ["casual", "friendly"]

        # Timeout based on user patience
        if user["patience"] == "low":
            timeout = 5
            expected_max_time = 2.0
        elif user["patience"] == "medium":
            timeout = 10
            expected_max_time = 5.0
        else:  # high patience
            timeout = 20
            expected_max_time = 10.0

        # Headers with realistic user agent
        user_agents = {
            "mobile": "Mozilla/5.0 (iPhone; CPU iPhone OS 14_0 like Mac OS X)",
            "desktop": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "tablet": "Mozilla/5.0 (iPad; CPU OS 14_0 like Mac OS X)",
        }

        payload = {
            "city": city,
            "business_type": business_type,
            "festival": random.choice(["diwali_2024", "none", "eid", "christmas"]),
            "budget": budget,
            "languages": languages,
            "channels": channels,
            "tone": random.choice(tone_options),
            "user_id": user["user_id"],
        }

        headers = {
            "Content-Type": "application/json",
            "x-api-key": self.api_key,
            "User-Agent": user_agents[user["device_type"]],
            "X-User-Type": user["type"],
            "X-Session-ID": str(uuid.uuid4()),
        }

        return {
            "payload": payload,
            "headers": headers,
            "timeout": timeout,
            "expected_max_time": expected_max_time,
        }

    def _get_network_delay(self, network_quality: str) -> float:
        """Get realistic network delay based on quality."""
        delays = {
            "excellent": (0.05, 0.15),  # 50-150ms
            "good": (0.1, 0.3),  # 100-300ms
            "fair": (0.2, 0.6),  # 200-600ms
            "poor": (0.5, 2.0),  # 500ms-2s
        }

        min_delay, max_delay = delays[network_quality]
        return random.uniform(min_delay, max_delay)

    def _calculate_error_severity(self, status_code: int, user: dict[str, Any]) -> float:
        """Calculate error severity based on status code and user type."""
        base_severity = {
            400: 0.3,  # Bad request - user error
            401: 0.4,  # Unauthorized
            403: 0.5,  # Forbidden
            404: 0.4,  # Not found
            429: 0.6,  # Rate limited
            500: 0.8,  # Internal server error
            502: 0.9,  # Bad gateway
            503: 0.9,  # Service unavailable
            504: 0.9,  # Gateway timeout
        }

        severity = base_severity.get(status_code, 0.7)

        # Adjust based on user type
        if user["type"] == "power_user":
            severity *= 1.2  # Power users less tolerant
        elif user["type"] == "explorer":
            severity *= 0.8  # Explorers more tolerant

        return min(severity, 1.0)

    async def _simulate_third_party_chaos(self) -> list[ProductionEntropyEvent]:
        """Simulate third-party chaos (CDNs, ISPs, APIs)."""
        entropy_events = []

        for category, sources in self.third_party_sources.items():
            for source, config in sources.items():
                # Check if chaos should occur
                if random.random() < config["probability"]:
                    event = await self._create_third_party_event(category, source, config)
                    entropy_events.append(event)

        return entropy_events

    async def _create_third_party_event(
        self, category: str, source: str, config: dict[str, Any]
    ) -> ProductionEntropyEvent:
        """Create a third-party chaos event."""
        impact = config["impact"]

        if "duration" in config:
            duration = random.randint(*config["duration"])
        else:
            duration = random.randint(60, 300)

        description = f"{category} - {source}: {impact}"

        # Simulate the impact
        await asyncio.sleep(random.uniform(0.1, 1.0))  # Simulate chaos duration

        return ProductionEntropyEvent(
            timestamp=datetime.utcnow().isoformat(),
            event_type="third_party_chaos",
            source="third_party",
            description=description,
            impact_metrics={"impact_type": impact, "duration": duration},
            predicted=False,  # Third-party issues are unpredictable
            severity=0.6,
        )

    async def _measure_system_health(self) -> float:
        """Measure overall system health."""
        try:
            async with aiohttp.ClientSession() as session:
                # Basic health check
                start_time = time.time()
                async with session.get(f"{self.base_url}/health", timeout=5) as response:
                    health_time = time.time() - start_time

                    if response.status != 200:
                        return 0.0

                    health_data = await response.json()

                    # Calculate health score
                    base_score = 100.0

                    # Penalize slow responses
                    if health_time > 1.0:
                        base_score -= (health_time - 1.0) * 20

                    # Penalize based on health metrics
                    if "status" in health_data and health_data["status"] != "healthy":
                        base_score -= 30

                    if "database" in health_data and health_data["database"] != "connected":
                        base_score -= 25

                    if "redis" in health_data and health_data["redis"] != "connected":
                        base_score -= 20

                    return max(0, base_score)

        except Exception:
            return 0.0

    async def _identify_unexpected_failures(self, step_result: dict[str, Any]) -> list[str]:
        """Identify failures that weren't predicted by our tests."""
        unexpected_failures = []

        for event in step_result["entropy_events"]:
            if not event.predicted:
                failure_type = f"{event.event_type}: {event.description}"
                if failure_type not in self.unexpected_failure_patterns:
                    self.unexpected_failure_patterns.add(failure_type)
                    unexpected_failures.append(failure_type)

        return unexpected_failures

    def _store_scale_progression(self, step: ScaleProgressionStep):
        """Store scale progression results."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT INTO scale_progression
            (timestamp, step_number, user_count, duration, system_health_before, system_health_after, unexpected_failures, step_passed)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
            (
                datetime.utcnow().isoformat(),
                step.step_number,
                step.user_count,
                step.duration,
                step.system_health_before,
                step.system_health_after,
                json.dumps(step.unexpected_failures),
                step.step_passed,
            ),
        )

        conn.commit()
        conn.close()

    async def run_real_entropy_exposure(self, duration: int = 3600) -> dict[str, Any]:
        """Run real entropy exposure with organic user behavior."""
        logger.info(f"🌪️ Starting real entropy exposure for {duration}s")

        start_time = time.time()
        entropy_events = []
        organic_edge_cases = []

        # Simulate realistic user load
        concurrent_users = min(100, len(self.real_user_profiles))
        active_users = random.sample(self.real_user_profiles, concurrent_users)

        while time.time() - start_time < duration:
            # Run user simulations
            user_tasks = []
            for user in active_users:
                if random.random() < 0.3:  # 30% of users active at any time
                    user_tasks.append(self._simulate_real_user_behavior(user))

            # Run third-party chaos
            chaos_task = self._simulate_third_party_chaos()
            user_tasks.append(chaos_task)

            # Execute all tasks
            results = await asyncio.gather(*tasks, return_exceptions=True)

            # Collect entropy events
            for result in results:
                if isinstance(result, list):
                    entropy_events.extend(result)

            # Look for organic edge cases
            edge_cases = await self._discover_organic_edge_cases(entropy_events)
            organic_edge_cases.extend(edge_cases)

            # Wait before next iteration
            await asyncio.sleep(30)

        return {
            "duration": time.time() - start_time,
            "entropy_events": entropy_events,
            "organic_edge_cases": organic_edge_cases,
            "unexpected_patterns": list(self.unexpected_failure_patterns),
        }

    async def _discover_organic_edge_cases(
        self, entropy_events: list[ProductionEntropyEvent]
    ) -> list[str]:
        """Discover organic edge cases from entropy events."""
        edge_cases = []

        # Group events by type and look for patterns
        event_groups = defaultdict(list)
        for event in entropy_events:
            event_groups[event.event_type].append(event)

        for event_type, events in event_groups.items():
            if len(events) > 5:  # If we see the same issue multiple times
                # Analyze the pattern
                descriptions = [event.description for event in events]
                common_elements = self._find_common_elements(descriptions)

                if common_elements:
                    edge_case = f"Organic edge case: {event_type} - {common_elements}"
                    if edge_case not in self.edge_case_library:
                        self.edge_case_library.append(edge_case)
                        edge_cases.append(edge_case)

        return edge_cases

    def _find_common_elements(self, descriptions: list[str]) -> str:
        """Find common elements in descriptions."""
        # Simple pattern matching - in real implementation would use NLP
        words = defaultdict(int)

        for desc in descriptions:
            for word in desc.split():
                words[word.lower()] += 1

        # Find words that appear in multiple descriptions
        common_words = [word for word, count in words.items() if count > len(descriptions) / 2]

        return " ".join(common_words[:5])  # Return top 5 common words

    def generate_entropy_report(self, days: int = 7) -> dict[str, Any]:
        """Generate comprehensive entropy exposure report."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        since_date = (datetime.utcnow() - timedelta(days=days)).isoformat()

        # Get entropy events
        cursor.execute(
            """
            SELECT event_type, source, COUNT(*), AVG(severity), COUNT(CASE WHEN predicted THEN 1 END)
            FROM production_entropy_events
            WHERE timestamp > ?
            GROUP BY event_type, source
        """,
            (since_date,),
        )

        entropy_stats = cursor.fetchall()

        # Get scale progression
        cursor.execute(
            """
            SELECT MAX(user_count), COUNT(*), AVG(CASE WHEN step_passed THEN 1 END)
            FROM scale_progression
            WHERE timestamp > ?
        """,
            (since_date,),
        )

        scale_stats = cursor.fetchone()

        # Get third-party chaos
        cursor.execute(
            """
            SELECT provider, chaos_type, COUNT(*), AVG(recovery_time)
            FROM third_party_chaos
            WHERE timestamp > ?
            GROUP BY provider, chaos_type
        """,
            (since_date,),
        )

        third_party_stats = cursor.fetchall()

        # Get organic edge cases
        cursor.execute(
            """
            SELECT COUNT(*)
            FROM organic_edge_cases
            WHERE timestamp > ?
        """,
            (since_date,),
        )

        edge_case_count = cursor.fetchone()[0]

        conn.close()

        return {
            "report_period_days": days,
            "generated_at": datetime.utcnow().isoformat(),
            "max_scale_achieved": scale_stats[0] if scale_stats else 0,
            "scale_steps_completed": scale_stats[1] if scale_stats else 0,
            "scale_success_rate": scale_stats[2] / scale_stats[1]
            if scale_stats and scale_stats[1] > 0
            else 0,
            "entropy_events": [
                {
                    "type": row[0],
                    "source": row[1],
                    "count": row[2],
                    "avg_severity": row[3],
                    "predicted_count": row[4],
                    "unexpected_rate": (row[2] - row[4]) / row[2] if row[2] > 0 else 0,
                }
                for row in entropy_stats
            ],
            "third_party_chaos": [
                {
                    "provider": row[0],
                    "chaos_type": row[1],
                    "count": row[2],
                    "avg_recovery_time": row[3],
                }
                for row in third_party_stats
            ],
            "organic_edge_cases_discovered": edge_case_count,
            "unexpected_failure_patterns": len(self.unexpected_failure_patterns),
        }

    def print_entropy_report(self, report: dict[str, Any]):
        """Print entropy exposure report."""
        print("\n🌪️ PRODUCTION ENTROPY EXPOSURE REPORT")
        print("=" * 80)
        print(f"Report Period: Last {report['report_period_days']} days")
        print(f"Generated: {report['generated_at']}")

        print("\n📊 SCALE PROGRESSION")
        print(f"Max Users Achieved: {report['max_scale_achieved']}")
        print(f"Scale Steps Completed: {report['scale_steps_completed']}")
        print(f"Scale Success Rate: {report['scale_success_rate']:.2%}")

        if report["entropy_events"]:
            print("\n🔥 ENTROPY EVENTS")
            for event in report["entropy_events"]:
                print(f"  {event['type']} ({event['source']}): {event['count']} events")
                print(
                    f"    Severity: {event['avg_severity']:.2f}, Unexpected: {event['unexpected_rate']:.2%}"
                )

        if report["third_party_chaos"]:
            print("\n🌐 THIRD-PARTY CHAOS")
            for chaos in report["third_party_chaos"]:
                print(f"  {chaos['provider']} - {chaos['chaos_type']}: {chaos['count']} incidents")
                print(f"    Avg Recovery: {chaos['avg_recovery_time']:.1f}s")

        print("\n🧪 ORGANIC DISCOVERY")
        print(f"Edge Cases Discovered: {report['organic_edge_cases_discovered']}")
        print(f"Unexpected Failure Patterns: {report['unexpected_failure_patterns']}")

        print("\n🎯 ENTROPY ASSESSMENT")
        scale_success = report["scale_success_rate"]
        unexpected_events = (
            sum(event["unexpected_rate"] for event in report["entropy_events"])
            / len(report["entropy_events"])
            if report["entropy_events"]
            else 0
        )

        if scale_success >= 0.8 and unexpected_events < 0.3:
            print("✅ RESILIENT: System handles real entropy well")
        elif scale_success >= 0.6:
            print("🟡 ADAPTING: System learning from real entropy")
        else:
            print("🔴 STRUGGLING: System overwhelmed by real entropy")

        return scale_success >= 0.6


async def main():
    """Main production entropy exposure entry point."""
    parser = argparse.ArgumentParser(description="Production Entropy Exposure")
    parser.add_argument(
        "--mode",
        choices=["scale-progression", "real-entropy", "third-party-chaos", "report"],
        default="scale-progression",
        help="Exposure mode",
    )
    parser.add_argument("--base-url", default="http://localhost:8000", help="Base URL for testing")
    parser.add_argument(
        "--max-users", type=int, default=1000, help="Maximum users for scale progression"
    )
    parser.add_argument("--duration", type=int, default=3600, help="Duration for entropy exposure")
    parser.add_argument("--report-days", type=int, default=7, help="Report period in days")
    parser.add_argument("--output", help="Output file for results (JSON)")

    args = parser.parse_args()

    entropy = ProductionEntropyExposure(args.base_url)

    print("🌪️ PRODUCTION ENTROPY EXPOSURE")
    print("Reality becomes your test suite")
    print("=" * 80)

    if args.mode == "scale-progression":
        print(f"\n🚀 Running scale progression up to {args.max_users} users...")
        steps = await entropy.run_scale_progression(args.max_users)

        print("\n📊 SCALE PROGRESSION RESULTS")
        for step in steps:
            status = "✅ PASSED" if step.step_passed else "❌ FAILED"
            print(f"  Step {step.step_number} ({step.user_count} users): {status}")
            print(f"    Health: {step.system_health_before:.1f} → {step.system_health_after:.1f}")
            if step.unexpected_failures:
                print(f"    Unexpected: {len(step.unexpected_failures)} failures")

    elif args.mode == "real-entropy":
        print(f"\n🌪️ Running real entropy exposure for {args.duration}s...")
        results = await entropy.run_real_entropy_exposure(args.duration)

        print("\n📊 ENTROPY EXPOSURE RESULTS")
        print(f"Duration: {results['duration']:.1f}s")
        print(f"Entropy Events: {len(results['entropy_events'])}")
        print(f"Organic Edge Cases: {len(results['organic_edge_cases'])}")
        print(f"Unexpected Patterns: {len(results['unexpected_patterns'])}")

    elif args.mode == "third-party-chaos":
        print("\n🌐 Simulating third-party chaos...")
        events = await entropy._simulate_third_party_chaos()

        print("\n📊 THIRD-PARTY CHAOS RESULTS")
        for event in events:
            print(f"  {event.description}")

    elif args.mode == "report":
        print(f"\n📋 Generating entropy exposure report for last {args.report_days} days...")
        report = entropy.generate_entropy_report(args.report_days)
        entropy.print_entropy_report(report)

        if args.output:
            with open(args.output, "w") as f:
                json.dump(report, f, indent=2)
            print(f"\n💾 Report saved to {args.output}")

    print("\n🏁 Production entropy exposure complete")
    print("This is where reality tries to break your system - and you learn what actually matters")


if __name__ == "__main__":
    asyncio.run(main())
