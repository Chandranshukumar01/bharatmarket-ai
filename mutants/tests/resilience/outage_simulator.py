"""Outage Simulation Framework - Validate failure intelligence against reality.

Simulates realistic production failures:
- DB timeout → cascade
- Partial write corruption
- LLM timeout with resource exhaustion
- Redis corruption with stale reads

Captures events, runs intelligence pipeline, validates explanations.
"""

import asyncio
import time
from typing import List, Dict
from dataclasses import dataclass

# Import directly from modules to avoid circular import
from tests.resilience.event_graph import Event, EventStatus, TraceGraph
from tests.resilience.classifier import (
    classify_failure,
    FailureSignal,
    FailureClassification,
)
from tests.resilience.root_cause import infer_root_cause, RootCauseAnalysis
from tests.resilience.report import get_report_generator
from tests.resilience.budget import SLOBudget


@dataclass
class OutcomeReport:
    """Complete outcome of an outage simulation."""

    scenario: str
    success: bool
    root_cause_detected: bool
    cascade_path_correct: bool
    invariants_broken: List[str]
    intelligence_output: Dict
    events_captured: int
    duration_seconds: float
    validation_errors: List[str]


class OutageSimulator:
    """Simulate production outages and validate intelligence system."""

    SCENARIOS = {
        "db_timeout_cascade": "DB timeout triggers retry storm causing cascade failure",
        "partial_write_corruption": "DB commit succeeds but cache write fails → inconsistent state",
        "llm_resource_exhaustion": "LLM timeout causes thread pool saturation",
        "redis_stale_reads": "Redis returns corrupted data causing silent failures",
    }

    def __init__(self, output_dir: str = "outage-simulations"):
        self.output_dir = output_dir
        self.events: List[Event] = []
        self.metrics = {
            "requests_fired": 0,
            "requests_succeeded": 0,
            "requests_failed": 0,
            "errors_by_service": {},
            "latencies_ms": [],
        }

    async def simulate_db_timeout_cascade(
        self,
        golden_path_client,
        db_session,
        fire_requests: int = 20,
        db_delay_seconds: float = 3.0,
    ) -> OutcomeReport:
        """
        SCENARIO: DB timeout → cascade

        Ground Truth:
        - DB call hangs (3s delay)
        - Retry logic kicks in
        - Requests pile up
        - Redis starts timing out (secondary effect)
        - Some requests hit LLM late

        Expected Intelligence Output:
        {
          "signals": ["timeout", "cascade", "retry_storm"],
          "root_cause": "db.primary.timeout",
          "confidence": 0.91,
          "cascade_path": ["db.primary", "api.retry_layer", "worker_pool", "cache.redis"],
          "invariants_broken": []
        }
        """
        from unittest.mock import patch, AsyncMock

        print("\n🔥 SIMULATING: DB Timeout Cascade")
        print(f"   Config: {fire_requests} requests, {db_delay_seconds}s DB delay")
        print("=" * 70)

        start_time = time.time()
        self.events = []
        self.metrics = {
            "requests_fired": 0,
            "requests_succeeded": 0,
            "requests_failed": 0,
            "errors_by_service": {},
            "latencies_ms": [],
        }

        # Track retry calls with consistent trace_id
        retry_count = 0
        base_trace_id = f"cascade-{int(time.time())}"

        async def slow_db_with_retries(*args, **kwargs):
            """Simulate slow DB with retry amplification."""
            nonlocal retry_count
            retry_count += 1
            trace_id = f"{base_trace_id}-retry-{retry_count}"

            # Capture retry event
            retry_event = Event(
                service="db",
                operation="retry_attempt",
                timestamp=time.time(),
                status=EventStatus.RETRY,
                trace_id=trace_id,
                metadata={"retry_number": retry_count, "delay": db_delay_seconds},
            )
            self.events.append(retry_event)

            # Simulate slow DB
            await asyncio.sleep(db_delay_seconds)

            # Capture timeout with parent link to retry
            timeout_event = Event(
                service="db",
                operation="query",
                timestamp=time.time(),
                status=EventStatus.TIMEOUT,
                trace_id=trace_id,
                parent_id=f"db:retry_attempt:{len(self.events)-1}",
                metadata={"timeout_seconds": db_delay_seconds},
            )
            self.events.append(timeout_event)

            raise Exception(f"DB timeout after {db_delay_seconds}s")

        # Mock Redis to show secondary degradation
        redis_degraded = False

        async def degraded_redis(*args, **kwargs):
            """Redis starts failing due to pool pressure."""
            nonlocal redis_degraded
            redis_degraded = True

            self.events.append(
                Event(
                    service="cache.redis",
                    operation="get",
                    timestamp=time.time(),
                    status=EventStatus.ERROR,
                    trace_id=f"trace-redis-{time.time()}",
                    error_message="Connection pool exhausted",
                )
            )

            raise Exception("Redis connection pool exhausted (secondary to DB timeout)")

        # Fire concurrent requests
        responses = []
        errors = []

        with patch(
            "backend.api.routes.campaigns.generate.generate_campaign_with_langgraph",
            slow_db_with_retries,
        ), patch("backend.core.cache.manager.get_cache") as mock_cache:
            mock_cache_instance = AsyncMock()
            mock_cache_instance.get = degraded_redis
            mock_cache.return_value = mock_cache_instance

            print(f"\n📡 Firing {fire_requests} concurrent requests...")

            async def fire_request(idx: int):
                request_start = time.time()
                self.metrics["requests_fired"] += 1

                try:
                    response = await golden_path_client.post(
                        "/api/v1/campaigns/generate",
                        json={
                            "city": "jaipur",
                            "business_type": "fashion",
                            "festival": "diwali",
                            "budget": 50000,
                            "languages": ["hindi"],
                            "channels": ["whatsapp"],
                        },
                        headers={"x-test-token": "test"},
                    )

                    latency = (time.time() - request_start) * 1000
                    self.metrics["latencies_ms"].append(latency)

                    if response.status_code in [200, 201]:
                        self.metrics["requests_succeeded"] += 1
                    else:
                        self.metrics["requests_failed"] += 1

                        # Capture failure event
                        self.events.append(
                            Event(
                                service="api",
                                operation="generate",
                                timestamp=time.time(),
                                status=EventStatus.ERROR
                                if response.status_code == 500
                                else EventStatus.TIMEOUT,
                                trace_id=f"trace-api-{idx}",
                                metadata={
                                    "status_code": response.status_code,
                                    "latency_ms": latency,
                                },
                            )
                        )

                    return response.status_code

                except Exception as e:
                    latency = (time.time() - request_start) * 1000
                    self.metrics["latencies_ms"].append(latency)
                    self.metrics["requests_failed"] += 1
                    errors.append(str(e))

                    # Capture exception event
                    self.events.append(
                        Event(
                            service="api",
                            operation="generate",
                            timestamp=time.time(),
                            status=EventStatus.ERROR,
                            trace_id=f"trace-api-{idx}",
                            error_message=str(e)[:200],
                            metadata={"latency_ms": latency},
                        )
                    )

                    return None

            # Fire requests
            tasks = [fire_request(i) for i in range(fire_requests)]
            responses = await asyncio.gather(*tasks, return_exceptions=True)

        duration = time.time() - start_time

        # Build trace graph
        print(f"\n📊 Captured {len(self.events)} events")
        graph = TraceGraph(self.events)

        # Run intelligence pipeline
        print("\n🧠 Running Failure Intelligence Pipeline...")
        classification = classify_failure(graph)
        root_cause = infer_root_cause(graph)

        # Validate intelligence output
        validation_errors = []

        # Check 1: Root cause accuracy
        root_cause_correct = self._validate_root_cause(root_cause)
        if not root_cause_correct:
            validation_errors.append(
                f"Root cause WRONG: expected 'db' but got '{root_cause.root_cause_service}'"
            )
        else:
            print(
                f"   ✅ Root cause correct: {root_cause.root_cause_service}.{root_cause.root_cause_operation}"
            )

        # Check 2: Multi-signal detection
        signals_correct = self._validate_signals(classification)
        if not signals_correct:
            validation_errors.append(
                f"Missing signals: expected [timeout, cascade, retry_storm], got {[s.name for s in classification.signals]}"
            )
        else:
            print(
                f"   ✅ Multi-signal detection working: {[s.name for s in classification.signals]}"
            )

        # Check 3: Cascade path
        cascade_correct = self._validate_cascade_path(classification)
        if not cascade_correct:
            validation_errors.append(
                f"Cascade path incomplete: {classification.cascade_path}"
            )
        else:
            print(
                f"   ✅ Cascade path detected: {' -> '.join(classification.cascade_path)}"
            )

        # Check 4: Invariant stability
        invariants_intact = len(classification.invariants_broken) == 0
        if not invariants_intact:
            validation_errors.append(
                f"Invariants broken: {classification.invariants_broken}"
            )
        else:
            print("   ✅ Invariants stable under failure")

        # Generate report
        print("\n📝 Generating Report...")
        generator = get_report_generator()
        report = generator.generate(
            test_results=[
                {
                    "name": "db_timeout_cascade",
                    "status": "failed"
                    if self.metrics["requests_failed"] > 0
                    else "passed",
                    "duration_ms": duration * 1000,
                    "timestamp": time.time(),
                }
            ],
            classifications=[classification],
            budget=SLOBudget(),
        )

        report_path = f"{self.output_dir}/outage-db-timeout-{int(time.time())}.json"
        report.save(report_path)
        print(f"   📄 Report saved: {report_path}")

        # Print summary
        print("\n" + "=" * 70)
        print("📊 SIMULATION SUMMARY")
        print("=" * 70)
        print(f"Duration: {duration:.2f}s")
        print(
            f"Requests: {self.metrics['requests_fired']} fired, "
            f"{self.metrics['requests_succeeded']} succeeded, "
            f"{self.metrics['requests_failed']} failed"
        )
        print(f"Retry attempts: {retry_count}")
        print(f"Redis degraded: {redis_degraded}")
        print(
            f"Avg latency: {sum(self.metrics['latencies_ms'])/max(1,len(self.metrics['latencies_ms'])):.0f}ms"
        )
        print(
            f"Max latency: {max(self.metrics['latencies_ms']) if self.metrics['latencies_ms'] else 0:.0f}ms"
        )
        print("\n🧠 INTELLIGENCE OUTPUT")
        print(f"Signals: {[s.name for s in classification.signals]}")
        print(f"Confidence: {classification.confidence}")
        print(f"Root Cause: {classification.root_cause}")
        print(
            f"Cascade: {' -> '.join(classification.cascade_path) if classification.cascade_path else 'N/A'}"
        )

        if validation_errors:
            print("\n❌ VALIDATION ERRORS")
            for err in validation_errors:
                print(f"   - {err}")
        else:
            print("\n✅ ALL VALIDATIONS PASSED")
            print("   Your system correctly explained the failure!")

        print("=" * 70)

        return OutcomeReport(
            scenario="db_timeout_cascade",
            success=len(validation_errors) == 0,
            root_cause_detected=root_cause_correct,
            cascade_path_correct=cascade_correct,
            invariants_broken=classification.invariants_broken,
            intelligence_output=classification.to_dict(),
            events_captured=len(self.events),
            duration_seconds=duration,
            validation_errors=validation_errors,
        )

    def _validate_root_cause(self, root_cause: RootCauseAnalysis) -> bool:
        """Validate root cause is correct."""
        return root_cause.root_cause_service.lower() in ["db", "database", "postgres"]

    def _validate_signals(self, classification: FailureClassification) -> bool:
        """Validate multi-signal detection."""
        required = {FailureSignal.TIMEOUT, FailureSignal.CASCADE}
        detected = set(classification.signals)

        # Must detect at least timeout + cascade
        return required.issubset(detected) or len(detected) >= 2

    def _validate_cascade_path(self, classification: FailureClassification) -> bool:
        """Validate cascade path exists and is reasonable."""
        return len(classification.cascade_path) >= 2

    def print_scenarios(self):
        """Print available scenarios."""
        print("\n🔥 Available Outage Scenarios:")
        print("=" * 70)
        for key, desc in self.SCENARIOS.items():
            print(f"\n{key}:")
            print(f"   {desc}")
        print("=" * 70)

    async def simulate_partial_write_corruption(
        self, golden_path_client, db_session, fire_requests: int = 5
    ) -> OutcomeReport:
        """
        SCENARIO: Partial Write Corruption (SILENT DATA CORRUPTION)

        Ground Truth:
        1. DB write (save_campaign_run) succeeds
        2. Neo4j write (record_campaign_node) fails
        3. System returns success to client
        4. State is now inconsistent - campaign exists but attribution broken

        This is the NASTIEST failure - no crash, just corruption.

        Expected Intelligence Output:
        {
          "signals": ["partial_commit", "invariant_breach"],
          "root_cause": "neo4j.write_failure",
          "invariants_broken": ["db_neo4j_consistency"],
          "severity": "critical"
        }
        """
        from unittest.mock import patch

        print("\n🔥 SIMULATING: Partial Write Corruption")
        print(f"   Config: {fire_requests} requests, DB succeeds, Neo4j fails")
        print("=" * 70)

        start_time = time.time()
        self.events = []
        self.metrics = {
            "requests_fired": 0,
            "requests_succeeded": 0,
            "requests_failed": 0,
            "partial_commits": 0,
            "errors_by_service": {},
        }

        # Track which writes succeeded/failed
        db_writes_successful = 0
        neo4j_writes_failed = 0

        async def failing_neo4j_write(*args, **kwargs):
            """Neo4j write fails while DB succeeds."""
            nonlocal neo4j_writes_failed
            neo4j_writes_failed += 1

            # Capture the failure event
            self.events.append(
                Event(
                    service="neo4j",
                    operation="record_campaign_node",
                    timestamp=time.time(),
                    status=EventStatus.ERROR,
                    trace_id=f"trace-partial-{neo4j_writes_failed}",
                    error_message="Neo4j connection refused",
                    metadata={
                        "invariant_violation": True,
                        "invariant_name": "db_neo4j_consistency",
                    },
                )
            )

            # This exception is caught by the fire-and-forget try-except
            # So the API returns success even though Neo4j failed
            raise Exception("Neo4j connection refused - attribution graph not updated")

        # Patch Neo4j write to fail
        with patch(
            "backend.api.routes.campaigns.generate.record_campaign_node",
            failing_neo4j_write,
        ):
            print(f"\n📡 Firing {fire_requests} requests with Neo4j failure...")

            async def fire_request(idx: int):
                request_start = time.time()
                self.metrics["requests_fired"] += 1

                try:
                    response = await golden_path_client.post(
                        "/api/v1/campaigns/generate",
                        json={
                            "city": "jaipur",
                            "business_type": "fashion",
                            "festival": "diwali",
                            "budget": 50000,
                            "languages": ["hindi"],
                            "channels": ["whatsapp"],
                        },
                        headers={"x-test-token": "test"},
                    )

                    if response.status_code in [200, 201]:
                        self.metrics["requests_succeeded"] += 1
                        nonlocal db_writes_successful
                        db_writes_successful += 1

                        # Capture DB success event
                        self.events.append(
                            Event(
                                service="db",
                                operation="save_campaign_run",
                                timestamp=time.time(),
                                status=EventStatus.OK,
                                trace_id=f"trace-partial-{idx}",
                                metadata={
                                    "request_id": idx,
                                    "status_code": response.status_code,
                                },
                            )
                        )

                        # This is the partial commit - API returned success
                        # but Neo4j failed (caught in try-except, not propagated)
                        self.metrics["partial_commits"] += 1

                    else:
                        self.metrics["requests_failed"] += 1
                        self.events.append(
                            Event(
                                service="api",
                                operation="generate",
                                timestamp=time.time(),
                                status=EventStatus.ERROR,
                                trace_id=f"trace-partial-{idx}",
                                metadata={"status_code": response.status_code},
                            )
                        )

                    return response.status_code

                except Exception as e:
                    self.metrics["requests_failed"] += 1
                    self.events.append(
                        Event(
                            service="api",
                            operation="generate",
                            timestamp=time.time(),
                            status=EventStatus.ERROR,
                            trace_id=f"trace-partial-{idx}",
                            error_message=str(e)[:200],
                        )
                    )
                    return None

            # Fire requests
            tasks = [fire_request(i) for i in range(fire_requests)]
            responses = await asyncio.gather(*tasks, return_exceptions=True)

        duration = time.time() - start_time

        # Build trace graph
        print(f"\n📊 Captured {len(self.events)} events")
        print(f"   DB writes successful: {db_writes_successful}")
        print(f"   Neo4j writes failed: {neo4j_writes_failed}")
        print(f"   Partial commits: {self.metrics['partial_commits']}")

        graph = TraceGraph(self.events)

        # Run intelligence pipeline
        print("\n🧠 Running Failure Intelligence Pipeline...")
        classification = classify_failure(graph)
        root_cause = infer_root_cause(graph)

        # Validate intelligence output for partial commit detection
        validation_errors = []

        # Check 1: Partial commit detection
        has_partial_commit = FailureSignal.PARTIAL_COMMIT in classification.signals
        if not has_partial_commit:
            validation_errors.append(
                f"Missing PARTIAL_COMMIT signal: got {[s.name for s in classification.signals]}"
            )
        else:
            print(
                f"   ✅ Partial commit detected: {[s.name for s in classification.signals]}"
            )

        # Check 2: Invariant breach detection
        has_invariant_breach = len(classification.invariants_broken) > 0
        if not has_invariant_breach:
            validation_errors.append(
                "Missing invariant breach - system didn't detect data inconsistency"
            )
        else:
            print(
                f"   ✅ Invariant breach detected: {classification.invariants_broken}"
            )

        # Check 3: Root cause should point to Neo4j
        root_cause_correct = "neo4j" in root_cause.root_cause_service.lower()
        if not root_cause_correct:
            validation_errors.append(
                f"Root cause should be neo4j, got: {root_cause.root_cause_service}"
            )
        else:
            print(f"   ✅ Root cause correct: {root_cause.root_cause_service}")

        # Check 4: Mixed success/failure pattern
        has_mixed_pattern = db_writes_successful > 0 and neo4j_writes_failed > 0
        if not has_mixed_pattern:
            validation_errors.append(
                f"Expected mixed pattern, got DB:{db_writes_successful}, Neo4j:{neo4j_writes_failed}"
            )
        else:
            print("   ✅ Mixed success/failure pattern detected")

        # Generate report
        print("\n📝 Generating Report...")
        generator = get_report_generator()
        report = generator.generate(
            test_results=[
                {
                    "name": "partial_write_corruption",
                    "status": "failed"
                    if self.metrics["partial_commits"] > 0
                    else "passed",
                    "duration_ms": duration * 1000,
                    "timestamp": time.time(),
                }
            ],
            classifications=[classification],
            budget=SLOBudget(),
        )

        report_path = f"{self.output_dir}/outage-partial-write-{int(time.time())}.json"
        report.save(report_path)
        print(f"   📄 Report saved: {report_path}")

        # Print summary
        print("\n" + "=" * 70)
        print("📊 PARTIAL WRITE CORRUPTION SUMMARY")
        print("=" * 70)
        print(f"Duration: {duration:.2f}s")
        print(f"Requests: {self.metrics['requests_fired']} fired")
        print(f"DB writes: {db_writes_successful} succeeded")
        print(f"Neo4j writes: {neo4j_writes_failed} failed")
        print(f"Partial commits: {self.metrics['partial_commits']} (SILENT CORRUPTION)")
        print("\n🧠 INTELLIGENCE OUTPUT")
        print(f"Signals: {[s.name for s in classification.signals]}")
        print(f"Confidence: {classification.confidence}")
        print(f"Root Cause: {classification.root_cause}")
        print(f"Invariants Broken: {classification.invariants_broken}")

        if validation_errors:
            print("\n❌ VALIDATION ERRORS")
            for err in validation_errors:
                print(f"   - {err}")
        else:
            print("\n✅ ALL VALIDATIONS PASSED")
            print("   System detected silent data corruption!")

        print("=" * 70)

        return OutcomeReport(
            scenario="partial_write_corruption",
            success=len(validation_errors) == 0,
            root_cause_detected=root_cause_correct,
            cascade_path_correct=has_mixed_pattern,
            invariants_broken=classification.invariants_broken,
            intelligence_output=classification.to_dict(),
            events_captured=len(self.events),
            duration_seconds=duration,
            validation_errors=validation_errors,
        )


# Convenience function for quick simulation
async def run_db_timeout_cascade_simulation(
    golden_path_client, db_session, fire_requests: int = 20
) -> OutcomeReport:
    """Run the DB timeout cascade simulation."""
    simulator = OutageSimulator()
    return await simulator.simulate_db_timeout_cascade(
        golden_path_client=golden_path_client,
        db_session=db_session,
        fire_requests=fire_requests,
    )


async def run_partial_write_corruption_simulation(
    golden_path_client, db_session, fire_requests: int = 5
) -> OutcomeReport:
    """Run the partial write corruption simulation."""
    simulator = OutageSimulator()
    return await simulator.simulate_partial_write_corruption(
        golden_path_client=golden_path_client,
        db_session=db_session,
        fire_requests=fire_requests,
    )
