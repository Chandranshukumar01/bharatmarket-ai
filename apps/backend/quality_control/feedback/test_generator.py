"""Test Generator - Auto-generate tests from production incidents

Converts production failures into regression tests.
Industry Pattern: "Every outage becomes a test within 48 hours" - Google SRE
"""

from typing import List, Dict, Optional, Any, Callable
from datetime import datetime
from dataclasses import dataclass
import re
import logging

from .incident_capture import ProductionIncident, TestGapCategory

logger = logging.getLogger(__name__)


@dataclass
class TestTemplate:
    """Template for generating test code."""
    name: str
    description: str
    template_code: str
    required_imports: List[str]
    applicable_gaps: List[str]


class TestGenerator:
    """Generate test cases from production incidents.
    
    Implements industry best practice of converting every production
    failure into a regression test to prevent recurrence.
    """
    
    def __init__(self, output_dir: str = "tests/regression/"):
        self.output_dir = output_dir
        
        # Test templates by gap type
        self.templates: Dict[str, TestTemplate] = {
            TestGapCategory.MISSING_TEST.value: TestTemplate(
                name="missing_test_regression",
                description="Test for functionality that had no test coverage",
                template_code='''
class Test{Component}Regression_{IncidentId}:
    """
    Regression test for incident {incident_id}
    
    Incident: {title}
    Date: {timestamp}
    Component: {component}
    
    This test verifies that {root_cause} does not recur.
    """
    
    def test_{test_name}(self):
        """
        Scenario: {description}
        
        Expected: {expected_behavior}
        """
        # Arrange
        {arrange_code}
        
        # Act
        {act_code}
        
        # Assert
        {assert_code}
''',
                required_imports=["import pytest"],
                applicable_gaps=[TestGapCategory.MISSING_TEST.value]
            ),
            
            TestGapCategory.DATA_DRIFT.value: TestTemplate(
                name="data_drift_regression",
                description="Test for data distribution changes",
                template_code='''
class Test{Component}DataDrift_{IncidentId}:
    """
    Data drift regression test for incident {incident_id}
    
    Incident: {title}
    Root Cause: {root_cause}
    
    This test validates data schema and distribution.
    """
    
    def test_data_schema_validation(self):
        """Verify data meets expected schema."""
        data = {sample_data}
        
        # Schema validation
        assert "required_field" in data
        assert isinstance(data["required_field"], expected_type)
    
    def test_data_distribution_bounds(self):
        """Verify data within acceptable bounds."""
        values = {sample_values}
        
        # Distribution checks
        assert min(values) >= {expected_min}
        assert max(values) <= {expected_max}
        assert statistics.mean(values) > {expected_mean_min}
''',
                required_imports=["import pytest", "import statistics"],
                applicable_gaps=[TestGapCategory.DATA_DRIFT.value]
            ),
            
            TestGapCategory.TIMING_ISSUE.value: TestTemplate(
                name="timing_race_condition",
                description="Test for race conditions and timing issues",
                template_code='''
import asyncio
import pytest

class Test{Component}Concurrency_{IncidentId}:
    """
    Concurrency regression test for incident {incident_id}
    
    Incident: {title}
    Root Cause: {root_cause}
    """
    
    @pytest.mark.asyncio
    async def test_concurrent_access_safety(self):
        """Verify thread/async safety."""
        # Simulate concurrent access
        tasks = []
        for i in range(10):
            task = asyncio.create_task({async_operation})
            tasks.append(task)
        
        results = await asyncio.gather(*tasks)
        
        # Verify no race conditions
        assert len(results) == 10
        assert all(r is not None for r in results)
    
    def test_resource_cleanup(self):
        """Verify proper resource cleanup."""
        # Multiple create/destroy cycles
        for _ in range(100):
            resource = {create_resource}
            {use_resource}
            {destroy_resource}
        
        # Verify no leaks
        assert {check_no_leaks}
''',
                required_imports=["import asyncio", "import pytest"],
                applicable_gaps=[TestGapCategory.TIMING_ISSUE.value]
            ),
            
            TestGapCategory.INFRASTRUCTURE_GAP.value: TestTemplate(
                name="infrastructure_failure",
                description="Test for infrastructure failure handling",
                template_code='''
import pytest
from unittest.mock import patch, MagicMock

class Test{Component}FailureHandling_{IncidentId}:
    """
    Failure handling regression test for incident {incident_id}
    
    Incident: {title}
    Root Cause: {root_cause}
    
    Tests graceful degradation under infrastructure failures.
    """
    
    def test_database_timeout_fallback(self):
        """Verify graceful handling of DB timeout."""
        with patch('{db_client}') as mock_db:
            mock_db.execute.side_effect = TimeoutError("DB timeout")
            
            # Should fallback, not crash
            result = {operation_with_fallback}
            
            assert result is not None
            assert result.get("degraded") is True
    
    def test_circuit_breaker_activation(self):
        """Verify circuit breaker opens on repeated failures."""
        failures = 0
        for _ in range(5):
            try:
                {operation_that_fails}
            except Exception:
                failures += 1
        
        # Circuit should be open
        assert failures >= 5
        assert {check_circuit_open}
''',
                required_imports=["import pytest", "from unittest.mock import patch, MagicMock"],
                applicable_gaps=[TestGapCategory.INFRASTRUCTURE_GAP.value]
            ),
            
            TestGapCategory.EDGE_CASE.value: TestTemplate(
                name="edge_case_handling",
                description="Test for unusual input combinations",
                template_code='''
import pytest

class Test{Component}EdgeCases_{IncidentId}:
    """
    Edge case regression test for incident {incident_id}
    
    Incident: {title}
    Trigger: {root_cause}
    
    Tests boundary conditions and unusual inputs.
    """
    
    @pytest.mark.parametrize("input_value,expected", [
        ({edge_case_1}, {expected_1}),
        ({edge_case_2}, {expected_2}),
        ({edge_case_3}, {expected_3}),
    ])
    def test_edge_case_handling(self, input_value, expected):
        """Verify correct handling of edge cases."""
        result = {operation}(input_value)
        assert result == expected
    
    def test_empty_input_handling(self):
        """Verify graceful handling of empty/null input."""
        result = {operation}(None)
        assert result is not None  # Should not crash
        assert result.get("error") is not None  # Should return error info
''',
                required_imports=["import pytest"],
                applicable_gaps=[TestGapCategory.EDGE_CASE.value]
            ),
            
            TestGapCategory.LOAD_ISSUE.value: TestTemplate(
                name="load_stress_test",
                description="Test for issues appearing under load",
                template_code='''
import pytest
import concurrent.futures

class Test{Component}LoadHandling_{IncidentId}:
    """
    Load test regression for incident {incident_id}
    
    Incident: {title}
    Root Cause: {root_cause}
    
    Verifies system behavior under concurrent load.
    """
    
    def test_concurrent_requests(self):
        """Verify correct handling of concurrent requests."""
        def make_request(i):
            return {operation}(request_id=i)
        
        with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
            futures = [executor.submit(make_request, i) for i in range(50)]
            results = [f.result() for f in concurrent.futures.as_completed(futures)]
        
        # All requests should succeed
        assert len(results) == 50
        assert all(r is not None for r in results)
        
        # No data corruption
        assert len(set(r.get("id") for r in results)) == 50
''',
                required_imports=["import pytest", "import concurrent.futures"],
                applicable_gaps=[TestGapCategory.LOAD_ISSUE.value]
            )
        }
        
        logger.info(f"TestGenerator initialized with {len(self.templates)} templates")
    
    def generate_test(self, incident: ProductionIncident) -> Dict[str, Any]:
        """Generate test code from an incident.
        
        Args:
            incident: Production incident to convert to test
            
        Returns:
            Dictionary with test_code, file_path, and metadata
        """
        # Find appropriate template
        template = self._select_template(incident)
        if not template:
            logger.warning(f"No template found for test gap: {incident.test_gap}")
            return self._generate_generic_test(incident)
        
        # Generate test code
        test_code = self._fill_template(template, incident)
        
        # Generate file path
        file_path = self._generate_file_path(incident)
        
        logger.info(f"Generated test for incident {incident.incident_id}: {file_path}")
        
        return {
            "test_code": test_code,
            "file_path": file_path,
            "template_used": template.name,
            "incident_id": incident.incident_id,
            "component": incident.component
        }
    
    def _select_template(self, incident: ProductionIncident) -> Optional[TestTemplate]:
        """Select appropriate template for incident."""
        # Try exact match
        if incident.test_gap in self.templates:
            return self.templates[incident.test_gap]
        
        # Default to missing test template
        return self.templates.get(TestGapCategory.MISSING_TEST.value)
    
    def _fill_template(self, template: TestTemplate, incident: ProductionIncident) -> str:
        """Fill template with incident data."""
        # Prepare template variables
        variables = {
            "IncidentId": self._to_camel_case(incident.incident_id),
            "incident_id": incident.incident_id,
            "Component": self._to_class_name(incident.component),
            "component": incident.component,
            "title": incident.title,
            "description": incident.description[:200],  # Truncate
            "root_cause": incident.root_cause[:100],
            "timestamp": incident.timestamp.strftime("%Y-%m-%d %H:%M"),
            "test_name": self._to_snake_case(incident.title[:30]),
            "expected_behavior": "System handles error gracefully",
            # Placeholders for code sections
            "arrange_code": "# TODO: Set up test data",
            "act_code": "# TODO: Execute operation",
            "assert_code": "# TODO: Verify expected behavior",
        }
        
        # Fill template
        code = template.template_code
        for key, value in variables.items():
            placeholder = "{" + key + "}"
            code = code.replace(placeholder, str(value))
        
        # Add imports at top
        imports = "\n".join(template.required_imports)
        
        return f"{imports}\n{code}"
    
    def _generate_generic_test(self, incident: ProductionIncident) -> Dict[str, Any]:
        """Generate generic test when no template matches."""
        code = f'''"""
Regression test for incident {incident.incident_id}

Generated: {datetime.now().isoformat()}
Component: {incident.component}
Severity: {incident.severity}

Incident: {incident.title}
Description: {incident.description[:200]}
Root Cause: {incident.root_cause}
"""
import pytest

class Test{self._to_class_name(incident.component)}Regression_{incident.incident_id.split("-")[-1]}:
    """
    Regression test to prevent recurrence of incident {incident.incident_id}
    """
    
    def test_incident_regression(self):
        """
        Verify that the issue described in incident {incident.incident_id}
        does not recur.
        
        TODO: Implement based on incident details
        """
        # Arrange: Set up conditions that triggered the incident
        
        # Act: Execute the operation that failed
        
        # Assert: Verify expected behavior (not the failure)
        assert True  # Placeholder
'''
        
        file_path = f"{self.output_dir}test_{incident.component}_regression.py"
        
        return {
            "test_code": code,
            "file_path": file_path,
            "template_used": "generic",
            "incident_id": incident.incident_id,
            "component": incident.component
        }
    
    def _generate_file_path(self, incident: ProductionIncident) -> str:
        """Generate file path for test."""
        component = incident.component.lower().replace(" ", "_")
        date_part = incident.timestamp.strftime("%Y%m%d")
        
        return f"{self.output_dir}{component}/test_{component}_regression_{date_part}.py"
    
    def _to_class_name(self, name: str) -> str:
        """Convert to CamelCase class name."""
        words = re.split(r'[_\-\s]+', name)
        return ''.join(word.capitalize() for word in words if word)
    
    def _to_snake_case(self, name: str) -> str:
        """Convert to snake_case."""
        # Replace non-alphanumeric with underscore
        name = re.sub(r'[^a-zA-Z0-9]+', '_', name)
        # Remove leading/trailing underscores
        name = name.strip('_')
        # Lowercase
        return name.lower()[:50]
    
    def _to_camel_case(self, name: str) -> str:
        """Convert to camelCase."""
        words = re.split(r'[_\-\s]+', name)
        if not words:
            return ""
        first = words[0].lower()
        rest = [word.capitalize() for word in words[1:]]
        return first + ''.join(rest)
    
    def generate_tests_batch(
        self,
        incidents: List[ProductionIncident]
    ) -> List[Dict[str, Any]]:
        """Generate tests for multiple incidents."""
        results = []
        
        for incident in incidents:
            try:
                test_data = self.generate_test(incident)
                results.append(test_data)
            except Exception as e:
                logger.error(f"Failed to generate test for {incident.incident_id}: {e}")
        
        return results
    
    def get_template_stats(self) -> Dict[str, Any]:
        """Get statistics about available templates."""
        return {
            "total_templates": len(self.templates),
            "templates": [
                {
                    "name": t.name,
                    "description": t.description,
                    "applicable_gaps": t.applicable_gaps
                }
                for t in self.templates.values()
            ]
        }


class CoverageAnalyzer:
    """Analyze test coverage gaps.
    
    Identifies which production code paths lack test coverage
    and recommends new test scenarios.
    """
    
    def __init__(self):
        self.coverage_data: Dict[str, float] = {}
        self.uncovered_paths: List[Dict] = []
    
    def analyze_coverage(
        self,
        source_files: List[str],
        test_files: List[str]
    ) -> Dict[str, Any]:
        """Analyze coverage between source and test files.
        
        This is a simplified analysis. In production, would use
        actual coverage tools like coverage.py or pytest-cov.
        """
        # Map components to test files
        component_coverage = {}
        
        for source in source_files:
            component = self._extract_component(source)
            matching_tests = [
                t for t in test_files
                if component in t.lower()
            ]
            
            coverage_score = min(100, len(matching_tests) * 20)  # Simplified
            component_coverage[component] = {
                "source_file": source,
                "test_files": matching_tests,
                "estimated_coverage": coverage_score,
                "status": "adequate" if coverage_score > 80 else "needs_improvement"
            }
        
        return {
            "overall_coverage": sum(
                c["estimated_coverage"] for c in component_coverage.values()
            ) / len(component_coverage) if component_coverage else 0,
            "component_breakdown": component_coverage,
            "recommendations": self._generate_recommendations(component_coverage)
        }
    
    def _extract_component(self, file_path: str) -> str:
        """Extract component name from file path."""
        # Simple extraction - would be more sophisticated in production
        parts = file_path.replace("\\", "/").split("/")
        filename = parts[-1] if parts else ""
        return filename.replace(".py", "").replace("_", " ")
    
    def _generate_recommendations(
        self,
        coverage_data: Dict[str, Any]
    ) -> List[str]:
        """Generate recommendations for improving coverage."""
        recommendations = []
        
        for component, data in coverage_data.items():
            if data["estimated_coverage"] < 50:
                recommendations.append(
                    f"Priority: Add comprehensive tests for {component} "
                    f"(current coverage: {data['estimated_coverage']:.0f}%)"
                )
            elif data["estimated_coverage"] < 80:
                recommendations.append(
                    f"Add edge case tests for {component} "
                    f"(current coverage: {data['estimated_coverage']:.0f}%)"
                )
        
        return recommendations
    
    def identify_gaps_from_incidents(
        self,
        incidents: List[ProductionIncident]
    ) -> List[Dict[str, Any]]:
        """Identify coverage gaps based on incident history."""
        gaps = []
        
        # Group incidents by component
        by_component: Dict[str, List[ProductionIncident]] = {}
        for incident in incidents:
            comp = incident.component
            if comp not in by_component:
                by_component[comp] = []
            by_component[comp].append(incident)
        
        # Identify patterns
        for component, comp_incidents in by_component.items():
            missing_tests = [
                i for i in comp_incidents
                if i.test_gap == TestGapCategory.MISSING_TEST.value
            ]
            
            if len(missing_tests) > 2:
                gaps.append({
                    "component": component,
                    "gap_type": "missing_test_coverage",
                    "severity": "high" if len(missing_tests) > 5 else "medium",
                    "incident_count": len(missing_tests),
                    "recommendation": f"Add comprehensive test suite for {component}"
                })
        
        return gaps
