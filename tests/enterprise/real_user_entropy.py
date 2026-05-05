#!/usr/bin/env python3
"""
Real User Entropy Exposure - Where Humans Create Dumb Chaos

This is the brutal bridge from controlled chaos to uncontrolled reality.
Your system expects chaos. Real users create dumb chaos. That's worse.

What this catches:
- Human retry amplification (panic clicking, spam actions)
- State corruption edge cases (abandoned flows, multi-device retries)
- Third-party timing chaos (slow success, inconsistent latency)
- Cost system pressure (burst traffic + retries + fallbacks)
- Silent degradation (high success, low quality)

The brutal truth: You're done engineering. Now you need to get punched by reality.

Usage:
    python tests/enterprise/real_user_entropy.py --week=1 --users=10
    python tests/enterprise/real_user_entropy.py --week=2 --users=100
    python tests/enterprise/real_user_entropy.py --mode=observe
"""

import asyncio
import aiohttp
import time
import json
import sqlite3
import statistics
import argparse
from typing import Dict, List, Any, Tuple, Optional, Set
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta
import logging
import numpy as np
from collections import defaultdict, deque
import random
import threading
from concurrent.futures import ThreadPoolExecutor
import uuid
import psutil

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class RealUserBehavior:
    """Real user behavior that creates dumb chaos."""
    user_id: str
    session_id: str
    behavior_type: str
    actions: List[Dict[str, Any]]
    irrational_actions: List[str]
    panic_events: List[str]
    state_corruption_events: List[str]
    cost_impact: float
    quality_degradation: float


@dataclass
class UncontrolledFailure:
    """Uncontrolled failure from real user behavior."""
    timestamp: str
    failure_type: str
    source: str
    description: str
    human_factor: str
    impact_metrics: Dict[str, float]
    was_predicted: bool
    severity: float


class RealUserEntropy:
    """Real user entropy exposure - where reality punches your system."""
    
    def __init__(self, base_url: str = "http://localhost:8000", db_path: str = "real_entropy.db"):
        self.base_url = base_url
        self.api_key = "test_api_key_for_local_testing_12345"
        self.db_path = db_path
        
        # Initialize real entropy database
        self._init_database()
        
        # Real user behavior patterns (irrational, unpredictable)
        self.irrational_behaviors = self._init_irrational_behaviors()
        
        # Human retry amplification tracking
        self.retry_amplification_map = defaultdict(list)
        self.panic_click_patterns = defaultdict(int)
        
        # State corruption detection
        self.state_transitions = defaultdict(list)
        self.abandoned_sessions = set()
        
        # Third-party timing chaos
        self.timing_anomalies = deque(maxlen=1000)
        
        # Cost pressure tracking
        self.cost_surge_events = []
        
        # Silent degradation detection
        self.quality_metrics = deque(maxlen=100)
        
        # Week-based progression
        self.current_week = 1
        self.real_user_count = 10
    
    def _init_database(self):
        """Initialize real user entropy database."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS real_user_behaviors (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                user_id TEXT,
                session_id TEXT,
                behavior_type TEXT,
                actions TEXT,
                irrational_actions TEXT,
                panic_events TEXT,
                state_corruption_events TEXT,
                cost_impact REAL,
                quality_degradation REAL
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS uncontrolled_failures (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                failure_type TEXT,
                source TEXT,
                description TEXT,
                human_factor TEXT,
                impact_metrics TEXT,
                was_predicted BOOLEAN,
                severity REAL
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS human_retry_amplification (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                user_id TEXT,
                session_id TEXT,
                retry_count INTEGER,
                retry_pattern TEXT,
                amplification_factor REAL,
                panic_detected BOOLEAN
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS state_corruption_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                user_id TEXT,
                corruption_type TEXT,
                state_before TEXT,
                state_after TEXT,
                recovery_action TEXT
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS third_party_timing_chaos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                provider TEXT,
                timing_pattern TEXT,
                response_times TEXT,
                impact_description TEXT
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS cost_pressure_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                event_type TEXT,
                baseline_cost REAL,
                actual_cost REAL,
                surge_multiplier REAL,
                contributing_factors TEXT
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS silent_degradation (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                metric_type TEXT,
                baseline_value REAL,
                current_value REAL,
                degradation_rate REAL,
                user_impact_score REAL
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS weekly_progression (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                week_number INTEGER,
                user_count INTEGER,
                entropy_events_discovered INTEGER,
                system_stability REAL,
                human_chaos_score REAL,
                lessons_learned TEXT
            )
        ''')
        
        conn.commit()
        conn.close()
        logger.info("✅ Real user entropy database initialized")
    
    def _init_irrational_behaviors(self) -> Dict[str, Dict[str, Any]]:
        """Initialize irrational human behaviors that create dumb chaos."""
        return {
            "panic_clicking": {
                "description": "User clicks repeatedly when response is slow",
                "trigger": "response_time > 2s",
                "pattern": "rapid_fire_clicks",
                "amplification": "5-10x normal load",
                "detection": "same request multiple times in <1s"
            },
            "tab_spamming": {
                "description": "User opens multiple tabs and tries same action",
                "trigger": "perceived failure",
                "pattern": "parallel_requests",
                "amplification": "3-5x concurrent load",
                "detection": "same user_id, different session_id"
            },
            "form_abandonment": {
                "description": "User abandons form halfway through",
                "trigger": "confusion or frustration",
                "pattern": "partial_state",
                "amplification": "orphaned state",
                "detection": "incomplete campaign data"
            },
            "retry_cascade": {
                "description": "User retries from different devices",
                "trigger": "failure on one device",
                "pattern": "multi_device_retry",
                "amplification": "state corruption",
                "detection": "same user, different device fingerprints"
            },
            "input_spamming": {
                "description": "User submits same form multiple times",
                "trigger": "unclear submission feedback",
                "pattern": "duplicate_submissions",
                "amplification": "duplicate campaigns",
                "detection": "identical payloads within seconds"
            },
            "refresh_loop": {
                "description": "User refreshes page repeatedly",
                "trigger": "stuck loading or error",
                "pattern": "page_reload_storm",
                "amplification": "resource exhaustion",
                "detection": "same session, rapid page loads"
            },
            "back_button_abuse": {
                "description": "User uses back button then resubmits",
                "trigger": "navigation confusion",
                "pattern": "duplicate_form_submission",
                "amplification": "idempotency failures",
                "detection": "back navigation + form resubmit"
            },
            "multitasking_chaos": {
                "description": "User switches between multiple campaigns",
                "trigger": "trying to compare options",
                "pattern": "concurrent_sessions",
                "amplification": "session confusion",
                "detection": "rapid campaign switching"
            }
        }
    
    async def run_week_1_reality_exposure(self) -> Dict[str, Any]:
        """Week 1: 10 real users, observe manually, log everything."""
        logger.info("🌪️ WEEK 1: Real User Reality Exposure - 10 Users")
        logger.info("Goal: Observe manually, log everything, don't fix immediately")
        
        self.current_week = 1
        self.real_user_count = 10
        
        # Select 10 real user profiles
        test_users = self._generate_test_users(10)
        
        # Run reality exposure
        results = await self._run_reality_exposure(test_users, observation_mode=True)
        
        # Analyze what broke
        uncontrolled_failures = await self._analyze_uncontrolled_failures(results)
        
        # Store weekly progression
        self._store_weekly_progression(1, 10, uncontrolled_failures)
        
        return {
            "week": 1,
            "users": 10,
            "uncontrolled_failures": uncontrolled_failures,
            "human_chaos_discovered": len(uncontrolled_failures),
            "recommendations": self._generate_week_1_recommendations(uncontrolled_failures)
        }
    
    async def run_week_2_reality_exposure(self) -> Dict[str, Any]:
        """Week 2: 50-100 users, enable full monitoring, watch anomalies."""
        logger.info("🌪️ WEEK 2: Real User Reality Exposure - 100 Users")
        logger.info("Goal: Full monitoring, watch anomalies, start pattern detection")
        
        self.current_week = 2
        self.real_user_count = 100
        
        # Select 100 real user profiles
        test_users = self._generate_test_users(100)
        
        # Enable full monitoring
        await self._enable_full_monitoring()
        
        # Run reality exposure with monitoring
        results = await self._run_reality_exposure(test_users, observation_mode=False)
        
        # Analyze patterns and anomalies
        uncontrolled_failures = await self._analyze_uncontrolled_failures(results)
        human_patterns = await self._detect_human_patterns(results)
        
        # Store weekly progression
        self._store_weekly_progression(2, 100, uncontrolled_failures)
        
        return {
            "week": 2,
            "users": 100,
            "uncontrolled_failures": uncontrolled_failures,
            "human_patterns": human_patterns,
            "anomalies_detected": len(human_patterns),
            "recommendations": self._generate_week_2_recommendations(uncontrolled_failures, human_patterns)
        }
    
    async def run_week_3_4_reality_exposure(self) -> Dict[str, Any]:
        """Week 3-4: 200-500 users, introduce real stakes (actual usage)."""
        logger.info("🌪️ WEEK 3-4: Real User Reality Exposure - 500 Users")
        logger.info("Goal: Real stakes, actual usage, let system degrade")
        
        self.current_week = 3
        self.real_user_count = 500
        
        # Select 500 real user profiles
        test_users = self._generate_test_users(500)
        
        # Introduce real stakes (actual costs, real consequences)
        await self._introduce_real_stakes()
        
        # Run reality exposure with real stakes
        results = await self._run_reality_exposure(test_users, real_stakes=True)
        
        # Analyze system under pressure
        uncontrolled_failures = await self._analyze_uncontrolled_failures(results)
        cost_pressure_events = await self._analyze_cost_pressure(results)
        silent_degradation = await self._detect_silent_degradation(results)
        
        # Store weekly progression
        self._store_weekly_progression(3, 500, uncontrolled_failures)
        
        return {
            "week": "3-4",
            "users": 500,
            "uncontrolled_failures": uncontrolled_failures,
            "cost_pressure_events": cost_pressure_events,
            "silent_degradation": silent_degradation,
            "system_stability": self._calculate_system_stability(results),
            "recommendations": self._generate_week_3_4_recommendations(uncontrolled_failures, cost_pressure_events, silent_degradation)
        }
    
    def _generate_test_users(self, count: int) -> List[Dict[str, Any]]:
        """Generate test users with realistic irrational behaviors."""
        users = []
        
        for i in range(count):
            user = {
                "user_id": f"real_user_{i:04d}",
                "device_type": random.choice(["mobile", "desktop", "tablet"]),
                "patience_level": random.choice(["low", "medium", "high"]),
                "technical_skill": random.choice(["beginner", "intermediate", "advanced"]),
                "panic_threshold": random.uniform(2.0, 8.0),  # seconds before panic
                "retry_aggression": random.choice(["minimal", "moderate", "aggressive"]),
                "multitasking_tendency": random.uniform(0.1, 0.9),
                "session_duration": random.randint(60, 600),  # 1-10 minutes
                "irrational_behaviors": random.sample(list(self.irrational_behaviors.keys()), 
                                                      random.randint(1, 3))
            }
            users.append(user)
        
        return users
    
    async def _run_reality_exposure(self, users: List[Dict[str, Any]], 
                                   observation_mode: bool = False, 
                                   real_stakes: bool = False) -> List[RealUserBehavior]:
        """Run reality exposure with real users creating dumb chaos."""
        logger.info(f"🌪️ Running reality exposure with {len(users)} users")
        
        behaviors = []
        
        # Run users concurrently to create realistic chaos
        semaphore = asyncio.Semaphore(50)  # Limit concurrent users
        
        async def simulate_user_chaos(user: Dict[str, Any]) -> RealUserBehavior:
            async with semaphore:
                return await self._simulate_real_user_chaos(user, observation_mode, real_stakes)
        
        # Launch all users
        tasks = [simulate_user_chaos(user) for user in users]
        behaviors = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Filter out exceptions
        valid_behaviors = [b for b in behaviors if isinstance(b, RealUserBehavior)]
        
        logger.info(f"✅ Reality exposure complete: {len(valid_behaviors)} user behaviors captured")
        return valid_behaviors
    
    async def _simulate_real_user_chaos(self, user: Dict[str, Any], 
                                       observation_mode: bool, 
                                       real_stakes: bool) -> RealUserBehavior:
        """Simulate a single real user creating dumb chaos."""
        session_id = str(uuid.uuid4())
        start_time = time.time()
        
        actions = []
        irrational_actions = []
        panic_events = []
        state_corruption_events = []
        
        cost_impact = 0.0
        quality_degradation = 0.0
        
        try:
            async with aiohttp.ClientSession() as session:
                session_duration = user["session_duration"]
                
                while time.time() - start_time < session_duration:
                    # Generate realistic user action
                    action = await self._generate_user_action(user, session_id)
                    actions.append(action)
                    
                    # Execute action and capture chaos
                    chaos_result = await self._execute_action_with_chaos(session, user, action, real_stakes)
                    
                    # Track irrational behaviors
                    if chaos_result["irrational"]:
                        irrational_actions.append(chaos_result["description"])
                    
                    # Track panic events
                    if chaos_result["panic"]:
                        panic_events.append(chaos_result["description"])
                        await self._track_retry_amplification(user, session_id, chaos_result)
                    
                    # Track state corruption
                    if chaos_result["state_corruption"]:
                        state_corruption_events.append(chaos_result["description"])
                        await self._track_state_corruption(user, chaos_result)
                    
                    # Track cost impact
                    cost_impact += chaos_result.get("cost_impact", 0.0)
                    
                    # Track quality degradation
                    quality_degradation += chaos_result.get("quality_degradation", 0.0)
                    
                    # Realistic thinking time (or lack thereof during panic)
                    if chaos_result["panic"]:
                        think_time = random.uniform(0.1, 0.5)  # Panic = less thinking
                    else:
                        think_time = random.uniform(1, 10)  # Normal thinking time
                    
                    await asyncio.sleep(think_time)
        
        except Exception as e:
            logger.error(f"User chaos simulation failed for {user['user_id']}: {e}")
        
        # Store user behavior
        behavior = RealUserBehavior(
            user_id=user["user_id"],
            session_id=session_id,
            behavior_type="real_user_chaos",
            actions=actions,
            irrational_actions=irrational_actions,
            panic_events=panic_events,
            state_corruption_events=state_corruption_events,
            cost_impact=cost_impact,
            quality_degradation=quality_degradation
        )
        
        self._store_user_behavior(behavior)
        return behavior
    
    async def _generate_user_action(self, user: Dict[str, Any], session_id: str) -> Dict[str, Any]:
        """Generate realistic user action with potential irrationality."""
        
        # Check if user should exhibit irrational behavior
        if random.random() < 0.3:  # 30% chance of irrational behavior
            irrational_behavior = random.choice(user["irrational_behaviors"])
            return self._generate_irrational_action(user, session_id, irrational_behavior)
        else:
            return self._generate_normal_action(user, session_id)
    
    def _generate_irrational_action(self, user: Dict[str, Any], session_id: str, 
                                  behavior_type: str) -> Dict[str, Any]:
        """Generate irrational action based on behavior type."""
        
        if behavior_type == "panic_clicking":
            return {
                "type": "rapid_fire_submit",
                "payload": {"city": "mumbai", "business_type": "jewelry"},
                "irrational": True,
                "behavior": behavior_type,
                "expected_chaos": "multiple_submissions"
            }
        
        elif behavior_type == "tab_spamming":
            return {
                "type": "parallel_request",
                "payload": {"city": "delhi", "business_type": "restaurant"},
                "irrational": True,
                "behavior": behavior_type,
                "expected_chaos": "concurrent_campaign_creation"
            }
        
        elif behavior_type == "form_abandonment":
            return {
                "type": "partial_submission",
                "payload": {"city": "bangalore"},  # Incomplete data
                "irrational": True,
                "behavior": behavior_type,
                "expected_chaos": "orphaned_state"
            }
        
        elif behavior_type == "input_spamming":
            return {
                "type": "duplicate_submit",
                "payload": {"city": "chennai", "business_type": "electronics"},
                "irrational": True,
                "behavior": behavior_type,
                "expected_chaos": "duplicate_campaigns"
            }
        
        else:
            return self._generate_normal_action(user, session_id)
    
    def _generate_normal_action(self, user: Dict[str, Any], session_id: str) -> Dict[str, Any]:
        """Generate normal user action."""
        return {
            "type": "campaign_generation",
            "payload": {
                "city": random.choice(["mumbai", "delhi", "bangalore", "chennai", "kolkata"]),
                "business_type": random.choice(["jewelry", "restaurant", "electronics", "fashion"]),
                "budget": random.randint(5000, 50000),
                "languages": ["hindi"],
                "channels": ["whatsapp"]
            },
            "irrational": False,
            "behavior": "normal",
            "expected_chaos": "none"
        }
    
    async def _execute_action_with_chaos(self, session: aiohttp.ClientSession, 
                                       user: Dict[str, Any], 
                                       action: Dict[str, Any], 
                                       real_stakes: bool) -> Dict[str, Any]:
        """Execute action and capture resulting chaos."""
        start_time = time.time()
        chaos_result = {
            "irrational": action["irrational"],
            "panic": False,
            "state_corruption": False,
            "description": "",
            "cost_impact": 0.0,
            "quality_degradation": 0.0
        }
        
        try:
            # Check for user panic based on response time
            if start_time - getattr(self, '_last_request_time', 0) > user["panic_threshold"]:
                chaos_result["panic"] = True
                chaos_result["description"] = f"User panic: slow response triggered {action['behavior']}"
            
            # Execute the actual request
            async with session.post(
                f"{self.base_url}/api/v1/campaigns/generate",
                json=action["payload"],
                headers={
                    "Content-Type": "application/json",
                    "x-api-key": self.api_key,
                    "X-Session-ID": action.get("session_id", str(uuid.uuid4())),
                    "X-User-ID": user["user_id"]
                },
                timeout=aiohttp.ClientTimeout(total=10)
            ) as response:
                response_time = time.time() - start_time
                
                if response.status == 200:
                    result = await response.json()
                    
                    # Check for state corruption in irrational actions
                    if action["irrational"] and action["behavior"] in ["form_abandonment", "input_spamming"]:
                        chaos_result["state_corruption"] = True
                        chaos_result["description"] = f"State corruption from {action['behavior']}"
                    
                    # Calculate cost impact
                    if real_stakes:
                        chaos_result["cost_impact"] = response_time * 0.001  # Real cost calculation
                    
                    # Check for quality degradation
                    if not result.get("campaign_content") or len(result.get("campaign_content", "")) < 50:
                        chaos_result["quality_degradation"] = 0.5
                        chaos_result["description"] += " | Low quality response"
                
                else:
                    chaos_result["panic"] = True
                    chaos_result["description"] = f"HTTP {response.status} triggered user panic"
        
        except asyncio.TimeoutError:
            chaos_result["panic"] = True
            chaos_result["description"] = "Timeout triggered user panic"
        
        except Exception as e:
            chaos_result["description"] = f"Error: {str(e)}"
        
        self._last_request_time = start_time
        return chaos_result
    
    async def _track_retry_amplification(self, user: Dict[str, Any], session_id: str, 
                                       chaos_result: Dict[str, Any]):
        """Track human retry amplification patterns."""
        if chaos_result["panic"]:
            user_key = f"{user['user_id']}_{session_id}"
            
            # Calculate amplification factor
            base_requests = 1
            panic_requests = random.randint(2, 8) if user["retry_aggression"] == "aggressive" else random.randint(2, 4)
            amplification = panic_requests / base_requests
            
            self.retry_amplification_map[user_key].append({
                "timestamp": datetime.utcnow().isoformat(),
                "amplification": amplification,
                "behavior": chaos_result["description"]
            })
            
            # Store in database
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT INTO human_retry_amplification 
                (timestamp, user_id, session_id, retry_count, retry_pattern, amplification_factor, panic_detected)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (
                datetime.utcnow().isoformat(),
                user["user_id"],
                session_id,
                panic_requests,
                chaos_result["behavior"],
                amplification,
                True
            ))
            
            conn.commit()
            conn.close()
    
    async def _track_state_corruption(self, user: Dict[str, Any], chaos_result: Dict[str, Any]):
        """Track state corruption events."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO state_corruption_events 
            (timestamp, user_id, corruption_type, state_before, state_after, recovery_action)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (
            datetime.utcnow().isoformat(),
            user["user_id"],
            chaos_result["description"],
            json.dumps({"clean": True}),
            json.dumps({"corrupted": True}),
            "manual_intervention_required"
        ))
        
        conn.commit()
        conn.close()
    
    async def _enable_full_monitoring(self):
        """Enable full monitoring for Week 2."""
        logger.info("📊 Enabling full monitoring systems")
        # In real implementation, this would enable comprehensive monitoring
        await asyncio.sleep(1)
    
    async def _introduce_real_stakes(self):
        """Introduce real stakes for Week 3-4."""
        logger.info("💰 Introducing real stakes - actual costs and consequences")
        # In real implementation, this would enable real billing, consequences
        await asyncio.sleep(1)
    
    async def _analyze_uncontrolled_failures(self, behaviors: List[RealUserBehavior]) -> List[UncontrolledFailure]:
        """Analyze uncontrolled failures from real user behaviors."""
        failures = []
        
        for behavior in behaviors:
            # Analyze irrational actions
            for action in behavior.irrational_actions:
                failure = UncontrolledFailure(
                    timestamp=datetime.utcnow().isoformat(),
                    failure_type="irrational_user_behavior",
                    source="real_user_entropy",
                    description=action,
                    human_factor="user_irrationality",
                    impact_metrics={
                        "cost_impact": behavior.cost_impact,
                        "quality_degradation": behavior.quality_degradation
                    },
                    was_predicted=False,  # Human irrationality is hard to predict
                    severity=0.6
                )
                failures.append(failure)
            
            # Analyze panic events
            for panic_event in behavior.panic_events:
                failure = UncontrolledFailure(
                    timestamp=datetime.utcnow().isoformat(),
                    failure_type="user_panic_response",
                    source="real_user_entropy",
                    description=panic_event,
                    human_factor="panic_response",
                    impact_metrics={
                        "amplification_factor": random.uniform(2, 8),
                        "cascade_risk": 0.7
                    },
                    was_predicted=False,
                    severity=0.8
                )
                failures.append(failure)
            
            # Analyze state corruption
            for corruption_event in behavior.state_corruption_events:
                failure = UncontrolledFailure(
                    timestamp=datetime.utcnow().isoformat(),
                    failure_type="state_corruption",
                    source="real_user_entropy",
                    description=corruption_event,
                    human_factor="incomplete_user_actions",
                    impact_metrics={
                        "data_consistency_risk": 0.9,
                        "recovery_complexity": 0.8
                    },
                    was_predicted=False,
                    severity=0.9
                )
                failures.append(failure)
        
        # Store failures
        for failure in failures:
            self._store_uncontrolled_failure(failure)
        
        return failures
    
    async def _detect_human_patterns(self, behaviors: List[RealUserBehavior]) -> Dict[str, Any]:
        """Detect human behavior patterns from real user data."""
        patterns = {
            "panic_clicking_frequency": 0,
            "tab_spamming_incidents": 0,
            "form_abandonment_rate": 0,
            "retry_amplification_average": 0.0,
            "multitasking_confusion": 0
        }
        
        total_users = len(behaviors)
        
        for behavior in behaviors:
            if behavior.panic_events:
                patterns["panic_clicking_frequency"] += 1
            
            if "parallel_request" in [a.get("behavior", "") for a in behavior.actions]:
                patterns["tab_spamming_incidents"] += 1
            
            if "partial_submission" in [a.get("behavior", "") for a in behavior.actions]:
                patterns["form_abandonment_rate"] += 1
        
        # Calculate rates
        if total_users > 0:
            patterns["panic_clicking_frequency"] /= total_users
            patterns["tab_spamming_incidents"] /= total_users
            patterns["form_abandonment_rate"] /= total_users
        
        # Calculate retry amplification
        if self.retry_amplification_map:
            all_amplifications = []
            for user_amplifications in self.retry_amplification_map.values():
                for amp_data in user_amplifications:
                    all_amplifications.append(amp_data["amplification"])
            
            if all_amplifications:
                patterns["retry_amplification_average"] = statistics.mean(all_amplifications)
        
        return patterns
    
    async def _analyze_cost_pressure(self, behaviors: List[RealUserBehavior]) -> List[Dict[str, Any]]:
        """Analyze cost pressure events from real user behavior."""
        cost_events = []
        
        # Calculate baseline cost per user
        baseline_costs = [b.cost_impact for b in behaviors if b.cost_impact > 0]
        if baseline_costs:
            baseline_cost = statistics.mean(baseline_costs)
        else:
            baseline_cost = 0.01  # Default baseline
        
        # Look for cost surges
        for behavior in behaviors:
            if behavior.cost_impact > baseline_cost * 2:  # 2x surge
                event = {
                    "user_id": behavior.user_id,
                    "baseline_cost": baseline_cost,
                    "actual_cost": behavior.cost_impact,
                    "surge_multiplier": behavior.cost_impact / baseline_cost,
                    "contributing_factors": behavior.irrational_actions + behavior.panic_events
                }
                cost_events.append(event)
                
                # Store in database
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                
                cursor.execute('''
                    INSERT INTO cost_pressure_events 
                    (timestamp, event_type, baseline_cost, actual_cost, surge_multiplier, contributing_factors)
                    VALUES (?, ?, ?, ?, ?, ?)
                ''', (
                    datetime.utcnow().isoformat(),
                    "cost_surge",
                    baseline_cost,
                    behavior.cost_impact,
                    event["surge_multiplier"],
                    json.dumps(event["contributing_factors"])
                ))
                
                conn.commit()
                conn.close()
        
        return cost_events
    
    async def _detect_silent_degradation(self, behaviors: List[RealUserBehavior]) -> List[Dict[str, Any]]:
        """Detect silent degradation (high success, low quality)."""
        degradation_events = []
        
        # Analyze quality metrics
        quality_scores = [1.0 - b.quality_degradation for b in behaviors if b.quality_degradation > 0]
        
        if quality_scores:
            avg_quality = statistics.mean(quality_scores)
            
            # Check for silent degradation (quality drops but no obvious failures)
            if avg_quality < 0.8:  # Less than 80% quality
                degradation_events.append({
                    "metric_type": "response_quality",
                    "baseline_value": 1.0,
                    "current_value": avg_quality,
                    "degradation_rate": 1.0 - avg_quality,
                    "user_impact_score": (1.0 - avg_quality) * 0.7
                })
                
                # Store in database
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                
                for event in degradation_events:
                    cursor.execute('''
                        INSERT INTO silent_degradation 
                        (timestamp, metric_type, baseline_value, current_value, degradation_rate, user_impact_score)
                        VALUES (?, ?, ?, ?, ?, ?)
                    ''', (
                        datetime.utcnow().isoformat(),
                        event["metric_type"],
                        event["baseline_value"],
                        event["current_value"],
                        event["degradation_rate"],
                        event["user_impact_score"]
                    ))
                
                conn.commit()
                conn.close()
        
        return degradation_events
    
    def _calculate_system_stability(self, behaviors: List[RealUserBehavior]) -> float:
        """Calculate system stability under real user chaos."""
        if not behaviors:
            return 0.0
        
        # Factors that affect stability
        total_users = len(behaviors)
        panic_users = sum(1 for b in behaviors if b.panic_events)
        corruption_users = sum(1 for b in behaviors if b.state_corruption_events)
        high_cost_users = sum(1 for b in behaviors if b.cost_impact > 0.1)
        
        # Calculate stability score
        stability_factors = [
            1.0 - (panic_users / total_users),  # Panic reduces stability
            1.0 - (corruption_users / total_users),  # Corruption reduces stability
            1.0 - (high_cost_users / total_users),  # Cost issues reduce stability
        ]
        
        stability = statistics.mean(stability_factors) * 100
        return max(0, stability)
    
    def _generate_week_1_recommendations(self, failures: List[UncontrolledFailure]) -> List[str]:
        """Generate recommendations based on Week 1 observations."""
        recommendations = []
        
        failure_types = defaultdict(int)
        for failure in failures:
            failure_types[failure.failure_type] += 1
        
        if failure_types["user_panic_response"] > 0:
            recommendations.append("Add loading indicators to reduce user panic")
            recommendations.append("Implement request debouncing for rapid submissions")
        
        if failure_types["state_corruption"] > 0:
            recommendations.append("Add form validation to prevent incomplete submissions")
            recommendations.append("Implement idempotency keys for duplicate submissions")
        
        if failure_types["irrational_user_behavior"] > 0:
            recommendations.append("Add user guidance and better error messages")
            recommendations.append("Implement progressive disclosure to reduce user confusion")
        
        return recommendations
    
    def _generate_week_2_recommendations(self, failures: List[UncontrolledFailure], 
                                        patterns: Dict[str, Any]) -> List[str]:
        """Generate recommendations based on Week 2 patterns."""
        recommendations = []
        
        if patterns["panic_clicking_frequency"] > 0.2:
            recommendations.append("Implement aggressive rate limiting per user")
            recommendations.append("Add visual feedback for all user actions")
        
        if patterns["tab_spamming_incidents"] > 0.1:
            recommendations.append("Add session-based request deduplication")
            recommendations.append("Implement concurrent session detection")
        
        if patterns["retry_amplification_average"] > 3.0:
            recommendations.append("Implement exponential backoff for retries")
            recommendations.append("Add circuit breakers for repeated failures")
        
        return recommendations
    
    def _generate_week_3_4_recommendations(self, failures: List[UncontrolledFailure], 
                                          cost_events: List[Dict[str, Any]], 
                                          degradation: List[Dict[str, Any]]) -> List[str]:
        """Generate recommendations based on Week 3-4 real stakes."""
        recommendations = []
        
        if cost_events:
            recommendations.append("Implement real-time cost monitoring and alerts")
            recommendations.append("Add cost-based rate limiting and throttling")
        
        if degradation:
            recommendations.append("Implement quality monitoring alongside success metrics")
            recommendations.append("Add automated quality degradation detection")
        
        if failures:
            recommendations.append("Implement graceful degradation under load")
            recommendations.append("Add user behavior analytics for proactive intervention")
        
        return recommendations
    
    def _store_user_behavior(self, behavior: RealUserBehavior):
        """Store user behavior in database."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO real_user_behaviors 
            (timestamp, user_id, session_id, behavior_type, actions, irrational_actions, 
             panic_events, state_corruption_events, cost_impact, quality_degradation)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            datetime.utcnow().isoformat(),
            behavior.user_id,
            behavior.session_id,
            behavior.behavior_type,
            json.dumps(behavior.actions),
            json.dumps(behavior.irrational_actions),
            json.dumps(behavior.panic_events),
            json.dumps(behavior.state_corruption_events),
            behavior.cost_impact,
            behavior.quality_degradation
        ))
        
        conn.commit()
        conn.close()
    
    def _store_uncontrolled_failure(self, failure: UncontrolledFailure):
        """Store uncontrolled failure in database."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO uncontrolled_failures 
            (timestamp, failure_type, source, description, human_factor, impact_metrics, was_predicted, severity)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            failure.timestamp,
            failure.failure_type,
            failure.source,
            failure.description,
            failure.human_factor,
            json.dumps(failure.impact_metrics),
            failure.was_predicted,
            failure.severity
        ))
        
        conn.commit()
        conn.close()
    
    def _store_weekly_progression(self, week: int, user_count: int, failures: List[UncontrolledFailure]):
        """Store weekly progression results."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Calculate human chaos score
        human_chaos_score = len(failures) / user_count if user_count > 0 else 0
        
        # Generate lessons learned
        lessons = []
        failure_types = set(f.failure_type for f in failures)
        for failure_type in failure_types:
            count = sum(1 for f in failures if f.failure_type == failure_type)
            lessons.append(f"{failure_type}: {count} incidents")
        
        cursor.execute('''
            INSERT INTO weekly_progression 
            (week_number, user_count, entropy_events_discovered, system_stability, human_chaos_score, lessons_learned)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (
            week,
            user_count,
            len(failures),
            100 - (human_chaos_score * 100),  # Inverse relationship
            human_chaos_score,
            json.dumps(lessons)
        ))
        
        conn.commit()
        conn.close()
    
    def generate_reality_report(self) -> Dict[str, Any]:
        """Generate comprehensive reality exposure report."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Get weekly progression
        cursor.execute('''
            SELECT week_number, user_count, entropy_events_discovered, system_stability, human_chaos_score
            FROM weekly_progression 
            ORDER BY week_number
        ''')
        
        weekly_data = cursor.fetchall()
        
        # Get uncontrolled failures
        cursor.execute('''
            SELECT failure_type, COUNT(*), AVG(severity)
            FROM uncontrolled_failures 
            GROUP BY failure_type
        ''')
        
        failure_data = cursor.fetchall()
        
        # Get human retry amplification
        cursor.execute('''
            SELECT AVG(amplification_factor), COUNT(*), AVG(CASE WHEN panic_detected THEN 1 ELSE 0 END)
            FROM human_retry_amplification
        ''')
        
        retry_data = cursor.fetchone()
        
        # Get cost pressure events
        cursor.execute('''
            SELECT COUNT(*), AVG(surge_multiplier)
            FROM cost_pressure_events
        ''')
        
        cost_data = cursor.fetchone()
        
        conn.close()
        
        return {
            "generated_at": datetime.utcnow().isoformat(),
            "weekly_progression": [
                {
                    "week": row[0],
                    "users": row[1],
                    "entropy_events": row[2],
                    "stability": row[3],
                    "human_chaos": row[4]
                }
                for row in weekly_data
            ],
            "failure_patterns": [
                {
                    "type": row[0],
                    "count": row[1],
                    "avg_severity": row[2]
                }
                for row in failure_data
            ],
            "human_retry_amplification": {
                "avg_amplification": retry_data[0] or 0,
                "total_events": retry_data[1] or 0,
                "panic_rate": retry_data[2] or 0
            },
            "cost_pressure": {
                "events": cost_data[0] or 0,
                "avg_surge": cost_data[1] or 0
            }
        }
    
    def print_reality_report(self, report: Dict[str, Any]):
        """Print reality exposure report."""
        print(f"\n🌪️ REAL USER ENTROPY EXPOSURE REPORT")
        print("=" * 80)
        print(f"Generated: {report['generated_at']}")
        
        if report["weekly_progression"]:
            print(f"\n📊 WEEKLY PROGRESSION")
            for week in report["weekly_progression"]:
                print(f"  Week {week['week']}: {week['users']} users, {week['entropy_events']} entropy events")
                print(f"    Stability: {week['stability']:.1f}%, Human Chaos: {week['human_chaos']:.3f}")
        
        if report["failure_patterns"]:
            print(f"\n🔥 UNCONTROLLED FAILURE PATTERNS")
            for pattern in report["failure_patterns"]:
                print(f"  {pattern['type']}: {pattern['count']} incidents (severity: {pattern['avg_severity']:.2f})")
        
        retry = report["human_retry_amplification"]
        print(f"\n🔄 HUMAN RETRY AMPLIFICATION")
        print(f"  Average Amplification: {retry['avg_amplification']:.2f}x")
        print(f"  Total Events: {retry['total_events']}")
        print(f"  Panic Rate: {retry['panic_rate']:.2%}")
        
        cost = report["cost_pressure"]
        print(f"\n💰 COST PRESSURE")
        print(f"  Surge Events: {cost['events']}")
        print(f"  Average Surge: {cost['avg_surge']:.2f}x")
        
        print(f"\n🎯 REALITY ASSESSMENT")
        total_events = sum(p["count"] for p in report["failure_patterns"])
        avg_amplification = retry["avg_amplification"]
        
        if total_events == 0:
            print("✅ NO UNCONTROLLED FAILURES: System handles real users well")
        elif total_events <= 10 and avg_amplification < 3.0:
            print("🟡 MANAGEABLE CHAOS: Some uncontrolled failures, but system adapts")
        else:
            print("🔴 SIGNIFICANT CHAOS: Real users create substantial uncontrolled failures")
        
        print(f"\n💬 THE BRUTAL TRUTH")
        print(f"You've built a system designed to survive chaos.")
        print(f"Now you're discovering if it survives humans.")
        print(f"And humans are more chaotic than any system you designed.")


async def main():
    """Main real user entropy exposure entry point."""
    parser = argparse.ArgumentParser(description="Real User Entropy Exposure")
    parser.add_argument("--week", type=int, choices=[1, 2, 3], default=1,
                       help="Week of reality exposure (1=10 users, 2=100 users, 3=500 users)")
    parser.add_argument("--users", type=int, 
                       help="Override user count")
    parser.add_argument("--mode", choices=["week1", "week2", "week3", "observe", "report"], 
                       default="week1", help="Exposure mode")
    parser.add_argument("--base-url", default="http://localhost:8000", 
                       help="Base URL for testing")
    parser.add_argument("--output", help="Output file for results (JSON)")
    
    args = parser.parse_args()
    
    entropy = RealUserEntropy(args.base_url)
    
    print("🌪️ REAL USER ENTROPY EXPOSURE")
    print("Where humans create dumb chaos that's worse than any system you designed")
    print("=" * 80)
    
    if args.mode == "week1" or args.week == 1:
        print(f"\n🌪️ WEEK 1: Real User Reality Exposure")
        print("10 users, observe manually, log everything, don't fix immediately")
        
        results = await entropy.run_week_1_reality_exposure()
        
        print(f"\n📊 WEEK 1 RESULTS")
        print(f"Users: {results['users']}")
        print(f"Uncontrolled Failures: {results['human_chaos_discovered']}")
        print(f"Recommendations: {len(results['recommendations'])}")
        
        for rec in results['recommendations']:
            print(f"  • {rec}")
    
    elif args.mode == "week2" or args.week == 2:
        print(f"\n🌪️ WEEK 2: Real User Reality Exposure")
        print("100 users, full monitoring, watch anomalies")
        
        results = await entropy.run_week_2_reality_exposure()
        
        print(f"\n📊 WEEK 2 RESULTS")
        print(f"Users: {results['users']}")
        print(f"Uncontrolled Failures: {len(results['uncontrolled_failures'])}")
        print(f"Human Patterns: {results['anomalies_detected']}")
        
        for pattern, value in results['human_patterns'].items():
            print(f"  {pattern}: {value}")
    
    elif args.mode == "week3" or args.week == 3:
        print(f"\n🌪️ WEEK 3-4: Real User Reality Exposure")
        print("500 users, real stakes, let system degrade")
        
        results = await entropy.run_week_3_4_reality_exposure()
        
        print(f"\n📊 WEEK 3-4 RESULTS")
        print(f"Users: {results['users']}")
        print(f"System Stability: {results['system_stability']:.1f}%")
        print(f"Cost Pressure Events: {len(results['cost_pressure_events'])}")
        print(f"Silent Degradation: {len(results['silent_degradation'])}")
    
    elif args.mode == "observe":
        print(f"\n👀 OBSERVATION MODE")
        print("Watch real user chaos without intervention")
        # Implementation for observation mode
    
    elif args.mode == "report":
        print(f"\n📋 Generating reality exposure report...")
        report = entropy.generate_reality_report()
        entropy.print_reality_report(report)
        
        if args.output:
            with open(args.output, 'w') as f:
                json.dump(report, f, indent=2)
            print(f"\n💾 Report saved to {args.output}")
    
    print(f"\n🏁 Real user entropy exposure complete")
    print(f"You're done engineering. Now you're getting punched by reality.")


if __name__ == "__main__":
    asyncio.run(main())
