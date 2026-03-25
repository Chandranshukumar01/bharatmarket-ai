"""Dead code elimination analyzer."""

import ast
import os
from pathlib import Path
from typing import Dict, List, Set, Tuple
import logging

logger = logging.getLogger(__name__)


class DeadCodeAnalyzer:
    """Find potentially unused code in the project."""
    
    def __init__(self, project_root: str = "."):
        self.project_root = Path(project_root)
        self.defined: Dict[str, Set[str]] = {}
        self.used: Dict[str, Set[str]] = {}
    
    def scan_imports(self, file_path: Path) -> Set[str]:
        """Scan file for imports."""
        with open(file_path, "r", encoding="utf-8") as f:
            try:
                tree = ast.parse(f.read())
            except SyntaxError:
                return set()
        
        imports = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imports.add(alias.name)
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    imports.add(node.module)
        
        return imports
    
    def find_unused_imports(self, file_path: Path) -> List[str]:
        """Find unused imports in a file."""
        imports = self.scan_imports(file_path)
        
        with open(file_path, "r", encoding="utf-8") as f:
            content = f.read()
            try:
                tree = ast.parse(content)
            except SyntaxError:
                return []
        
        # Collect all names used in the file
        used_names = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
                used_names.add(node.id)
        
        # Check which imports are used
        unused = []
        for imp in imports:
            # Simple check - if import name appears in code
            base_name = imp.split(".")[-1]
            if base_name not in used_names:
                unused.append(imp)
        
        return unused
    
    def find_unused_functions(self, file_path: Path) -> List[str]:
        """Find potentially unused functions in a file."""
        with open(file_path, "r", encoding="utf-8") as f:
            content = f.read()
            try:
                tree = ast.parse(content)
            except SyntaxError:
                return []
        
        defined_funcs = {}
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if not node.name.startswith("_"):  # Skip private functions
                    defined_funcs[node.name] = node.lineno
        
        # Check usage
        used_funcs = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name):
                    used_funcs.add(node.func.id)
                elif isinstance(node.func, ast.Attribute):
                    used_funcs.add(node.func.attr)
        
        unused = [name for name in defined_funcs if name not in used_funcs]
        return unused
    
    def analyze_project(self) -> Dict:
        """Analyze entire project for dead code."""
        all_unused_imports = {}
        all_unused_funcs = {}
        
        for py_file in self.project_root.rglob("*.py"):
            if "__pycache__" in str(py_file) or ".venv" in str(py_file):
                continue
            
            unused_imports = self.find_unused_imports(py_file)
            if unused_imports:
                all_unused_imports[str(py_file)] = unused_imports
            
            unused_funcs = self.find_unused_functions(py_file)
            if unused_funcs:
                all_unused_funcs[str(py_file)] = unused_funcs
        
        return {
            "unused_imports": all_unused_imports,
            "potentially_unused_functions": all_unused_funcs,
            "summary": {
                "files_with_unused_imports": len(all_unused_imports),
                "files_with_unused_functions": len(all_unused_funcs),
                "total_unused_imports": sum(len(v) for v in all_unused_imports.values()),
                "total_potentially_unused_functions": sum(len(v) for v in all_unused_funcs.values())
            },
            "recommendations": [
                "Remove unused imports to improve startup time",
                "Review potentially unused functions before deleting",
                "Use automated tools like 'autoflake' or 'vulture'",
                "Add tests to verify code is actually used"
            ]
        }


def run_dead_code_analysis() -> Dict:
    """Run dead code analysis."""
    analyzer = DeadCodeAnalyzer()
    return analyzer.analyze_project()
