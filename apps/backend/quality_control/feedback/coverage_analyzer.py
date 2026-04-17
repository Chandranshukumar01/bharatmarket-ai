"""Coverage Analyzer - Test Coverage Gap Analysis

Identifies which production code paths lack test coverage
and recommends new test scenarios based on:
- Static analysis of source code
- Runtime coverage data
- Incident history patterns

Industry Pattern: "What code isn't tested? What should be?"
"""

from typing import List, Dict, Optional, Any, Set, Tuple
from dataclasses import dataclass
from datetime import datetime
import ast
import os
import logging

from .incident_capture import ProductionIncident, TestGapCategory

logger = logging.getLogger(__name__)


@dataclass
class CoverageGap:
    """Represents a gap in test coverage."""
    component: str
    file_path: str
    line_start: int
    line_end: int
    gap_type: str  # function, branch, line, path
    severity: str  # critical, high, medium, low
    description: str
    suggested_test: Optional[str] = None


@dataclass  
class ComponentCoverage:
    """Coverage metrics for a component."""
    component: str
    line_coverage: float
    branch_coverage: float
    function_coverage: float
    uncovered_lines: List[int]
    uncovered_functions: List[str]
    test_files: List[str]
    last_updated: datetime


class CoverageAnalyzer:
    """Analyze test coverage gaps in the codebase.
    
    Combines static analysis, runtime data, and incident history
to identify where tests are needed most.
    """
    
    def __init__(self, source_dir: str = "backend/", test_dir: str = "tests/"):
        self.source_dir = source_dir
        self.test_dir = test_dir
        
        # Coverage data storage
        self.component_coverage: Dict[str, ComponentCoverage] = {}
        self.coverage_gaps: List[CoverageGap] = []
        self.risk_scores: Dict[str, float] = {}
        
        logger.info(f"CoverageAnalyzer initialized: {source_dir} -> {test_dir}")
    
    def analyze_component(self, component: str) -> ComponentCoverage:
        """Analyze coverage for a specific component.
        
        Args:
            component: Component name (e.g., 'prediction', 'campaign')
            
        Returns:
            ComponentCoverage with metrics
        """
        # Find source files for component
        source_files = self._find_source_files(component)
        
        # Find test files for component
        test_files = self._find_test_files(component)
        
        # Calculate metrics
        metrics = self._calculate_coverage_metrics(source_files, test_files)
        
        coverage = ComponentCoverage(
            component=component,
            line_coverage=metrics["line_coverage"],
            branch_coverage=metrics.get("branch_coverage", 0.0),
            function_coverage=metrics["function_coverage"],
            uncovered_lines=metrics.get("uncovered_lines", []),
            uncovered_functions=metrics.get("uncovered_functions", []),
            test_files=test_files,
            last_updated=datetime.now()
        )
        
        self.component_coverage[component] = coverage
        
        return coverage
    
    def analyze_all_components(self) -> Dict[str, ComponentCoverage]:
        """Analyze coverage for all components."""
        components = self._discover_components()
        
        for component in components:
            try:
                self.analyze_component(component)
            except Exception as e:
                logger.error(f"Failed to analyze {component}: {e}")
        
        return self.component_coverage
    
    def identify_gaps(
        self,
        min_coverage: float = 80.0
    ) -> List[CoverageGap]:
        """Identify specific coverage gaps.
        
        Args:
            min_coverage: Minimum acceptable coverage percentage
            
        Returns:
            List of coverage gaps
        """
        gaps = []
        
        for component, coverage in self.component_coverage.items():
            # Check line coverage
            if coverage.line_coverage < min_coverage:
                gap = CoverageGap(
                    component=component,
                    file_path=f"{self.source_dir}{component}/",
                    line_start=0,
                    line_end=0,
                    gap_type="line_coverage",
                    severity=self._coverage_to_severity(coverage.line_coverage),
                    description=f"Line coverage {coverage.line_coverage:.1f}% below target {min_coverage}%",
                    suggested_test=f"Add tests for uncovered lines: {coverage.uncovered_lines[:10]}"
                )
                gaps.append(gap)
            
            # Check function coverage
            if coverage.function_coverage < min_coverage:
                gap = CoverageGap(
                    component=component,
                    file_path=f"{self.source_dir}{component}/",
                    line_start=0,
                    line_end=0,
                    gap_type="function_coverage",
                    severity=self._coverage_to_severity(coverage.function_coverage),
                    description=f"Function coverage {coverage.function_coverage:.1f}% below target {min_coverage}%",
                    suggested_test=f"Add tests for functions: {coverage.uncovered_functions[:5]}"
                )
                gaps.append(gap)
        
        self.coverage_gaps = gaps
        return gaps
    
    def prioritize_gaps(
        self,
        incidents: Optional[List[ProductionIncident]] = None
    ) -> List[CoverageGap]:
        """Prioritize gaps based on risk and incident history.
        
        Args:
            incidents: Optional incident history for risk weighting
            
        Returns:
            Prioritized list of gaps
        """
        gaps = self.coverage_gaps or self.identify_gaps()
        
        # Calculate risk scores
        for gap in gaps:
            risk_score = self._calculate_risk_score(gap, incidents)
            self.risk_scores[gap.component] = risk_score
        
        # Sort by severity then risk score
        severity_order = {"critical": 4, "high": 3, "medium": 2, "low": 1}
        
        prioritized = sorted(
            gaps,
            key=lambda g: (
                severity_order.get(g.severity, 0),
                self.risk_scores.get(g.component, 0)
            ),
            reverse=True
        )
        
        return prioritized
    
    def generate_recommendations(
        self,
        max_recommendations: int = 10
    ) -> List[Dict[str, Any]]:
        """Generate prioritized test recommendations.
        
        Returns:
            List of recommendations with priority and rationale
        """
        recommendations = []
        
        # Get prioritized gaps
        gaps = self.prioritize_gaps()
        
        for gap in gaps[:max_recommendations]:
            # Generate specific recommendation
            rec = self._create_recommendation(gap)
            if rec:
                recommendations.append(rec)
        
        return recommendations
    
    def get_coverage_report(self) -> Dict[str, Any]:
        """Generate comprehensive coverage report.
        
        Returns:
            Full coverage report with metrics, gaps, and recommendations
        """
        # Ensure we have data
        if not self.component_coverage:
            self.analyze_all_components()
        
        if not self.coverage_gaps:
            self.identify_gaps()
        
        # Calculate overall metrics
        if self.component_coverage:
            overall_line = sum(c.line_coverage for c in self.component_coverage.values()) / len(self.component_coverage)
            overall_function = sum(c.function_coverage for c in self.component_coverage.values()) / len(self.component_coverage)
        else:
            overall_line = 0.0
            overall_function = 0.0
        
        return {
            "summary": {
                "total_components": len(self.component_coverage),
                "overall_line_coverage": overall_line,
                "overall_function_coverage": overall_function,
                "gaps_identified": len(self.coverage_gaps),
                "critical_gaps": sum(1 for g in self.coverage_gaps if g.severity == "critical"),
                "high_gaps": sum(1 for g in self.coverage_gaps if g.severity == "high"),
                "report_generated": datetime.now().isoformat()
            },
            "component_details": {
                name: {
                    "line_coverage": c.line_coverage,
                    "function_coverage": c.function_coverage,
                    "test_files": len(c.test_files),
                    "status": "adequate" if c.line_coverage > 80 else "needs_improvement"
                }
                for name, c in self.component_coverage.items()
            },
            "gaps": [
                {
                    "component": g.component,
                    "gap_type": g.gap_type,
                    "severity": g.severity,
                    "description": g.description,
                    "risk_score": self.risk_scores.get(g.component, 0)
                }
                for g in self.coverage_gaps
            ],
            "recommendations": self.generate_recommendations()
        }
    
    def _find_source_files(self, component: str) -> List[str]:
        """Find source files for a component."""
        # In production, would scan directory
        # Simplified implementation
        component_dir = os.path.join(self.source_dir, component)
        if os.path.exists(component_dir):
            return [
                os.path.join(component_dir, f)
                for f in os.listdir(component_dir)
                if f.endswith('.py')
            ]
        return []
    
    def _find_test_files(self, component: str) -> List[str]:
        """Find test files for a component."""
        test_patterns = [
            f"test_{component}.py",
            f"test_{component}_*.py",
            f"{component}/test_*.py"
        ]
        
        test_files = []
        if os.path.exists(self.test_dir):
            for root, dirs, files in os.walk(self.test_dir):
                for file in files:
                    if file.endswith('.py') and component in file.lower():
                        test_files.append(os.path.join(root, file))
        
        return test_files
    
    def _calculate_coverage_metrics(
        self,
        source_files: List[str],
        test_files: List[str]
    ) -> Dict[str, Any]:
        """Calculate coverage metrics.
        
        Simplified implementation - in production would use coverage.py
        """
        # Estimate coverage based on test file count
        if not source_files:
            return {
                "line_coverage": 0.0,
                "function_coverage": 0.0,
                "uncovered_lines": [],
                "uncovered_functions": []
            }
        
        # Heuristic: More test files = higher coverage
        # In production, would use actual coverage data
        test_to_source_ratio = len(test_files) / len(source_files)
        estimated_coverage = min(100.0, test_to_source_ratio * 40.0)
        
        # Parse source to find functions
        all_functions = []
        for source_file in source_files:
            try:
                functions = self._extract_functions(source_file)
                all_functions.extend(functions)
            except Exception as e:
                logger.warning(f"Failed to parse {source_file}: {e}")
        
        # Estimate function coverage
        # Assume tests cover functions with "test_" prefix matching
        tested_functions = len(test_files) * 3  # Heuristic
        function_coverage = min(100.0, (tested_functions / max(1, len(all_functions))) * 100)
        
        return {
            "line_coverage": estimated_coverage,
            "function_coverage": function_coverage,
            "uncovered_lines": [],  # Would need actual coverage data
            "uncovered_functions": all_functions[tested_functions:] if len(all_functions) > tested_functions else []
        }
    
    def _extract_functions(self, file_path: str) -> List[str]:
        """Extract function names from Python file."""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                tree = ast.parse(f.read())
            
            functions = []
            for node in ast.walk(tree):
                if isinstance(node, ast.FunctionDef):
                    functions.append(node.name)
            
            return functions
        except Exception as e:
            logger.warning(f"Failed to extract functions from {file_path}: {e}")
            return []
    
    def _discover_components(self) -> List[str]:
        """Discover all components in source directory."""
        if not os.path.exists(self.source_dir):
            return []
        
        components = []
        for item in os.listdir(self.source_dir):
            item_path = os.path.join(self.source_dir, item)
            if os.path.isdir(item_path) and not item.startswith('__'):
                components.append(item)
        
        return components
    
    def _coverage_to_severity(self, coverage: float) -> str:
        """Convert coverage percentage to severity."""
        if coverage < 50:
            return "critical"
        elif coverage < 70:
            return "high"
        elif coverage < 80:
            return "medium"
        else:
            return "low"
    
    def _calculate_risk_score(
        self,
        gap: CoverageGap,
        incidents: Optional[List[ProductionIncident]]
    ) -> float:
        """Calculate risk score for a gap."""
        score = 0.0
        
        # Base score from coverage
        if gap.severity == "critical":
            score += 100
        elif gap.severity == "high":
            score += 50
        elif gap.severity == "medium":
            score += 25
        
        # Boost if component has incident history
        if incidents:
            component_incidents = [
                i for i in incidents
                if i.component == gap.component
            ]
            score += len(component_incidents) * 10
        
        return score
    
    def _create_recommendation(self, gap: CoverageGap) -> Optional[Dict[str, Any]]:
        """Create a specific test recommendation."""
        return {
            "priority": gap.severity,
            "component": gap.component,
            "recommendation_type": f"add_{gap.gap_type}_tests",
            "description": gap.description,
            "suggested_approach": gap.suggested_test or "Create unit tests for uncovered code",
            "estimated_effort": "2-4 hours" if gap.severity == "critical" else "1-2 hours",
            "files_to_test": gap.file_path
        }


class TestCoverageTracker:
    """Track coverage improvements over time.
    
    Maintains history of coverage metrics and shows trends.
    """
    
    def __init__(self):
        self.history: List[Dict[str, Any]] = []
    
    def record_snapshot(self, report: Dict[str, Any]):
        """Record a coverage snapshot."""
        snapshot = {
            "timestamp": datetime.now().isoformat(),
            "overall_coverage": report["summary"]["overall_line_coverage"],
            "components_tested": report["summary"]["total_components"],
            "gaps_count": report["summary"]["gaps_identified"]
        }
        self.history.append(snapshot)
    
    def get_trend(self, days: int = 30) -> Dict[str, Any]:
        """Get coverage trend over time."""
        if not self.history:
            return {"message": "No history available"}
        
        recent = self.history[-days:] if len(self.history) > days else self.history
        
        if len(recent) < 2:
            return {"message": "Need more data points for trend"}
        
        first = recent[0]["overall_coverage"]
        last = recent[-1]["overall_coverage"]
        change = last - first
        
        return {
            "period_days": len(recent),
            "coverage_change": change,
            "trend": "improving" if change > 0 else "declining" if change < 0 else "stable",
            "current_coverage": last,
            "projected_coverage": last + (change / len(recent)) * 30 if len(recent) > 0 else last
        }
