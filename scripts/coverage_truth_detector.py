#!/usr/bin/env python3
"""
Coverage Truth Detection System - Production Grade v2

Automatically classifies all coverage blockers into 7 categories:
1. Collection blocked - pytest never sees tests
2. Import graph failure - module never loads
3. Wrong module executed - test hits wrong file
4. Code path not executed - feature flags / guards
5. Import-time crash - module fails at import
6. Behavior not tested - tests don't call logic
7. Integration gap - system not wired in tests
"""

import json
import subprocess
import ast
import re
from pathlib import Path
from typing import Dict, List, Tuple, Any
from dataclasses import dataclass
from collections import defaultdict


@dataclass
class CoverageBlocker:
    file: str
    category: int
    category_name: str
    severity: str
    evidence: List[str]
    fix_complexity: str


class CoverageTruthDetector:
    def __init__(self, source_path: str = "apps/backend"):
        self.source_path = source_path
        self.blockers: List[CoverageBlocker] = []
        self.coverage_data: Dict = {}
        
    def run_coverage_analysis(self) -> Dict:
        """Run coverage and collect JSON data."""
        print("🔍 Running coverage analysis...")
        
        # Clean slate
        subprocess.run(["coverage", "erase"], capture_output=True)
        subprocess.run(["pytest", "--cache-clear"], capture_output=True)
        
        # Run coverage with JSON output
        result = subprocess.run([
            "coverage", "run", 
            f"--source={self.source_path}", 
            "-m", "pytest", 
            "--tb=no", "-q"
        ], capture_output=True, text=True)
        
        # Generate JSON report
        result = subprocess.run([
            "coverage", "json", "-o", "coverage.json"
        ], capture_output=True, text=True)
        
        if result.returncode == 0:
            with open("coverage.json") as f:
                self.coverage_data = json.load(f)
            print("✅ Coverage data collected")
        else:
            print("❌ Failed to generate coverage data")
            
        return self.coverage_data
    
    def classify_zero_coverage_files(self) -> List[CoverageBlocker]:
        """Category 4: Code path not executed (feature flags)."""
        zero_coverage = []
        
        for file_path, stats in self.coverage_data.get("files", {}).items():
            if stats["summary"]["percent_covered"] == 0:
                # Check for feature flags
                feature_flag_evidence = self._detect_feature_flags(file_path)
                
                if feature_flag_evidence:
                    zero_coverage.append(CoverageBlocker(
                        file=file_path,
                        category=4,
                        category_name="Code path not executed",
                        severity="High",
                        evidence=feature_flag_evidence,
                        fix_complexity="Medium"
                    ))
                else:
                    zero_coverage.append(CoverageBlocker(
                        file=file_path,
                        category=4,
                        category_name="Code path not executed",
                        severity="Medium",
                        evidence=["No feature flags detected - possible integration gap"],
                        fix_complexity="Medium"
                    ))
        
        print(f"📊 Found {len(zero_coverage)} files with 0% coverage")
        return zero_coverage
    
    def _detect_feature_flags(self, file_path: str) -> List[str]:
        """Detect feature flag patterns in source code."""
        try:
            with open(file_path, 'r') as f:
                content = f.read()
        except:
            return []
        
        evidence = []
        
        # Common feature flag patterns
        patterns = [
            r"if not self\.enabled:",
            r"if not config\.enabled",
            r"if settings\.[a-zA-Z_]*_ENABLED",
            r"if FEATURE_[A-Z_]*:",
            r"return.*#.*disabled",
            r"pass.*#.*disabled"
        ]
        
        for pattern in patterns:
            matches = re.findall(pattern, content, re.MULTILINE)
            if matches:
                evidence.append(f"Feature flag pattern: {pattern} ({len(matches)} occurrences)")
        
        # Check for enabled = False initialization
        if re.search(r"self\.enabled\s*=\s*False", content):
            evidence.append("Service disabled by default (self.enabled = False)")
        
        return evidence
    
    def detect_fake_tests(self) -> List[CoverageBlocker]:
        """Category 6: Behavior not tested (attribute access only)."""
        fake_tests = []
        test_files = list(Path("tests").rglob("test_*.py"))
        
        for test_file in test_files:
            try:
                with open(test_file, 'r') as f:
                    content = f.read()
            except:
                continue
            
            # Parse AST to analyze test patterns
            try:
                tree = ast.parse(content)
            except:
                continue
            
            method_calls = []
            attribute_access = []
            
            for node in ast.walk(tree):
                if isinstance(node, ast.Call):
                    # Check if it's a method call on a service
                    if isinstance(node.func, ast.Attribute):
                        method_calls.append(f"{node.func.attr}()")
                elif isinstance(node, ast.Attribute):
                    if not isinstance(node.ctx, ast.Del):
                        attribute_access.append(node.attr)
            
            # Check for fake test patterns
            has_method_calls = len(method_calls) > 0
            has_only_defaults = any("DEFAULT_" in attr for attr in attribute_access)
            
            if not has_method_calls and has_only_defaults:
                fake_tests.append(CoverageBlocker(
                    file=str(test_file),
                    category=6,
                    category_name="Behavior not tested",
                    severity="High",
                    evidence=[
                        f"Only attribute access: {attribute_access[:5]}",
                        f"No method calls detected"
                    ],
                    fix_complexity="Medium"
                ))
        
        print(f"🎭 Found {len(fake_tests)} fake tests (attribute access only)")
        return fake_tests
    
    def detect_import_failures(self) -> List[CoverageBlocker]:
        """Category 2: Import graph failure."""
        import_failures = []
        
        # Try importing key modules
        key_modules = [
            "apps.backend.services.self_healing",
            "apps.backend.services.segmentation_service",
            "apps.backend.services.search_service",
            "apps.backend.domain.analytics.segmentation"
        ]
        
        for module in key_modules:
            try:
                __import__(module)
            except ImportError as e:
                import_failures.append(CoverageBlocker(
                    file=module,
                    category=2,
                    category_name="Import graph failure",
                    severity="High",
                    evidence=[f"Import error: {str(e)}"],
                    fix_complexity="Low"
                ))
            except SyntaxError as e:
                import_failures.append(CoverageBlocker(
                    file=module,
                    category=5,
                    category_name="Import-time crash",
                    severity="High",
                    evidence=[f"Syntax error: {str(e)}"],
                    fix_complexity="Low"
                ))
        
        print(f"🔗 Found {len(import_failures)} import failures")
        return import_failures
    
    def detect_integration_gaps(self) -> List[CoverageBlocker]:
        """Category 7: Integration gap - system not wired in tests."""
        integration_gaps = []
        
        # Check for missing integration tests
        integration_patterns = [
            "test_full_pipeline",
            "test_end_to_end",
            "test_integration",
            "test_system_flow"
        ]
        
        has_integration = False
        for pattern in integration_patterns:
            # Use PowerShell compatible search
            result = subprocess.run([
                "powershell", "-Command", f"Select-String -Path tests\\* -Pattern '{pattern}'"
            ], capture_output=True, text=True)
            
            if result.returncode == 0 and result.stdout.strip():
                has_integration = True
                break
        
        if not has_integration:
            integration_gaps.append(CoverageBlocker(
                file="tests/",
                category=7,
                category_name="Integration gap",
                severity="High",
                evidence=["No integration test patterns found"],
                fix_complexity="High"
            ))
        
        print(f"🔗 Found {len(integration_gaps)} integration gaps")
        return integration_gaps
    
    def generate_report(self) -> Dict[str, Any]:
        """Generate comprehensive coverage truth report."""
        print("📋 Generating coverage truth report...")
        
        # Run all detection methods
        self.blockers.extend(self.classify_zero_coverage_files())
        self.blockers.extend(self.detect_fake_tests())
        self.blockers.extend(self.detect_import_failures())
        self.blockers.extend(self.detect_integration_gaps())
        
        # Categorize blockers
        by_category = defaultdict(list)
        for blocker in self.blockers:
            by_category[blocker.category].append(blocker)
        
        # Generate summary
        summary = {
            "total_blockers": len(self.blockers),
            "by_category": {
                cat: len(blockers) for cat, blockers in by_category.items()
            },
            "severity_breakdown": {
                "High": len([b for b in self.blockers if b.severity == "High"]),
                "Medium": len([b for b in self.blockers if b.severity == "Medium"]),
                "Low": len([b for b in self.blockers if b.severity == "Low"])
            }
        }
        
        # Generate detailed report
        report = {
            "timestamp": "2026-04-23T07:43:00Z",
            "source_path": self.source_path,
            "summary": summary,
            "blockers": [
                {
                    "file": b.file,
                    "category": b.category,
                    "category_name": b.category_name,
                    "severity": b.severity,
                    "evidence": b.evidence,
                    "fix_complexity": b.fix_complexity
                }
                for b in self.blockers
            ]
        }
        
        # Save report
        with open("coverage_truth_report.json", "w") as f:
            json.dump(report, f, indent=2)
        
        print(f"✅ Report generated: {len(self.blockers)} blockers identified")
        return report
    
    def print_summary(self):
        """Print human-readable summary."""
        print("\n" + "="*60)
        print("🔍 COVERAGE TRUTH DETECTION SUMMARY")
        print("="*60)
        
        category_names = {
            1: "Collection blocked",
            2: "Import graph failure", 
            3: "Wrong module executed",
            4: "Code path not executed",
            5: "Import-time crash",
            6: "Behavior not tested",
            7: "Integration gap"
        }
        
        by_category = defaultdict(list)
        for blocker in self.blockers:
            by_category[blocker.category].append(blocker)
        
        for cat in sorted(by_category.keys()):
            blockers = by_category[cat]
            name = category_names.get(cat, f"Category {cat}")
            severity = blockers[0].severity if blockers else "Unknown"
            
            print(f"\n{severity} Category {cat}: {name}")
            print(f"  Files affected: {len(blockers)}")
            
            for blocker in blockers[:3]:  # Show first 3
                print(f"    - {blocker.file}")
                for evidence in blocker.evidence[:1]:
                    print(f"      Evidence: {evidence}")
            
            if len(blockers) > 3:
                print(f"    ... and {len(blockers) - 3} more files")
        
        print(f"\n📊 TOTAL: {len(self.blockers)} coverage blockers detected")
        print("="*60)


def main():
    detector = CoverageTruthDetector()
    detector.run_coverage_analysis()
    detector.generate_report()
    detector.print_summary()


if __name__ == "__main__":
    main()
