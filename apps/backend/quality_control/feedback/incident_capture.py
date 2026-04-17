"""Incident Capture - Production Incident Recording System

Captures production incidents that bypass tests and categorizes them
for analysis and test generation.

Industry Pattern: Google SRE "Postmortem Culture" → Netflix "Chaos Engineering Feedback"
"""

from typing import List, Dict, Optional, Any
from datetime import datetime, timedelta
from dataclasses import dataclass, field, asdict
from enum import Enum
import json
import logging
import hashlib

logger = logging.getLogger(__name__)


class IncidentSeverity(Enum):
    CRITICAL = "critical"      # System outage, data loss
    HIGH = "high"             # Major functionality impaired
    MEDIUM = "medium"         # Partial impairment
    LOW = "low"               # Minor issue, workaround exists


class TestGapCategory(Enum):
    MISSING_TEST = "missing_test"           # No test existed
    TEST_OUTDATED = "test_outdated"         # Test didn't match reality
    INFRASTRUCTURE_GAP = "infrastructure_gap"  # Test env ≠ prod
    DATA_DRIFT = "data_drift"               # Test data outdated
    TIMING_ISSUE = "timing_issue"           # Race condition, async
    EDGE_CASE = "edge_case"                 # Unusual input combination
    LOAD_ISSUE = "load_issue"               # Only appears under load
    UNKNOWN = "unknown"


class DetectionMethod(Enum):
    MONITORING = "monitoring"           # Automated alert
    USER_REPORT = "user_report"         # Customer complaint
    SELF_DETECTED = "self_detected"   # Developer noticed
    AUDIT = "audit"                     # Security/compliance audit
    CHAOS_TEST = "chaos_test"           # Chaos engineering


@dataclass
class ProductionIncident:
    """A production incident that bypassed tests.
    
    Captures all relevant context for root cause analysis
    and test generation.
    """
    # Identification
    incident_id: str
    timestamp: datetime
    title: str
    description: str
    
    # Classification
    component: str                          # e.g., "prediction", "campaign"
    severity: str                           # critical, high, medium, low
    status: str = "open"                    # open, investigating, resolved, closed
    
    # Impact
    affected_users: int = 0
    duration_minutes: float = 0.0
    revenue_impact: Optional[float] = None
    
    # Technical details
    root_cause: str = ""
    error_message: str = ""
    stack_trace: str = ""
    related_logs: List[str] = field(default_factory=list)
    
    # Why tests didn't catch it
    test_gap: str = ""                      # TestGapCategory
    existing_test_id: Optional[str] = None  # If test exists but failed
    
    # Detection
    detection_method: str = ""              # DetectionMethod
    detected_by: str = ""                   # Who/what detected it
    time_to_detect_minutes: float = 0.0
    
    # Resolution
    resolution: str = ""
    resolved_at: Optional[datetime] = None
    resolved_by: str = ""
    
    # Test generation
    test_generated: bool = False
    test_file_path: Optional[str] = None
    
    # Metadata
    tags: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "incident_id": self.incident_id,
            "timestamp": self.timestamp.isoformat(),
            "title": self.title,
            "description": self.description,
            "component": self.component,
            "severity": self.severity,
            "status": self.status,
            "affected_users": self.affected_users,
            "duration_minutes": self.duration_minutes,
            "root_cause": self.root_cause,
            "test_gap": self.test_gap,
            "detection_method": self.detection_method,
            "resolution": self.resolution,
            "test_generated": self.test_generated,
            "tags": self.tags
        }
    
    def generate_id(self) -> str:
        """Generate unique incident ID."""
        material = f"{self.component}:{self.timestamp.isoformat()}:{self.description[:50]}"
        hash_part = hashlib.md5(material.encode()).hexdigest()[:8]
        return f"INC-{self.timestamp.strftime('%Y%m%d')}-{hash_part}"


class IncidentCapture:
    """Capture and manage production incidents.
    
    Implements blameless postmortem culture:
    - Focus on learning, not blame
    - All incidents become learning opportunities
    - Automated test generation from incidents
    """
    
    def __init__(self, storage_path: str = "data/incidents/"):
        self.storage_path = storage_path
        self.incidents: Dict[str, ProductionIncident] = {}
        self.test_gap_stats: Dict[str, int] = {}
        
        logger.info(f"IncidentCapture initialized at {storage_path}")
    
    def capture_incident(
        self,
        title: str,
        description: str,
        component: str,
        severity: str,
        root_cause: str,
        test_gap: str,
        detection_method: str,
        **kwargs
    ) -> ProductionIncident:
        """Capture a new incident.
        
        Args:
            title: Brief incident title
            description: Detailed description
            component: Affected component
            severity: critical/high/medium/low
            root_cause: Technical root cause
            test_gap: Why tests didn't catch it
            detection_method: How was it found
            **kwargs: Additional fields
        
        Returns:
            Created incident record
        """
        # Create incident
        incident = ProductionIncident(
            incident_id="",  # Will be generated
            timestamp=datetime.now(),
            title=title,
            description=description,
            component=component,
            severity=severity,
            root_cause=root_cause,
            test_gap=test_gap,
            detection_method=detection_method,
            **kwargs
        )
        
        # Generate ID
        incident.incident_id = incident.generate_id()
        
        # Store
        self.incidents[incident.incident_id] = incident
        
        # Update statistics
        self._update_test_gap_stats(test_gap)
        
        # Persist
        self._persist_incident(incident)
        
        logger.warning(
            f"Incident captured: {incident.incident_id} "
            f"[{severity}] {component}: {title}"
        )
        
        return incident
    
    def resolve_incident(
        self,
        incident_id: str,
        resolution: str,
        resolved_by: str
    ) -> bool:
        """Mark incident as resolved."""
        incident = self.incidents.get(incident_id)
        if not incident:
            logger.error(f"Incident {incident_id} not found")
            return False
        
        incident.status = "resolved"
        incident.resolution = resolution
        incident.resolved_by = resolved_by
        incident.resolved_at = datetime.now()
        
        # Calculate duration
        if incident.resolved_at and incident.timestamp:
            incident.duration_minutes = (
                incident.resolved_at - incident.timestamp
            ).total_seconds() / 60
        
        self._persist_incident(incident)
        
        logger.info(f"Incident {incident_id} resolved by {resolved_by}")
        return True
    
    def mark_test_generated(
        self,
        incident_id: str,
        test_file_path: str
    ) -> bool:
        """Mark that test was generated from incident."""
        incident = self.incidents.get(incident_id)
        if not incident:
            return False
        
        incident.test_generated = True
        incident.test_file_path = test_file_path
        
        self._persist_incident(incident)
        
        logger.info(f"Test generated for incident {incident_id}: {test_file_path}")
        return True
    
    def get_incident(self, incident_id: str) -> Optional[ProductionIncident]:
        """Get incident by ID."""
        return self.incidents.get(incident_id)
    
    def get_incidents(
        self,
        component: Optional[str] = None,
        severity: Optional[str] = None,
        test_gap: Optional[str] = None,
        status: Optional[str] = None,
        since: Optional[datetime] = None
    ) -> List[ProductionIncident]:
        """Query incidents with filters."""
        results = list(self.incidents.values())
        
        if component:
            results = [i for i in results if i.component == component]
        
        if severity:
            results = [i for i in results if i.severity == severity]
        
        if test_gap:
            results = [i for i in results if i.test_gap == test_gap]
        
        if status:
            results = [i for i in results if i.status == status]
        
        if since:
            results = [i for i in results if i.timestamp >= since]
        
        return sorted(results, key=lambda x: x.timestamp, reverse=True)
    
    def analyze_test_gaps(self) -> Dict[str, Any]:
        """Analyze why tests are missing/incorrect.
        
        Returns insights on most common test gaps
        and recommendations.
        """
        if not self.test_gap_stats:
            return {"message": "No incidents captured yet"}
        
        total = sum(self.test_gap_stats.values())
        
        analysis = {
            "total_incidents": total,
            "test_gap_breakdown": {
                gap: {
                    "count": count,
                    "percentage": count / total * 100
                }
                for gap, count in sorted(
                    self.test_gap_stats.items(),
                    key=lambda x: x[1],
                    reverse=True
                )
            },
            "recommendations": []
        }
        
        # Generate recommendations
        if self.test_gap_stats.get(TestGapCategory.MISSING_TEST.value, 0) > 5:
            analysis["recommendations"].append(
                "High number of missing tests. Prioritize test coverage for affected components."
            )
        
        if self.test_gap_stats.get(TestGapCategory.DATA_DRIFT.value, 0) > 3:
            analysis["recommendations"].append(
                "Data drift causing test failures. Implement data validation in test fixtures."
            )
        
        if self.test_gap_stats.get(TestGapCategory.TIMING_ISSUE.value, 0) > 2:
            analysis["recommendations"].append(
                "Race conditions detected. Add async/concurrency tests."
            )
        
        return analysis
    
    def get_incidents_without_tests(self) -> List[ProductionIncident]:
        """Get incidents that still need test generation."""
        return [
            i for i in self.incidents.values()
            if i.status in ["resolved", "closed"] and not i.test_generated
        ]
    
    def get_test_coverage_impact(self) -> Dict[str, Any]:
        """Calculate impact of test generation on coverage."""
        total = len(self.incidents)
        with_tests = sum(1 for i in self.incidents.values() if i.test_generated)
        without_tests = total - with_tests
        
        return {
            "total_incidents": total,
            "with_tests": with_tests,
            "without_tests": without_tests,
            "coverage_percentage": with_tests / total * 100 if total > 0 else 0,
            "pending_generation": [
                {
                    "incident_id": i.incident_id,
                    "title": i.title,
                    "component": i.component
                }
                for i in self.get_incidents_without_tests()
            ]
        }
    
    def _update_test_gap_stats(self, test_gap: str):
        """Update test gap statistics."""
        if test_gap not in self.test_gap_stats:
            self.test_gap_stats[test_gap] = 0
        self.test_gap_stats[test_gap] += 1
    
    def _persist_incident(self, incident: ProductionIncident):
        """Persist incident to storage."""
        # Would write to file/DB in production
        # For now, just keep in memory
        pass
    
    def export_report(self, since: Optional[datetime] = None) -> Dict[str, Any]:
        """Export incident report for analysis."""
        incidents = self.get_incidents(since=since)
        
        return {
            "period": {
                "start": since.isoformat() if since else "all_time",
                "end": datetime.now().isoformat()
            },
            "summary": {
                "total_incidents": len(incidents),
                "by_severity": self._count_by_field(incidents, "severity"),
                "by_component": self._count_by_field(incidents, "component"),
                "by_test_gap": self._count_by_field(incidents, "test_gap"),
                "test_coverage": self.get_test_coverage_impact()
            },
            "test_gap_analysis": self.analyze_test_gaps(),
            "recent_incidents": [
                i.to_dict() for i in incidents[:10]
            ]
        }
    
    def _count_by_field(self, incidents: List[ProductionIncident], field: str) -> Dict[str, int]:
        """Count incidents by field value."""
        counts = {}
        for i in incidents:
            value = getattr(i, field, "unknown")
            counts[value] = counts.get(value, 0) + 1
        return counts


class IncidentReporter:
    """Helper class for easy incident reporting."""
    
    def __init__(self, capture: IncidentCapture):
        self.capture = capture
    
    def report_prediction_failure(
        self,
        error: Exception,
        input_data: Dict,
        test_gap: str = "missing_test"
    ) -> ProductionIncident:
        """Quick report for prediction failures."""
        return self.capture.capture_incident(
            title=f"Prediction failure: {type(error).__name__}",
            description=f"Error: {str(error)}\nInput: {input_data}",
            component="prediction",
            severity="high",
            root_cause=str(error),
            test_gap=test_gap,
            detection_method="monitoring",
            error_message=str(error),
            tags=["prediction", "ai_failure"]
        )
    
    def report_slo_violation(
        self,
        slo_name: str,
        actual_value: float,
        target_value: float,
        duration_minutes: float
    ) -> ProductionIncident:
        """Quick report for SLO violations."""
        return self.capture.capture_incident(
            title=f"SLO violation: {slo_name}",
            description=f"SLO {slo_name} violated. Actual: {actual_value}, Target: {target_value}",
            component="slo",
            severity="high" if duration_minutes > 10 else "medium",
            root_cause=f"{slo_name} exceeded threshold",
            test_gap="infrastructure_gap",
            detection_method="monitoring",
            duration_minutes=duration_minutes,
            tags=["slo", "violation", slo_name]
        )
