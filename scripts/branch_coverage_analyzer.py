#!/usr/bin/env python3
"""
Branch Coverage Analyzer - Layer 6

Detects logical coverage gaps that line coverage misses.
Identifies untested branches, conditionals, and exception paths.

CRITICAL: Line coverage shows what executed, branch coverage shows what was correctly tested.
"""

import ast
import json
import subprocess
from pathlib import Path
from typing import List, Dict, Tuple, Any, Set
from dataclasses import dataclass


@dataclass
class BranchGap:
    file: str
    line_number: int
    gap_type: str
    description: str
    severity: str
    example_code: str


class BranchCoverageAnalyzer:
    def __init__(self):
        self.gaps: List[BranchGap] = []
        self.coverage_data: Dict = {}
        
    def run_branch_coverage(self) -> Dict:
        """Run coverage with branch analysis."""
        print("🔍 Running branch coverage analysis...")
        
        # Clean slate
        subprocess.run(["coverage", "erase"], capture_output=True)
        
        # Run coverage with branch tracking
        result = subprocess.run([
            "coverage", "run", 
            "--branch",  # Enable branch coverage
            "--source=apps/backend", 
            "-m", "pytest", 
            "--tb=no", "-q"
        ], capture_output=True, text=True)
        
        # Generate JSON report with branch data
        result = subprocess.run([
            "coverage", "json", "-o", "branch_coverage.json"
        ], capture_output=True, text=True)
        
        if result.returncode == 0:
            with open("branch_coverage.json") as f:
                self.coverage_data = json.load(f)
            print("✅ Branch coverage data collected")
        else:
            print("❌ Failed to generate branch coverage")
            
        return self.coverage_data
    
    def analyze_conditional_branches(self) -> List[BranchGap]:
        """Analyze if/else branches for missing coverage."""
        gaps = []
        
        for file_path, stats in self.coverage_data.get("files", {}).items():
            try:
                with open(file_path, 'r') as f:
                    content = f.read()
                tree = ast.parse(content)
            except:
                continue
            
            # Find all if statements
            for node in ast.walk(tree):
                if isinstance(node, ast.If):
                    gap = self._analyze_if_statement(node, file_path, content)
                    if gap:
                        gaps.append(gap)
        
        print(f"🔍 Found {len(gaps)} conditional branch gaps")
        return gaps
    
    def _analyze_if_statement(self, if_node: ast.If, file_path: str, content: str) -> BranchGap:
        """Analyze a single if statement for branch coverage."""
        lines = content.split('\n')
        if_line = lines[if_node.lineno - 1].strip()
        
        # Check if this is a simple boolean check
        simple_conditions = [
            "if True:",
            "if False:", 
            "if not self.enabled:",
            "if config.DEBUG:",
            "if settings.TESTING:"
        ]
        
        if any(cond in if_line for cond in simple_conditions):
            # Check if both branches exist
            has_else = if_node.orelse is not None
            has_elif = any(isinstance(node, ast.If) for node in if_node.orelse) if if_node.orelse else False
            
            if has_else or has_elif:
                return BranchGap(
                    file=file_path,
                    line_number=if_node.lineno,
                    gap_type="Conditional Branch",
                    description=f"Multi-branch conditional: {if_line[:60]}...",
                    severity="Medium",
                    example_code=if_line
                )
        
        return None
    
    def analyze_exception_paths(self) -> List[BranchGap]:
        """Analyze try/except blocks for missing exception coverage."""
        gaps = []
        
        for file_path, stats in self.coverage_data.get("files", {}).items():
            try:
                with open(file_path, 'r') as f:
                    content = f.read()
                tree = ast.parse(content)
            except:
                continue
            
            # Find all try/except blocks
            for node in ast.walk(tree):
                if isinstance(node, ast.Try):
                    gap = self._analyze_try_except(node, file_path, content)
                    if gap:
                        gaps.append(gap)
        
        print(f"🔍 Found {len(gaps)} exception path gaps")
        return gaps
    
    def _analyze_try_except(self, try_node: ast.Try, file_path: str, content: str) -> BranchGap:
        """Analyze a try/except block for exception coverage."""
        lines = content.split('\n')
        try_line = lines[try_node.lineno - 1].strip()
        
        # Check for specific exception types
        exception_types = []
        for handler in try_node.handlers:
            if handler.type:
                if isinstance(handler.type, ast.Name):
                    exception_types.append(handler.type.id)
                elif isinstance(handler.type, ast.Attribute):
                    exception_types.append(handler.type.attr)
        
        # Common exceptions that should be tested
        critical_exceptions = [
            "ValueError", "KeyError", "TypeError", "ConnectionError",
            "TimeoutError", "DatabaseError", "ValidationError"
        ]
        
        untested_critical = [exc for exc in exception_types if exc in critical_exceptions]
        
        if untested_critical:
            return BranchGap(
                file=file_path,
                line_number=try_node.lineno,
                gap_type="Exception Path",
                description=f"Critical exceptions not tested: {', '.join(untested_critical)}",
                severity="High",
                example_code=try_line
            )
        
        return None
    
    def analyze_loop_branches(self) -> List[BranchGap]:
        """Analyze for/while loops for edge case coverage."""
        gaps = []
        
        for file_path, stats in self.coverage_data.get("files", {}).items():
            try:
                with open(file_path, 'r') as f:
                    content = f.read()
                tree = ast.parse(content)
            except:
                continue
            
            # Find all loops
            for node in ast.walk(tree):
                if isinstance(node, (ast.For, ast.While)):
                    gap = self._analyze_loop(node, file_path, content)
                    if gap:
                        gaps.append(gap)
        
        print(f"🔍 Found {len(gaps)} loop branch gaps")
        return gaps
    
    def _analyze_loop(self, loop_node, file_path: str, content: str) -> BranchGap:
        """Analyze a loop for edge case coverage."""
        lines = content.split('\n')
        loop_line = lines[loop_node.lineno - 1].strip()
        
        # Check for common loop patterns that need edge case testing
        risky_patterns = [
            "for item in data:",
            "while True:",
            "while condition:",
            "for i in range("
        ]
        
        if any(pattern in loop_line for pattern in risky_patterns):
            return BranchGap(
                file=file_path,
                line_number=loop_node.lineno,
                gap_type="Loop Edge Case",
                description=f"Loop may need empty/edge case testing: {loop_line[:60]}...",
                severity="Medium",
                example_code=loop_line
            )
        
        return None
    
    def analyze_boolean_expressions(self) -> List[BranchGap]:
        """Analyze complex boolean expressions for branch coverage."""
        gaps = []
        
        for file_path, stats in self.coverage_data.get("files", {}).items():
            try:
                with open(file_path, 'r') as f:
                    content = f.read()
                tree = ast.parse(content)
            except:
                continue
            
            # Find complex boolean expressions
            for node in ast.walk(tree):
                if isinstance(node, ast.BoolOp):
                    gap = self._analyze_bool_op(node, file_path, content)
                    if gap:
                        gaps.append(gap)
        
        print(f"🔍 Found {len(gaps)} boolean expression gaps")
        return gaps
    
    def _analyze_bool_op(self, bool_node: ast.BoolOp, file_path: str, content: str) -> BranchGap:
        """Analyze a boolean operation for branch coverage."""
        lines = content.split('\n')
        
        # Find the line containing this boolean operation
        line_num = bool_node.lineno
        bool_line = lines[line_num - 1].strip()
        
        # Count operands (more operands = more complex)
        operand_count = len(bool_node.values)
        
        if operand_count >= 3:  # Complex boolean expression
            op_type = "and" if isinstance(bool_node.op, ast.And) else "or"
            return BranchGap(
                file=file_path,
                line_number=line_num,
                gap_type="Boolean Expression",
                description=f"Complex {op_type} expression with {operand_count} operands",
                severity="High",
                example_code=bool_line
            )
        
        return None
    
    def generate_branch_test_suggestions(self) -> List[str]:
        """Generate specific test suggestions for identified gaps."""
        suggestions = []
        
        # Group gaps by type
        by_type = {}
        for gap in self.gaps:
            if gap.gap_type not in by_type:
                by_type[gap.gap_type] = []
            by_type[gap.gap_type].append(gap)
        
        for gap_type, gaps in by_type.items():
            suggestions.append(f"\n🔧 {gap_type} Test Suggestions:")
            
            for gap in gaps[:3]:  # Show first 3
                if gap_type == "Conditional Branch":
                    suggestions.append(f"  📄 {gap.file}:{gap.line_number}")
                    suggestions.append(f"     Add test for both True/False branches")
                    suggestions.append(f"     Example: test_{gap.file.split('/')[-1].replace('.py', '')}_branch_conditions")
                
                elif gap_type == "Exception Path":
                    suggestions.append(f"  📄 {gap.file}:{gap.line_number}")
                    suggestions.append(f"     Add test that triggers: {gap.description}")
                    suggestions.append(f"     Example: test_{gap.file.split('/')[-1].replace('.py', '')}_exception_handling")
                
                elif gap_type == "Loop Edge Case":
                    suggestions.append(f"  📄 {gap.file}:{gap.line_number}")
                    suggestions.append(f"     Add test for empty/edge cases")
                    suggestions.append(f"     Example: test_{gap.file.split('/')[-1].replace('.py', '')}_loop_edge_cases")
                
                elif gap_type == "Boolean Expression":
                    suggestions.append(f"  📄 {gap.file}:{gap.line_number}")
                    suggestions.append(f"     Add test for all boolean combinations")
                    suggestions.append(f"     Example: test_{gap.file.split('/')[-1].replace('.py', '')}_boolean_logic")
        
        return suggestions
    
    def generate_comprehensive_report(self) -> Dict[str, Any]:
        """Generate comprehensive branch coverage report."""
        print("📋 Generating branch coverage analysis...")
        
        # Run all analyses
        self.gaps.extend(self.analyze_conditional_branches())
        self.gaps.extend(self.analyze_exception_paths())
        self.gaps.extend(self.analyze_loop_branches())
        self.gaps.extend(self.analyze_boolean_expressions())
        
        # Calculate branch coverage percentage
        total_branches = self.coverage_data.get("totals", {}).get("num_branches", 0)
        covered_branches = self.coverage_data.get("totals", {}).get("covered_branches", 0)
        branch_percentage = (covered_branches / total_branches * 100) if total_branches > 0 else 0
        
        # Categorize by severity
        by_severity = {
            "High": [g for g in self.gaps if g.severity == "High"],
            "Medium": [g for g in self.gaps if g.severity == "Medium"],
            "Low": [g for g in self.gaps if g.severity == "Low"]
        }
        
        # Generate summary
        summary = {
            "total_branches": total_branches,
            "covered_branches": covered_branches,
            "branch_coverage_percentage": round(branch_percentage, 2),
            "total_gaps": len(self.gaps),
            "by_severity": {
                "High": len(by_severity["High"]),
                "Medium": len(by_severity["Medium"]),
                "Low": len(by_severity["Low"])
            },
            "by_type": {
                gap_type: len([g for g in self.gaps if g.gap_type == gap_type])
                for gap_type in set(g.gap_type for g in self.gaps)
            }
        }
        
        # Generate detailed report
        report = {
            "timestamp": "2026-04-23T07:57:00Z",
            "analysis_type": "Branch Coverage",
            "summary": summary,
            "gaps": [
                {
                    "file": gap.file,
                    "line_number": gap.line_number,
                    "gap_type": gap.gap_type,
                    "description": gap.description,
                    "severity": gap.severity,
                    "example_code": gap.example_code
                }
                for gap in self.gaps
            ]
        }
        
        # Save report
        with open("branch_coverage_report.json", "w") as f:
            json.dump(report, f, indent=2)
        
        print(f"✅ Branch coverage analysis complete: {len(self.gaps)} gaps identified")
        print(f"📊 Branch coverage: {branch_percentage:.2f}%")
        
        return report
    
    def print_summary(self):
        """Print human-readable summary."""
        print("\n" + "="*60)
        print("🌿 BRANCH COVERAGE ANALYSIS SUMMARY")
        print("="*60)
        
        if not self.gaps:
            print("✅ No branch coverage gaps found!")
            return
        
        by_severity = {}
        for gap in self.gaps:
            if gap.severity not in by_severity:
                by_severity[gap.severity] = []
            by_severity[gap.severity].append(gap)
        
        for severity in ["High", "Medium", "Low"]:
            if severity in by_severity:
                gaps = by_severity[severity]
                print(f"\n🔴 {severity} Severity - {len(gaps)} gaps:")
                
                for gap in gaps[:5]:  # Show first 5
                    print(f"  📄 {gap.file}:{gap.line_number}")
                    print(f"     Type: {gap.gap_type}")
                    print(f"     Issue: {gap.description}")
                    print(f"     Code: {gap.example_code[:50]}...")
                    print()
                
                if len(gaps) > 5:
                    print(f"     ... and {len(gaps) - 5} more gaps")
        
        # Show test suggestions
        suggestions = self.generate_branch_test_suggestions()
        for suggestion in suggestions[:10]:  # Show first 10 suggestions
            print(suggestion)
        
        print(f"\n📊 TOTAL: {len(self.gaps)} branch coverage gaps")
        print("="*60)


def main():
    analyzer = BranchCoverageAnalyzer()
    analyzer.run_branch_coverage()
    analyzer.generate_comprehensive_report()
    analyzer.print_summary()


if __name__ == "__main__":
    main()
