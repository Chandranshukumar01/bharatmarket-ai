"""Code complexity analyzer for BharatMarket AI."""

import ast
import os
from typing import Dict, List, Tuple
from pathlib import Path
from dataclasses import dataclass
import logging

logger = logging.getLogger(__name__)


@dataclass
class ComplexityMetrics:
    """Code complexity metrics for a file."""
    file_path: str
    lines_of_code: int
    cyclomatic_complexity: int
    cognitive_complexity: int
    function_count: int
    max_function_length: int


class ComplexityAnalyzer:
    """Analyze code complexity."""
    
    THRESHOLDS = {
        "cyclomatic": {
            "low": 10,
            "medium": 20,
            "high": 30
        },
        "function_length": {
            "short": 50,
            "medium": 100,
            "long": 150
        }
    }
    
    def __init__(self, project_root: str = "."):
        self.project_root = Path(project_root)
        self.results: List[ComplexityMetrics] = []
    
    def analyze_file(self, file_path: Path) -> ComplexityMetrics:
        """Analyze a single Python file."""
        with open(file_path, "r", encoding="utf-8") as f:
            content = f.read()
            lines = content.split("\n")
        
        try:
            tree = ast.parse(content)
        except SyntaxError:
            return ComplexityMetrics(
                file_path=str(file_path),
                lines_of_code=len(lines),
                cyclomatic_complexity=0,
                cognitive_complexity=0,
                function_count=0,
                max_function_length=0
            )
        
        # Calculate metrics
        loc = len([line for line in lines if line.strip() and not line.strip().startswith("#")])
        
        functions = [node for node in ast.walk(tree) if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))]
        function_count = len(functions)
        
        max_func_length = 0
        total_complexity = 1  # Base complexity
        
        for func in functions:
            func_lines = func.end_lineno - func.lineno if func.end_lineno else 0
            max_func_length = max(max_func_length, func_lines)
            
            # Calculate cyclomatic complexity
            total_complexity += self._count_decision_points(func)
        
        return ComplexityMetrics(
            file_path=str(file_path.relative_to(self.project_root)),
            lines_of_code=loc,
            cyclomatic_complexity=total_complexity,
            cognitive_complexity=total_complexity,  # Simplified
            function_count=function_count,
            max_function_length=max_func_length
        )
    
    def _count_decision_points(self, node: ast.AST) -> int:
        """Count decision points in a function."""
        count = 0
        for child in ast.walk(node):
            if isinstance(child, (ast.If, ast.While, ast.For, ast.ExceptHandler)):
                count += 1
            elif isinstance(child, ast.BoolOp):
                count += len(child.values) - 1
        return count
    
    def analyze_project(self) -> List[ComplexityMetrics]:
        """Analyze all Python files in project."""
        for py_file in self.project_root.rglob("*.py"):
            if "__pycache__" in str(py_file) or ".venv" in str(py_file):
                continue
            
            metrics = self.analyze_file(py_file)
            self.results.append(metrics)
        
        return self.results
    
    def generate_report(self) -> Dict:
        """Generate complexity report."""
        self.analyze_project()
        
        if not self.results:
            return {"error": "No Python files found"}
        
        # Find high complexity files
        high_complexity = [
            r for r in self.results
            if r.cyclomatic_complexity > self.THRESHOLDS["cyclomatic"]["medium"]
        ]
        
        long_functions = [
            r for r in self.results
            if r.max_function_length > self.THRESHOLDS["function_length"]["long"]
        ]
        
        total_loc = sum(r.lines_of_code for r in self.results)
        avg_complexity = sum(r.cyclomatic_complexity for r in self.results) / len(self.results)
        
        return {
            "summary": {
                "total_files": len(self.results),
                "total_lines_of_code": total_loc,
                "average_complexity": round(avg_complexity, 2)
            },
            "high_complexity_files": [
                {
                    "file": r.file_path,
                    "complexity": r.cyclomatic_complexity,
                    "functions": r.function_count
                }
                for r in sorted(high_complexity, key=lambda x: x.cyclomatic_complexity, reverse=True)[:10]
            ],
            "long_functions": [
                {
                    "file": r.file_path,
                    "max_length": r.max_function_length
                }
                for r in sorted(long_functions, key=lambda x: x.max_function_length, reverse=True)[:10]
            ],
            "recommendations": self._generate_recommendations(high_complexity, long_functions)
        }
    
    def _generate_recommendations(self, high_complexity: List[ComplexityMetrics], 
                                   long_functions: List[ComplexityMetrics]) -> List[str]:
        """Generate refactoring recommendations."""
        recs = []
        
        if high_complexity:
            recs.append(f"Refactor {len(high_complexity)} files with high cyclomatic complexity")
        
        if long_functions:
            recs.append(f"Split {len(long_functions)} files with excessively long functions")
        
        recs.append("Consider extracting complex logic into separate functions")
        recs.append("Add type hints to improve code clarity")
        
        return recs


def run_complexity_analysis() -> Dict:
    """Run complexity analysis on project."""
    analyzer = ComplexityAnalyzer()
    return analyzer.generate_report()
