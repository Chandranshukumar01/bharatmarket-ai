#!/usr/bin/env python3
"""
Behavioral Test Enforcement System - Layer 2

Enforces that every service test calls at least ONE business method.
Detects and prevents fake tests that only access attributes.

❌ BAD PATTERN:
segments = service.DEFAULT_SEGMENTS
assert "champions" in segments

✅ REQUIRED PATTERN:
result = service.auto_segment_business(data)
assert result["champions"] > 0
"""

import ast
import re
from pathlib import Path
from typing import List, Dict, Tuple, Any
from dataclasses import dataclass


@dataclass
class TestViolation:
    file: str
    test_name: str
    violation_type: str
    evidence: List[str]
    severity: str


class BehavioralTestEnforcer:
    def __init__(self):
        self.violations: List[TestViolation] = []
        self.test_files: List[Path] = []
        
    def discover_test_files(self) -> List[Path]:
        """Find all test files in the project."""
        self.test_files = list(Path("tests").rglob("test_*.py"))
        self.test_files.extend(list(Path("mutants/tests").rglob("test_*.py")))
        print(f"📋 Found {len(self.test_files)} test files to analyze")
        return self.test_files
    
    def analyze_test_file(self, file_path: Path) -> List[TestViolation]:
        """Analyze a single test file for behavioral violations."""
        violations = []
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
        except:
            return violations
        
        try:
            tree = ast.parse(content)
        except SyntaxError as e:
            violations.append(TestViolation(
                file=str(file_path),
                test_name="SYNTAX_ERROR",
                violation_type="Syntax Error",
                evidence=[f"Syntax error: {str(e)}"],
                severity="High"
            ))
            return violations
        
        # Find all test functions
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
                violation = self._analyze_test_function(node, content, file_path)
                if violation:
                    violations.append(violation)
        
        return violations
    
    def _analyze_test_function(self, test_node: ast.FunctionDef, content: str, file_path: Path) -> TestViolation:
        """Analyze a single test function for behavioral violations."""
        
        # Extract the source code of this test function
        test_lines = content.split('\n')[test_node.lineno-1:test_node.end_lineno]
        test_source = '\n'.join(test_lines)
        
        # Count different types of operations
        method_calls = []
        attribute_access = []
        assertions = []
        
        for node in ast.walk(test_node):
            # Method calls
            if isinstance(node, ast.Call):
                if isinstance(node.func, ast.Attribute):
                    method_calls.append(f"{node.func.attr}()")
                elif isinstance(node.func, ast.Name):
                    method_calls.append(f"{node.func.id}()")
            
            # Attribute access
            elif isinstance(node, ast.Attribute):
                if not isinstance(node.ctx, ast.Del):
                    attribute_access.append(node.attr)
            
            # Assertions
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                if node.func.id.startswith('assert'):
                    assertions.append(node.func.id)
        
        # Check for violations
        violations = []
        
        # Violation 1: No method calls at all
        if not method_calls:
            violations.append("No method calls detected")
        
        # Violation 2: Only DEFAULT_ attribute access (common fake test pattern)
        default_attrs = [attr for attr in attribute_access if attr.startswith('DEFAULT_')]
        if default_attrs and not method_calls:
            violations.append(f"Only DEFAULT_ attributes accessed: {default_attrs[:3]}")
        
        # Violation 3: Only class-level constant access
        constant_attrs = [attr for attr in attribute_access if attr.isupper()]
        if constant_attrs and not method_calls and len(constant_attrs) > 2:
            violations.append(f"Only constants accessed: {constant_attrs[:3]}")
        
        # Violation 4: No assertions (possible smoke test)
        if not assertions and not method_calls:
            violations.append("No assertions and no method calls")
        
        # Violation 5: Test only checks structure, not behavior
        structural_patterns = [
            r'len\(',
            r'type\(',
            r'isinstance\(',
            r'hasattr\(',
            r'getattr\(',
        ]
        
        has_structural_checks = any(re.search(pattern, test_source) for pattern in structural_patterns)
        if has_structural_checks and not method_calls:
            violations.append("Only structural checks (len, type, isinstance) without method calls")
        
        if violations:
            return TestViolation(
                file=str(file_path),
                test_name=test_node.name,
                violation_type="Behavior Not Tested",
                evidence=violations,
                severity="High" if "No method calls" in str(violations) else "Medium"
            )
        
        return None
    
    def detect_service_test_patterns(self) -> List[TestViolation]:
        """Detect specific anti-patterns in service tests."""
        violations = []
        
        for file_path in self.test_files:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
            except:
                continue
            
            # Check for service test anti-patterns
            anti_patterns = [
                (r'service\.DEFAULT_[A-Z_]+', "Accessing DEFAULT_ constants instead of calling methods"),
                (r'service\.[A-Z_]+(?!\()', "Accessing class constants without method calls"),
                (r'segments\s*=\s*service\.', "Assigning service attributes without method calls"),
                (r'config\s*=\s*service\.', "Assigning config without testing behavior"),
            ]
            
            for pattern, description in anti_patterns:
                matches = re.findall(pattern, content)
                if matches:
                    # Check if there are any method calls in the same file
                    has_method_calls = bool(re.search(r'\.\w+\(', content))
                    
                    if not has_method_calls and len(matches) > 1:
                        violations.append(TestViolation(
                            file=str(file_path),
                            test_name="MULTIPLE_TESTS",
                            violation_type="Service Test Anti-Pattern",
                            evidence=[f"{description}: {len(matches)} occurrences"],
                            severity="High"
                        ))
        
        return violations
    
    def generate_enforcement_report(self) -> Dict[str, Any]:
        """Generate comprehensive behavioral test enforcement report."""
        print("🔍 Analyzing behavioral test compliance...")
        
        all_violations = []
        
        # Analyze each test file
        for file_path in self.test_files:
            violations = self.analyze_test_file(file_path)
            all_violations.extend(violations)
        
        # Add service-specific violations
        service_violations = self.detect_service_test_patterns()
        all_violations.extend(service_violations)
        
        # Categorize violations
        by_severity = {
            "High": [v for v in all_violations if v.severity == "High"],
            "Medium": [v for v in all_violations if v.severity == "Medium"],
            "Low": [v for v in all_violations if v.severity == "Low"]
        }
        
        # Generate summary
        summary = {
            "total_tests_analyzed": len(self.test_files),
            "total_violations": len(all_violations),
            "by_severity": {
                "High": len(by_severity["High"]),
                "Medium": len(by_severity["Medium"]),
                "Low": len(by_severity["Low"])
            },
            "compliance_rate": round((1 - len(all_violations) / max(len(self.test_files) * 5, 1)) * 100, 2)  # Assume 5 tests per file avg
        }
        
        # Generate detailed report
        report = {
            "timestamp": "2026-04-23T07:43:00Z",
            "summary": summary,
            "violations": [
                {
                    "file": v.file,
                    "test_name": v.test_name,
                    "violation_type": v.violation_type,
                    "evidence": v.evidence,
                    "severity": v.severity
                }
                for v in all_violations
            ]
        }
        
        # Save report
        import json
        with open("behavioral_test_report.json", "w") as f:
            json.dump(report, f, indent=2)
        
        print(f"✅ Behavioral test analysis complete: {len(all_violations)} violations found")
        return report
    
    def print_summary(self):
        """Print human-readable summary."""
        print("\n" + "="*60)
        print("🎭 BEHAVIORAL TEST ENFORCEMENT SUMMARY")
        print("="*60)
        
        if not self.violations:
            print("✅ All tests pass behavioral compliance!")
            return
        
        by_severity = {}
        for v in self.violations:
            if v.severity not in by_severity:
                by_severity[v.severity] = []
            by_severity[v.severity].append(v)
        
        for severity in ["High", "Medium", "Low"]:
            if severity in by_severity:
                violations = by_severity[severity]
                print(f"\n🔴 {severity} Severity - {len(violations)} violations:")
                
                for v in violations[:5]:  # Show first 5
                    print(f"  📄 {v.file}")
                    print(f"     Test: {v.test_name}")
                    print(f"     Issue: {v.violation_type}")
                    for evidence in v.evidence[:2]:
                        print(f"     Evidence: {evidence}")
                    print()
                
                if len(violations) > 5:
                    print(f"     ... and {len(violations) - 5} more violations")
        
        print(f"\n📊 TOTAL: {len(self.violations)} behavioral test violations")
        print("="*60)
    
    def generate_fix_suggestions(self) -> List[str]:
        """Generate specific fix suggestions for detected violations."""
        suggestions = []
        
        high_violations = [v for v in self.violations if v.severity == "High"]
        
        if high_violations:
            suggestions.append("\n🔧 HIGH PRIORITY FIXES:")
            suggestions.append("1. Add method calls to tests that only access attributes:")
            
            for v in high_violations[:3]:
                if "DEFAULT_" in str(v.evidence):
                    suggestions.append(f"   📄 {v.file}: Replace service.DEFAULT_SEGMENTS with service.get_segments()")
                elif "No method calls" in str(v.evidence):
                    suggestions.append(f"   📄 {v.file}: Add actual business method calls")
        
        suggestions.append("\n📋 REQUIRED PATTERNS:")
        suggestions.append("✅ GOOD: result = service.calculate_rfm_scores(customer_data)")
        suggestions.append("✅ GOOD: segments = service.get_customer_segments(filters)")
        suggestions.append("✅ GOOD: prediction = service.predict_market_trends(data)")
        suggestions.append("")
        suggestions.append("❌ BAD: segments = service.DEFAULT_SEGMENTS")
        suggestions.append("❌ BAD: config = service.CONFIG")
        suggestions.append("❌ BAD: assert len(service.SEGMENTS) > 0")
        
        return suggestions


def main():
    enforcer = BehavioralTestEnforcer()
    enforcer.discover_test_files()
    enforcer.violations = []
    
    # Analyze all test files
    for file_path in enforcer.test_files:
        violations = enforcer.analyze_test_file(file_path)
        enforcer.violations.extend(violations)
    
    # Add service violations
    service_violations = enforcer.detect_service_test_patterns()
    enforcer.violations.extend(service_violations)
    
    # Generate reports
    enforcer.generate_enforcement_report()
    enforcer.print_summary()
    
    # Show fix suggestions
    suggestions = enforcer.generate_fix_suggestions()
    for suggestion in suggestions:
        print(suggestion)


if __name__ == "__main__":
    main()
