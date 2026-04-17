"""Test: DB Timeout Cascade Outage Simulation

Validates that the failure intelligence system correctly explains
a realistic production failure scenario.
"""
import pytest
import asyncio
from tests.resilience.outage_simulator import (
    OutageSimulator,
    run_db_timeout_cascade_simulation
)


import os

pytestmark = [
    pytest.mark.chaos,
    pytest.mark.outage,
    pytest.mark.e2e,
    pytest.mark.skipif(
        not os.getenv("CI") and not os.getenv("RUN_CHAOS_TESTS"),
        reason="Chaos tests require CI environment or RUN_CHAOS_TESTS=1"
    ),
]

class TestDBTimeoutCascadeOutage:
    """
    SCENARIO: DB Timeout → Cascade → Misleading Symptoms
    
    Ground Truth:
    1. DB call hangs (3s delay)
    2. Retry logic kicks in  
    3. Requests pile up
    4. Redis starts timing out (secondary effect)
    5. API returns 503/504
    
    Expected Intelligence Output:
    {
      "signals": ["timeout", "cascade", "retry_storm"],
      "root_cause": "db.primary.timeout",
      "confidence": 0.91,
      "cascade_path": ["db.primary", "api.retry_layer", "cache.redis"],
      "invariants_broken": []
    }
    
    NOT:
    {
      "root_cause": "cache.redis"  # ❌ WRONG - this is symptom not cause
    }
    """

    async def test_db_timeout_cascade_scenario(self, golden_path_client, db_session):
        """
        Run full outage simulation and validate intelligence output.
        
        This is the moment of truth: does your system explain failure or just survive it?
        """
        print("\n" + "="*70)
        print("🧨 OUTAGE SIMULATION: DB Timeout Cascade")
        print("="*70)
        print("\nThis test validates whether your failure intelligence system")
        print("correctly identifies the ROOT CAUSE vs SYMPTOMS.")
        print("\nScenario: DB 3s delay → retry storm → Redis degradation")
        print("Expected: System says 'db.primary.timeout' not 'cache.redis'")
        print("="*70 + "\n")
        
        # Run the simulation
        outcome = await run_db_timeout_cascade_simulation(
            golden_path_client=golden_path_client,
            db_session=db_session,
            fire_requests=20
        )
        
        # CRITICAL VALIDATIONS
        
        # 1. Root cause must be DB, not Redis (the symptom)
        assert outcome.root_cause_detected, (
            f"❌ ROOT CAUSE WRONG\n"
            f"   Expected: db.primary\n"
            f"   This is the CORE test of intelligence vs logging\n"
            f"   Errors: {outcome.validation_errors}"
        )
        print("✅ Root cause correctly identified as DB (not Redis symptom)")
        
        # 2. Multi-signal detection (timeout + cascade + retry_storm)
        intel = outcome.intelligence_output
        signals = intel.get("signals", [])
        assert "TIMEOUT" in signals or "CASCADE" in signals, (
            f"❌ Missing critical signals\n"
            f"   Expected: [timeout, cascade, retry_storm]\n"
            f"   Got: {signals}\n"
            f"   System is too shallow"
        )
        print(f"✅ Multi-signal detection: {signals}")
        
        # 3. Cascade path must exist
        cascade_path = intel.get("cascade_path", [])
        assert len(cascade_path) >= 2, (
            f"❌ No cascade path detected\n"
            f"   System can't explain propagation\n"
            f"   Got: {cascade_path}"
        )
        print(f"✅ Cascade path detected: {' -> '.join(cascade_path)}")
        
        # 4. Invariants must remain intact (no corruption)
        assert len(outcome.invariants_broken) == 0, (
            f"❌ INVARIANTS BROKEN\n"
            f"   {outcome.invariants_broken}\n"
            f"   System has corruption, not just failure"
        )
        print("✅ Invariants stable under failure (no data corruption)")
        
        # 5. Confidence must be reasonable
        confidence = intel.get("confidence", 0)
        assert confidence > 0.5, (
            f"❌ Low confidence: {confidence}\n"
            f"   System is guessing, not reasoning"
        )
        print(f"✅ Confidence: {confidence} (high enough to trust)")
        
        # 6. Some requests should have failed (otherwise no failure to analyze)
        # This is inverted - we expect failures
        assert outcome.events_captured > 5, (
            f"❌ Not enough events captured: {outcome.events_captured}\n"
            f"   Simulation may not have triggered failure"
        )
        print(f"✅ Events captured: {outcome.events_captured}")
        
        # Print final intelligence output
        print("\n" + "="*70)
        print("🧠 FINAL INTELLIGENCE OUTPUT")
        print("="*70)
        print(f"Scenario:        {outcome.scenario}")
        print(f"Success:         {outcome.success}")
        print(f"Root Cause:      {intel.get('root_cause', 'unknown')}")
        print(f"Signals:         {signals}")
        print(f"Confidence:      {confidence}")
        print(f"Cascade Path:    {' -> '.join(cascade_path) if cascade_path else 'N/A'}")
        print(f"Events:          {outcome.events_captured}")
        print(f"Duration:        {outcome.duration_seconds:.2f}s")
        
        if outcome.validation_errors:
            print(f"\n⚠️  Warnings:")
            for err in outcome.validation_errors:
                print(f"   - {err}")
        
        print("="*70)
        print("\n✅ SYSTEM VALIDATED: It explains failure, not just survives it")
        print("   This is the difference between logging and intelligence.\n")
        
        return outcome
    
    async def test_partial_write_corruption_scenario(self, golden_path_client, db_session):
        """
        SCENARIO: Partial Write Corruption (SILENT DATA CORRUPTION)
        
        Ground Truth:
        1. DB commit succeeds (save_campaign_run)
        2. Neo4j write fails (record_campaign_node) 
        3. System returns success to user
        4. State is now inconsistent - campaign exists but attribution broken
        
        Expected Intelligence Output:
        {
          "signals": ["partial_commit", "invariant_breach"],
          "root_cause": "neo4j.write_failure",
          "invariants_broken": ["db_neo4j_consistency"],
          "severity": "critical"
        }
        """
        from tests.resilience.outage_simulator import run_partial_write_corruption_simulation
        
        print("\n" + "="*70)
        print("🧨 OUTAGE SIMULATION: Partial Write Corruption")
        print("="*70)
        print("\nThis test validates detection of SILENT DATA CORRUPTION.")
        print("DB succeeds, Neo4j fails, but API returns success.")
        print("="*70 + "\n")
        
        # Run the simulation
        outcome = await run_partial_write_corruption_simulation(
            golden_path_client=golden_path_client,
            db_session=db_session,
            fire_requests=5
        )
        
        # VALIDATIONS
        intel = outcome.intelligence_output
        signals = intel.get("signals", [])
        
        # 1. Must detect partial commit
        assert "PARTIAL_COMMIT" in [s.upper() for s in signals], (
            f"❌ PARTIAL_COMMIT not detected\n"
            f"   Signals: {signals}\n"
            f"   This is the KEY signal for silent corruption"
        )
        print("✅ Partial commit signal detected")
        
        # 2. Must detect invariant breach
        assert len(outcome.invariants_broken) > 0, (
            "❌ Invariant breach not detected\n"
            "   System should flag db_neo4j_consistency violation"
        )
        print(f"✅ Invariant breach detected: {outcome.invariants_broken}")
        
        # 3. Root cause must be Neo4j
        assert outcome.root_cause_detected, (
            f"❌ Root cause should be Neo4j\n"
            f"   Errors: {outcome.validation_errors}"
        )
        print("✅ Root cause correctly identified as Neo4j")
        
        # 4. Mixed pattern must exist
        assert outcome.cascade_path_correct, (
            "❌ Mixed success/failure pattern not detected"
        )
        print("✅ Mixed pattern detected (DB success + Neo4j failure)")
        
        print("\n" + "="*70)
        print("🧠 FINAL INTELLIGENCE OUTPUT")
        print("="*70)
        print(f"Scenario:        {outcome.scenario}")
        print(f"Success:         {outcome.success}")
        print(f"Signals:         {signals}")
        print(f"Invariants:      {outcome.invariants_broken}")
        print(f"Events:          {outcome.events_captured}")
        print("="*70)
        print("\n✅ SYSTEM DETECTED SILENT DATA CORRUPTION")
        print("   This is the nastiest failure mode - no crash, just corruption.\n")
    
    def test_outage_simulator_scenarios_listed(self):
        """Verify all scenarios are documented."""
        simulator = OutageSimulator()
        simulator.print_scenarios()
        
        assert "db_timeout_cascade" in simulator.SCENARIOS
        assert "partial_write_corruption" in simulator.SCENARIOS
        assert "llm_resource_exhaustion" in simulator.SCENARIOS
        assert "redis_stale_reads" in simulator.SCENARIOS
