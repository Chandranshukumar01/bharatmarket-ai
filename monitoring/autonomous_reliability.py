"""Autonomous Reliability System for BharatMarket AI.

Phase 6: Self-Healing Test Generation & Continuous Improvement
Automatically generates tests from production incidents and system behavior.
"""

import json
import hashlib
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict


@dataclass
class ProductionIncident:
    """Record of a production incident for test generation."""
    incident_id: str
    timestamp: str
    severity: str  # P0, P1, P2, P3
    component: str  # circuit_breaker, semantic_cache, etc.
    root_cause: str
    symptoms: str
    test_caught: bool  # Whether existing tests caught this
    test_added: bool = False
    test_file: Optional[str] = None
    test_name: Optional[str] = None


@dataclass
class TestEffectiveness:
    """Tracks test effectiveness metrics."""
    test_name: str
    test_file: str
    caught_incidents: int = 0
    missed_incidents: int = 0
    last_run: Optional[str] = None
    avg_duration_ms: float = 0.0
    stability_score: float = 1.0  # 1.0 = never flaky


class AutonomousReliabilitySystem:
    """Self-healing system that generates tests from production feedback."""
    
    def __init__(self, data_dir: str = "./reliability_data"):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(exist_ok=True)
        
        self.incidents_file = self.data_dir / "incidents.json"
        self.test_effectiveness_file = self.data_dir / "test_effectiveness.json"
        
        self.incidents: List[ProductionIncident] = []
        self.test_effectiveness: Dict[str, TestEffectiveness] = {}
        
        self._load_data()
    
    def _load_data(self):
        """Load existing incident and effectiveness data."""
        if self.incidents_file.exists():
            with open(self.incidents_file) as f:
                data = json.load(f)
                self.incidents = [ProductionIncident(**i) for i in data]
        
        if self.test_effectiveness_file.exists():
            with open(self.test_effectiveness_file) as f:
                data = json.load(f)
                self.test_effectiveness = {
                    k: TestEffectiveness(**v) for k, v in data.items()
                }
    
    def _save_data(self):
        """Save incident and effectiveness data."""
        with open(self.incidents_file, 'w') as f:
            json.dump([asdict(i) for i in self.incidents], f, indent=2)
        
        with open(self.test_effectiveness_file, 'w') as f:
            json.dump(
                {k: asdict(v) for k, v in self.test_effectiveness.items()},
                f,
                indent=2
            )
    
    def record_incident(
        self,
        severity: str,
        component: str,
        root_cause: str,
        symptoms: str,
        test_caught: bool
    ) -> ProductionIncident:
        """Record a new production incident."""
        incident_id = self._generate_incident_id(component, root_cause)
        
        incident = ProductionIncident(
            incident_id=incident_id,
            timestamp=datetime.utcnow().isoformat(),
            severity=severity,
            component=component,
            root_cause=root_cause,
            symptoms=symptoms,
            test_caught=test_caught
        )
        
        self.incidents.append(incident)
        self._save_data()
        
        # Auto-generate test recommendation if not caught
        if not test_caught:
            self._recommend_test_generation(incident)
        
        return incident
    
    def _generate_incident_id(self, component: str, root_cause: str) -> str:
        """Generate unique incident ID."""
        hash_input = f"{component}:{root_cause}:{datetime.utcnow().isoformat()}"
        hash_val = hashlib.md5(hash_input.encode()).hexdigest()[:8]
        return f"INC-{datetime.utcnow().year}-{hash_val.upper()}"
    
    def _recommend_test_generation(self, incident: ProductionIncident):
        """Generate test recommendation for uncaught incident."""
        print(f"\n🔴 UNCAUGHT INCIDENT: {incident.incident_id}")
        print(f"   Component: {incident.component}")
        print(f"   Root Cause: {incident.root_cause}")
        print(f"   Symptoms: {incident.symptoms}")
        print(f"\n   📋 RECOMMENDED ACTION:")
        print(f"   1. Create regression test: test_{incident.component}_{incident.severity.lower()}_regression")
        print(f"   2. Add to: tests/unit/test_{incident.component}_industrial.py")
        print(f"   3. Tag with: {incident.incident_id}")
        print(f"   4. Verify mutation score remains >85%")
    
    def record_test_result(
        self,
        test_name: str,
        test_file: str,
        passed: bool,
        duration_ms: float
    ):
        """Record test execution result for effectiveness tracking."""
        key = f"{test_file}::{test_name}"
        
        if key not in self.test_effectiveness:
            self.test_effectiveness[key] = TestEffectiveness(
                test_name=test_name,
                test_file=test_file
            )
        
        effectiveness = self.test_effectiveness[key]
        effectiveness.last_run = datetime.utcnow().isoformat()
        
        # Update duration running average
        effectiveness.avg_duration_ms = (
            effectiveness.avg_duration_ms * 0.9 + duration_ms * 0.1
        )
        
        # Update stability score (decay failures)
        if passed:
            effectiveness.stability_score = min(1.0, effectiveness.stability_score + 0.05)
        else:
            effectiveness.stability_score = max(0.0, effectiveness.stability_score - 0.2)
        
        self._save_data()
    
    def get_test_priorities(self) -> List[Dict[str, Any]]:
        """Get prioritized list of tests based on effectiveness."""
        tests = []
        for key, effectiveness in self.test_effectiveness.items():
            priority_score = (
                effectiveness.caught_incidents * 10 +  # Value: incidents caught
                effectiveness.stability_score * 5 +     # Value: reliability
                (1.0 / (effectiveness.avg_duration_ms + 1)) * 2  # Value: speed
            )
            
            tests.append({
                "test": key,
                "priority_score": priority_score,
                "caught_incidents": effectiveness.caught_incidents,
                "stability": effectiveness.stability_score,
                "avg_duration_ms": effectiveness.avg_duration_ms,
                "action": self._recommend_action(effectiveness)
            })
        
        return sorted(tests, key=lambda x: x["priority_score"], reverse=True)
    
    def _recommend_action(self, effectiveness: TestEffectiveness) -> str:
        """Recommend action based on test effectiveness."""
        if effectiveness.stability_score < 0.5:
            return "FIX: Test is flaky, needs repair"
        elif effectiveness.caught_incidents == 0 and effectiveness.stability_score > 0.9:
            return "REVIEW: High stability but never caught bug - verify coverage"
        elif effectiveness.avg_duration_ms > 100:
            return "OPTIMIZE: Test is slow, consider refactoring"
        elif effectiveness.caught_incidents > 2:
            return "KEEP: High-value test, protect at all costs"
        else:
            return "MONITOR: Standard test, no action needed"
    
    def get_reliability_report(self) -> Dict[str, Any]:
        """Generate comprehensive reliability report."""
        total_incidents = len(self.incidents)
        caught_by_tests = sum(1 for i in self.incidents if i.test_caught)
        
        by_component = {}
        for incident in self.incidents:
            comp = incident.component
            if comp not in by_component:
                by_component[comp] = {"total": 0, "caught": 0}
            by_component[comp]["total"] += 1
            if incident.test_caught:
                by_component[comp]["caught"] += 1
        
        return {
            "summary": {
                "total_incidents": total_incidents,
                "caught_by_tests": caught_by_tests,
                "catch_rate": caught_by_tests / total_incidents if total_incidents > 0 else 0,
                "test_suite_size": len(self.test_effectiveness)
            },
            "by_component": by_component,
            "top_valuable_tests": self.get_test_priorities()[:10],
            "uncaught_incidents": [
                i for i in self.incidents if not i.test_caught and not i.test_added
            ]
        }
    
    def generate_regression_test_template(
        self,
        incident: ProductionIncident
    ) -> str:
        """Generate regression test template for an incident."""
        return f'''"""
Regression test for {incident.incident_id}

Root Cause: {incident.root_cause}
Symptoms: {incident.symptoms}
Component: {incident.component}
Severity: {incident.severity}
Date: {incident.timestamp}
"""

# TODO: Implement regression test
# This test should reproduce the exact failure scenario
# and verify the fix prevents recurrence.

def test_{incident.component}_regression_{incident.incident_id.lower().replace("-", "_")}():
    """
    [REGRESSION] {incident.root_cause}
    
    Incident: {incident.incident_id}
    Kills: mutations in {incident.component} failure handling
    """
    # Step 1: Setup conditions that caused incident
    # Step 2: Trigger the failure scenario
    # Step 3: Verify system handles it correctly
    # Step 4: Assert expected behavior (not symptoms)
    pass
'''


# Global reliability system instance
reliability_system = AutonomousReliabilitySystem()
