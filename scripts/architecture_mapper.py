"""Architecture dependency mapper for BharatMarket AI."""

from typing import Dict, List, Set, Optional
from dataclasses import dataclass, field
from pathlib import Path
import ast
import os


@dataclass
class ComponentInfo:
    """Information about a software component."""
    name: str
    path: str
    type: str  # service, model, route, util, etc.
    dependencies: Set[str] = field(default_factory=set)
    dependents: Set[str] = field(default_factory=set)
    imports: List[str] = field(default_factory=list)
    exports: List[str] = field(default_factory=list)


class ArchitectureMapper:
    """Map project architecture and dependencies."""
    
    def __init__(self, project_root: str):
        self.project_root = Path(project_root)
        self.components: Dict[str, ComponentInfo] = {}
        self.dependency_graph: Dict[str, Set[str]] = {}
    
    def scan_backend(self) -> Dict[str, ComponentInfo]:
        """Scan backend Python code for components."""
        backend_path = self.project_root / "backend"
        
        for py_file in backend_path.rglob("*.py"):
            if "__pycache__" in str(py_file):
                continue
                
            relative_path = py_file.relative_to(self.project_root)
            module_name = str(relative_path).replace("/", ".").replace("\\", ".")[:-3]
            
            try:
                with open(py_file, "r", encoding="utf-8") as f:
                    content = f.read()
                
                # Parse imports
                tree = ast.parse(content)
                imports = []
                
                for node in ast.walk(tree):
                    if isinstance(node, ast.Import):
                        for alias in node.names:
                            imports.append(alias.name)
                    elif isinstance(node, ast.ImportFrom):
                        module = node.module or ""
                        imports.append(module)
                
                # Determine component type
                component_type = self._determine_type(py_file)
                
                component = ComponentInfo(
                    name=module_name,
                    path=str(relative_path),
                    type=component_type,
                    imports=imports
                )
                
                self.components[module_name] = component
                
            except SyntaxError:
                continue
        
        return self.components
    
    def _determine_type(self, file_path: Path) -> str:
        """Determine component type from file path."""
        path_str = str(file_path).lower()
        
        if "test" in path_str:
            return "test"
        elif "route" in path_str or "api" in path_str:
            return "route"
        elif "service" in path_str:
            return "service"
        elif "model" in path_str:
            return "model"
        elif "middleware" in path_str:
            return "middleware"
        elif "config" in path_str:
            return "config"
        else:
            return "util"
    
    def build_dependency_graph(self) -> Dict[str, Set[str]]:
        """Build dependency graph from components."""
        for name, component in self.components.items():
            deps = set()
            
            for imp in component.imports:
                # Check if import is from our project
                if "backend" in imp or "config" in imp:
                    # Find matching component
                    for comp_name in self.components:
                        if comp_name in imp or imp in comp_name:
                            deps.add(comp_name)
                            # Add reverse dependency
                            if comp_name in self.components:
                                self.components[comp_name].dependents.add(name)
            
            component.dependencies = deps
            self.dependency_graph[name] = deps
        
        return self.dependency_graph
    
    def find_circular_dependencies(self) -> List[List[str]]:
        """Find circular dependencies in the graph."""
        cycles = []
        visited = set()
        rec_stack = set()
        
        def dfs(node: str, path: List[str]):
            visited.add(node)
            rec_stack.add(node)
            path.append(node)
            
            for neighbor in self.dependency_graph.get(node, set()):
                if neighbor not in visited:
                    dfs(neighbor, path)
                elif neighbor in rec_stack:
                    # Found cycle
                    cycle_start = path.index(neighbor)
                    cycle = path[cycle_start:] + [neighbor]
                    cycles.append(cycle)
            
            path.pop()
            rec_stack.remove(node)
        
        for node in self.dependency_graph:
            if node not in visited:
                dfs(node, [])
        
        return cycles
    
    def find_orphaned_components(self) -> List[str]:
        """Find components with no dependents (potentially orphaned)."""
        orphaned = []
        for name, component in self.components.items():
            if len(component.dependents) == 0 and component.type != "route":
                orphaned.append(name)
        return orphaned
    
    def generate_report(self) -> Dict:
        """Generate architecture audit report."""
        self.scan_backend()
        self.build_dependency_graph()
        
        cycles = self.find_circular_dependencies()
        orphaned = self.find_orphaned_components()
        
        # Count by type
        type_counts = {}
        for comp in self.components.values():
            type_counts[comp.type] = type_counts.get(comp.type, 0) + 1
        
        return {
            "total_components": len(self.components),
            "by_type": type_counts,
            "circular_dependencies": cycles,
            "orphaned_components": orphaned[:20],  # Limit to 20
            "high_dependency_components": self._find_high_dependency_components(),
        }
    
    def _find_high_dependency_components(self, threshold: int = 10) -> List[Dict]:
        """Find components with many dependents (high impact)."""
        high_impact = []
        for name, component in self.components.items():
            if len(component.dependents) >= threshold:
                high_impact.append({
                    "name": name,
                    "dependents_count": len(component.dependents),
                    "type": component.type
                })
        
        return sorted(high_impact, key=lambda x: x["dependents_count"], reverse=True)


def generate_architecture_report(project_root: str = ".") -> Dict:
    """Generate comprehensive architecture report."""
    mapper = ArchitectureMapper(project_root)
    return mapper.generate_report()
