#!/usr/bin/env python3
"""
Mutation Testing Runner - Layer 7

Kills fake tests instantly by mutating code and verifying tests fail.
If tests pass after mutation, they're not actually testing anything.

CRITICAL: High coverage ≠ good tests. Mutation testing proves test quality.
"""

import ast
import json
import os
import subprocess
import tempfile
import shutil
from pathlib import Path
from typing import List, Dict, Tuple, Any, Optional
from dataclasses import dataclass
import random


@dataclass
class Mutation:
    file: str
    line_number: int
    mutation_type: str
    original_code: str
    mutated_code: str
    description: str
    survived: bool = False


class Mutator:
    """Applies various mutations to source code."""
    
    def __init__(self):
        self.mutation_types = [
            "replace_bool_true_false",
            "replace_comparison_operators", 
            "replace_arithmetic_operators",
            "remove_assertions",
            "replace_return_values",
            "negate_conditions",
            "replace_string_literals",
            "remove_method_calls"
        ]
    
    def apply_mutation(self, file_path: str, mutation_type: str) -> List[Mutation]:
        """Apply a specific mutation type to a file."""
        mutations = []
        
        try:
            with open(file_path, 'r') as f:
                content = f.read()
                lines = content.split('\n')
            
            tree = ast.parse(content)
            
            if mutation_type == "replace_bool_true_false":
                mutations.extend(self._mutate_booleans(lines, file_path))
            elif mutation_type == "replace_comparison_operators":
                mutations.extend(self._mutate_comparisons(lines, file_path))
            elif mutation_type == "replace_arithmetic_operators":
                mutations.extend(self._mutate_arithmetic(lines, file_path))
            elif mutation_type == "remove_assertions":
                mutations.extend(self._mutate_assertions(lines, file_path))
            elif mutation_type == "replace_return_values":
                mutations.extend(self._mutate_returns(lines, file_path))
            elif mutation_type == "negate_conditions":
                mutations.extend(self._mutate_conditions(lines, file_path))
            elif mutation_type == "replace_string_literals":
                mutations.extend(self._mutate_strings(lines, file_path))
            elif mutation_type == "remove_method_calls":
                mutations.extend(self._mutate_method_calls(lines, file_path))
                
        except Exception as e:
            print(f"Error mutating {file_path}: {e}")
            
        return mutations
    
    def _mutate_booleans(self, lines: List[str], file_path: str) -> List[Mutation]:
        """Replace True with False and vice versa."""
        mutations = []
        
        for i, line in enumerate(lines):
            original_line = line
            
            # Replace True with False
            if " True" in line or line.strip().startswith("True") or "(True)" in line:
                mutated_line = line.replace(" True", " False").replace("(True)", "(False)")
                if line.strip().startswith("True"):
                    mutated_line = "False" + line[4:]
                
                if mutated_line != original_line:
                    mutations.append(Mutation(
                        file=file_path,
                        line_number=i + 1,
                        mutation_type="replace_bool_true_false",
                        original_code=original_line,
                        mutated_code=mutated_line,
                        description="True → False"
                    ))
            
            # Replace False with True
            elif " False" in line or line.strip().startswith("False") or "(False)" in line:
                mutated_line = line.replace(" False", " True").replace("(False)", "(True)")
                if line.strip().startswith("False"):
                    mutated_line = "True" + line[5:]
                
                if mutated_line != original_line:
                    mutations.append(Mutation(
                        file=file_path,
                        line_number=i + 1,
                        mutation_type="replace_bool_true_false",
                        original_code=original_line,
                        mutated_code=mutated_line,
                        description="False → True"
                    ))
        
        return mutations
    
    def _mutate_comparisons(self, lines: List[str], file_path: str) -> List[Mutation]:
        """Replace comparison operators."""
        mutations = []
        replacements = {
            "==": "!=",
            "!=": "==",
            ">": "<",
            "<": ">",
            ">=": "<=",
            "<=": ">=",
            "in": "not in",
            "not in": "in"
        }
        
        for i, line in enumerate(lines):
            original_line = line
            
            for original, replacement in replacements.items():
                if f" {original} " in line:
                    mutated_line = line.replace(f" {original} ", f" {replacement} ")
                    
                    # Avoid mutating import statements or comments
                    if not line.strip().startswith("#") and "import" not in line:
                        mutations.append(Mutation(
                            file=file_path,
                            line_number=i + 1,
                            mutation_type="replace_comparison_operators",
                            original_code=original_line,
                            mutated_code=mutated_line,
                            description=f"{original} → {replacement}"
                        ))
                        break  # Only one mutation per line
        
        return mutations
    
    def _mutate_arithmetic(self, lines: List[str], file_path: str) -> List[Mutation]:
        """Replace arithmetic operators."""
        mutations = []
        replacements = {
            "+": "-",
            "-": "+",
            "*": "/",
            "/": "*",
            "//": "/",
            "%": "*"
        }
        
        for i, line in enumerate(lines):
            original_line = line
            
            for original, replacement in replacements.items():
                if f" {original} " in line or f"{original}=" in line:
                    mutated_line = line.replace(f" {original} ", f" {replacement} ")
                    
                    # Avoid mutating import statements or comments
                    if not line.strip().startswith("#") and "import" not in line:
                        mutations.append(Mutation(
                            file=file_path,
                            line_number=i + 1,
                            mutation_type="replace_arithmetic_operators",
                            original_code=original_line,
                            mutated_code=mutated_line,
                            description=f"{original} → {replacement}"
                        ))
                        break
        
        return mutations
    
    def _mutate_assertions(self, lines: List[str], file_path: str) -> List[Mutation]:
        """Remove or weaken assertions."""
        mutations = []
        
        for i, line in enumerate(lines):
            original_line = line
            
            if "assert " in line and not line.strip().startswith("#"):
                # Remove the assertion entirely
                mutated_line = line.replace("assert ", "# assert ")
                
                mutations.append(Mutation(
                    file=file_path,
                    line_number=i + 1,
                    mutation_type="remove_assertions",
                    original_code=original_line,
                    mutated_code=mutated_line,
                    description="assert → # assert"
                ))
        
        return mutations
    
    def _mutate_returns(self, lines: List[str], file_path: str) -> List[Mutation]:
        """Replace return values."""
        mutations = []
        
        for i, line in enumerate(lines):
            original_line = line
            
            if "return " in line and not line.strip().startswith("#"):
                # Replace return value with None
                mutated_line = line.replace("return ", "return None  # ")
                
                mutations.append(Mutation(
                    file=file_path,
                    line_number=i + 1,
                    mutation_type="replace_return_values",
                    original_code=original_line,
                    mutated_code=mutated_line,
                    description="return X → return None"
                ))
        
        return mutations
    
    def _mutate_conditions(self, lines: List[str], file_path: str) -> List[Mutation]:
        """Negate conditions."""
        mutations = []
        
        for i, line in enumerate(lines):
            original_line = line
            
            if "if " in line and not line.strip().startswith("#"):
                # Negate the condition
                if "if not " in line:
                    mutated_line = line.replace("if not ", "if ")
                else:
                    mutated_line = line.replace("if ", "if not ")
                
                mutations.append(Mutation(
                    file=file_path,
                    line_number=i + 1,
                    mutation_type="negate_conditions",
                    original_code=original_line,
                    mutated_code=mutated_line,
                    description="if → if not / if not → if"
                ))
        
        return mutations
    
    def _mutate_strings(self, lines: List[str], file_path: str) -> List[Mutation]:
        """Replace string literals."""
        mutations = []
        
        for i, line in enumerate(lines):
            original_line = line
            
            # Replace simple string literals
            if '"' in line and not line.strip().startswith("#"):
                # Only mutate simple strings, not format strings or complex ones
                if line.count('"') == 2 and '{' not in line:
                    mutated_line = line.replace('"', '"MUTATED_', 1).replace('"', '_MUTATED"', 1)
                    
                    if mutated_line != original_line:
                        mutations.append(Mutation(
                            file=file_path,
                            line_number=i + 1,
                            mutation_type="replace_string_literals",
                            original_code=original_line,
                            mutated_code=mutated_line,
                            description="string → MUTATED string"
                        ))
        
        return mutations
    
    def _mutate_method_calls(self, lines: List[str], file_path: str) -> List[Mutation]:
        """Remove method calls."""
        mutations = []
        
        for i, line in enumerate(lines):
            original_line = line
            
            # Look for method calls and remove them
            if ".(" in line and not line.strip().startswith("#"):
                # Simple heuristic: remove method calls
                parts = line.split(".(")
                if len(parts) >= 2:
                    # Find the method name and remove the call
                    mutated_line = line.replace(".(", ".NO_CALL(")
                    
                    mutations.append(Mutation(
                        file=file_path,
                        line_number=i + 1,
                        mutation_type="remove_method_calls",
                        original_code=original_line,
                        mutated_code=mutated_line,
                        description="method() → method.NO_CALL()"
                    ))
        
        return mutations


class MutationTestRunner:
    """Runs mutation testing on the codebase."""
    
    def __init__(self):
        self.mutator = Mutator()
        self.results: List[Mutation] = []
        self.temp_dir = None
        
    def create_backup(self, file_path: str) -> str:
        """Create a backup of the original file."""
        backup_path = f"{file_path}.mutation_backup"
        shutil.copy2(file_path, backup_path)
        return backup_path
    
    def restore_backup(self, file_path: str, backup_path: str):
        """Restore the original file from backup."""
        shutil.copy2(backup_path, file_path)
        os.remove(backup_path)
    
    def apply_mutation_to_file(self, mutation: Mutation):
        """Apply a single mutation to a file."""
        with open(mutation.file, 'r') as f:
            lines = f.readlines()
        
        # Apply mutation
        lines[mutation.line_number - 1] = mutation.mutated_code + '\n'
        
        with open(mutation.file, 'w') as f:
            f.writelines(lines)
    
    def run_tests_after_mutation(self, mutation: Mutation) -> bool:
        """Run tests after applying a mutation."""
        try:
            # Run pytest with specific test file if possible
            test_file = self._find_test_file_for_source(mutation.file)
            
            if test_file:
                result = subprocess.run([
                    "pytest", test_file, "-v", "--tb=no", "-q"
                ], capture_output=True, text=True, timeout=60)
            else:
                # Run all tests if we can't find specific test
                result = subprocess.run([
                    "pytest", "--tb=no", "-q"
                ], capture_output=True, text=True, timeout=120)
            
            # If tests pass, mutation survived (bad!)
            survived = result.returncode == 0
            mutation.survived = survived
            
            return survived
            
        except subprocess.TimeoutExpired:
            print(f"Tests timed out for mutation {mutation.file}:{mutation.line_number}")
            return True  # Assume survived
        except Exception as e:
            print(f"Error running tests for mutation: {e}")
            return True  # Assume survived
    
    def _find_test_file_for_source(self, source_file: str) -> Optional[str]:
        """Find the corresponding test file for a source file."""
        # Convert source path to test path
        if "apps/backend/" in source_file:
            relative_path = source_file.replace("apps/backend/", "")
            test_path = f"tests/unit/{relative_path}"
            
            # Look for test file with same name
            test_file = test_path.replace(".py", "_test.py")
            if os.path.exists(test_file):
                return test_file
            
            # Look for test file in test directory
            test_file = f"tests/unit/{relative_path.replace('/', '_')}"
            if os.path.exists(test_file):
                return test_file
        
        return None
    
    def run_mutation_testing(self, target_files: List[str] = None, max_mutations: int = 50) -> Dict[str, Any]:
        """Run comprehensive mutation testing."""
        print("🧬 Starting mutation testing...")
        
        if target_files is None:
            # Find Python files in apps/backend
            target_files = []
            for root, dirs, files in os.walk("apps/backend"):
                for file in files:
                    if file.endswith(".py") and not file.startswith("__"):
                        target_files.append(os.path.join(root, file))
        
        # Limit number of files for performance
        target_files = random.sample(target_files, min(len(target_files), 10))
        
        total_mutations = 0
        survived_mutations = 0
        killed_mutations = 0
        
        for file_path in target_files:
            print(f"\n🔍 Mutating: {file_path}")
            
            # Create backup
            backup_path = self.create_backup(file_path)
            
            try:
                # Apply different mutation types
                for mutation_type in self.mutator.mutation_types:
                    mutations = self.mutator.apply_mutation(file_path, mutation_type)
                    
                    for mutation in mutations[:5]:  # Limit mutations per file
                        if total_mutations >= max_mutations:
                            break
                        
                        print(f"  🧬 Applying: {mutation.description} (line {mutation.line_number})")
                        
                        # Apply mutation
                        self.apply_mutation_to_file(mutation)
                        
                        # Run tests
                        survived = self.run_tests_after_mutation(mutation)
                        
                        if survived:
                            print(f"    ❌ SURVIVED (bad!)")
                            survived_mutations += 1
                        else:
                            print(f"    ✅ KILLED (good!)")
                            killed_mutations += 1
                        
                        self.results.append(mutation)
                        total_mutations += 1
                        
                        # Restore original
                        self.restore_backup(file_path, backup_path)
                    
                    if total_mutations >= max_mutations:
                        break
                
            except Exception as e:
                print(f"Error processing {file_path}: {e}")
            finally:
                # Ensure backup is cleaned up
                if os.path.exists(backup_path):
                    self.restore_backup(file_path, backup_path)
            
            if total_mutations >= max_mutations:
                break
        
        # Calculate mutation score
        mutation_score = (killed_mutations / total_mutations * 100) if total_mutations > 0 else 0
        
        # Generate report
        report = {
            "timestamp": "2026-04-23T07:57:00Z",
            "analysis_type": "Mutation Testing",
            "summary": {
                "total_mutations": total_mutations,
                "survived_mutations": survived_mutations,
                "killed_mutations": killed_mutations,
                "mutation_score": round(mutation_score, 2),
                "files_tested": len(target_files)
            },
            "survived_mutations": [
                {
                    "file": m.file,
                    "line_number": m.line_number,
                    "mutation_type": m.mutation_type,
                    "description": m.description,
                    "original_code": m.original_code.strip(),
                    "mutated_code": m.mutated_code.strip()
                }
                for m in self.results if m.survived
            ]
        }
        
        # Save report
        with open("mutation_testing_report.json", "w") as f:
            json.dump(report, f, indent=2)
        
        print(f"\n🧬 Mutation testing complete!")
        print(f"📊 Mutation Score: {mutation_score:.2f}%")
        print(f"🔪 Killed: {killed_mutations}")
        print(f"❌ Survived: {survived_mutations}")
        
        return report
    
    def print_summary(self):
        """Print human-readable summary."""
        print("\n" + "="*60)
        print("🧬 MUTATION TESTING SUMMARY")
        print("="*60)
        
        if not self.results:
            print("✅ No mutations survived - excellent test quality!")
            return
        
        survived = [m for m in self.results if m.survived]
        
        if survived:
            print(f"\n❌ {len(survived)} MUTATIONS SURVIVED (bad tests):")
            
            # Group by file
            by_file = {}
            for mutation in survived:
                if mutation.file not in by_file:
                    by_file[mutation.file] = []
                by_file[mutation.file].append(mutation)
            
            for file_path, mutations in by_file.items():
                print(f"\n  📄 {file_path}:")
                for mutation in mutations[:5]:  # Show first 5
                    print(f"     Line {mutation.line_number}: {mutation.description}")
                    print(f"     Original: {mutation.original_code.strip()[:50]}...")
                    print(f"     Mutated:  {mutation.mutated_code.strip()[:50]}...")
                    print()
                
                if len(mutations) > 5:
                    print(f"     ... and {len(mutations) - 5} more")
        
        # Show recommendations
        print("\n🔧 RECOMMENDATIONS:")
        if survived:
            print("  ❌ Tests are NOT catching these mutations:")
            print("     - Add assertions that would fail with mutated code")
            print("     - Test edge cases and boundary conditions")
            print("     - Verify return values and side effects")
            print("     - Add more specific test assertions")
        else:
            print("  ✅ Excellent test quality! All mutations were killed.")
        
        print(f"\n📊 TOTAL: {len(survived)} mutations survived")
        print("="*60)


def main():
    runner = MutationTestRunner()
    runner.run_mutation_testing(max_mutations=30)
    runner.print_summary()


if __name__ == "__main__":
    main()
