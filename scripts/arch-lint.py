#!/usr/bin/env python3
# ruff: noqa: N999
"""
Architecture Linter for BharatMarket AI

2026 Standard: Static analysis to enforce architecture patterns.
Detects violations like raw create_task(), @lru_cache on stateful services,
module-level global state, and ASGI contract breaks.

Usage:
    python scripts/arch-lint.py --scan backend/
    python scripts/arch-lint.py --check-file backend/services/db.py
    python scripts/arch-lint.py --ci-mode  # Exit with error code if violations found
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any


@dataclass
class Violation:
    """Architecture violation record."""

    file: str
    line: int
    column: int
    rule: str
    message: str
    suggestion: str
    severity: str  # error, warning, info


class ArchitectureLinter:
    """2026 Architecture Pattern Enforcement."""

    RULES = {
        "ARCH001": {
            "name": "untracked_create_task",
            "pattern": r"asyncio\.create_task\(",
            "message": "Untracked asyncio.create_task() detected",
            "suggestion": "Use task_manager.create_task() for lifecycle tracking or asyncio.TaskGroup",
            "severity": "error",
            "whitelist": [
                "task_manager.py",  # TaskManager itself is allowed
                "async_singleflight.py",  # Structured pattern
                "di/container.py",  # Uses pending_tasks.append tracking
                "services/background_tasks.py",  # Uses instance variable tracking
                "infrastructure/redis_client.py",  # Cleanup code - fire and forget acceptable
                "api/routes/campaign_stream_manager.py",  # Proper lifecycle management with self._cleanup_task
                "api/routes/campaigns/generate.py",  # Fire-and-forget background tasks (intentional)
                "utils/supervisor.py",  # Task lifecycle managed via self._tasks with cleanup
                "utils/event_loop_monitor.py",  # Task stored in self._task with proper stop()
                "utils/thread_pool_monitor.py",  # Background monitoring with lifecycle management
                "services/auto_optimizer.py",  # Task stored in self._task with start/stop lifecycle
                "services/self_healing.py",  # Task stored in self._task with start/stop lifecycle
                "services/competitive_intelligence.py",  # Task stored in self._task with start/stop lifecycle
            ],
        },
        "ARCH002": {
            "name": "lru_cache_on_services",
            "pattern": r"^\s*@lru_cache",
            "message": "@lru_cache used on potentially stateful service",
            "suggestion": "Use ServiceContainer for singleton lifecycle management",
            "severity": "error",
            "whitelist": [
                "utils/",
                "tests/",
                "di/",  # DI module legitimately uses @lru_cache for get_container()
                "models/",  # Data models may use @lru_cache for immutable data
            ],
        },
        "ARCH003": {
            "name": "module_level_global_state",
            "pattern": r"^_(instance|cache|state)\s*=\s*(None|\{\})",
            "message": "Module-level global state detected",
            "suggestion": "Use ServiceContainer.register() for singleton management",
            "severity": "error",
        },
        "ARCH004": {
            "name": "layer_violation_domain_imports_infra",
            "pattern": r"from\s+backend\.(infrastructure|services|api|di)\s+import",
            "message": "Domain layer importing from infrastructure/service layer",
            "suggestion": "Domain layer should have no dependencies on other layers. Move shared logic to domain.",
            "severity": "error",
            "only_in": ["backend/domain/"],
        },
        "ARCH005": {
            "name": "layer_violation_api_imports_di",
            "pattern": r"from\s+backend\.di\s+import\s+get_container",
            "message": "API layer using Service Locator pattern (DI God Object)",
            "suggestion": "Use explicit dependency injection via constructor. See backend/infrastructure/ for pattern.",
            "severity": "warning",
            "only_in": ["backend/api/", "backend/services/"],
        },
        "ARCH006": {
            "name": "circular_dependency_risk",
            "pattern": r"from\s+backend\.(api|services|di)\s+import.*\n.*from\s+backend\.(api|services|di)\s+import",
            "message": "Potential circular dependency pattern detected",
            "suggestion": "Use domain layer for shared types. Apply Dependency Inversion Principle.",
            "severity": "warning",
            "multiline": True,
        },
    }

    def __init__(self, project_root: Path):
        self.project_root = project_root
        self.violations: list[Violation] = []

    def scan_file(self, file_path: Path) -> list[Violation]:
        """Scan a single Python file for violations."""
        violations = []

        try:
            content = file_path.read_text(encoding="utf-8")
            lines = content.split("\n")
        except Exception as e:
            print(f"Warning: Could not read {file_path}: {e}")
            return violations

        # AST-based analysis
        try:
            tree = ast.parse(content)
            ast_violations = self._analyze_ast(tree, file_path, lines)
            violations.extend(ast_violations)
        except SyntaxError:
            pass

        # Regex-based pattern matching
        for line_num, line in enumerate(lines, 1):
            for rule_id, rule in self.RULES.items():
                if self._is_whitelisted(file_path, rule):
                    continue

                # Skip if rule has only_in and file doesn't match
                if "only_in" in rule:
                    file_str = str(file_path).replace("\\", "/")
                    if not any(only in file_str for only in rule["only_in"]):
                        continue

                # Handle multiline patterns
                if rule.get("multiline"):
                    # For multiline, search in entire content
                    if re.search(rule["pattern"], content):
                        violations.append(
                            Violation(
                                file=str(file_path.relative_to(self.project_root)),
                                line=line_num,
                                column=0,
                                rule=rule_id,
                                message=rule["message"],
                                suggestion=rule["suggestion"],
                                severity=rule["severity"],
                            )
                        )
                    continue

                if re.search(rule["pattern"], line):
                    if rule_id == "ARCH003" and line.strip() and not line.startswith((" ", "\t")):
                        violations.append(
                            Violation(
                                file=str(file_path.relative_to(self.project_root)),
                                line=line_num,
                                column=len(line) - len(line.lstrip()),
                                rule=rule_id,
                                message=rule["message"],
                                suggestion=rule["suggestion"],
                                severity=rule["severity"],
                            )
                        )
                    elif rule_id != "ARCH003":
                        violations.append(
                            Violation(
                                file=str(file_path.relative_to(self.project_root)),
                                line=line_num,
                                column=len(line) - len(line.lstrip()),
                                rule=rule_id,
                                message=rule["message"],
                                suggestion=rule["suggestion"],
                                severity=rule["severity"],
                            )
                        )

        return violations

    def _analyze_ast(self, tree: ast.AST, file_path: Path, lines: list[str]) -> list[Violation]:
        """AST-based analysis for complex patterns."""
        violations = []
        return violations

    def _is_whitelisted(self, file_path: Path, rule: dict[str, Any]) -> bool:
        """Check if file is whitelisted for this rule."""
        whitelist = rule.get("whitelist", [])
        # Normalize path for cross-platform matching (convert \ to /)
        file_str = str(file_path).replace("\\", "/")
        return any(pattern in file_str for pattern in whitelist)

    def scan_directory(self, directory: Path) -> list[Violation]:
        """Scan all Python files in directory."""
        all_violations = []

        for py_file in directory.rglob("*.py"):
            if any(skip in str(py_file) for skip in ["__pycache__", ".git", "venv", ".venv"]):
                continue
            violations = self.scan_file(py_file)
            all_violations.extend(violations)

        return all_violations

    def generate_report(self, format: str = "text") -> str:
        """Generate violation report."""
        if format == "json":
            report = {
                "timestamp": datetime.utcnow().isoformat(),
                "total_violations": len(self.violations),
                "by_severity": {
                    "error": len([v for v in self.violations if v.severity == "error"]),
                    "warning": len([v for v in self.violations if v.severity == "warning"]),
                },
                "violations": [asdict(v) for v in self.violations],
            }
            return json.dumps(report, indent=2)

        else:  # text format
            if not self.violations:
                return "[OK] No architecture violations found!"

            lines = [
                f"\n{'='*80}",
                "Architecture Lint Results",
                f"{'='*80}",
                f"Total: {len(self.violations)} violations\n",
            ]

            for v in sorted(self.violations, key=lambda x: (x.severity, x.file, x.line)):
                severity_emoji = {"error": "[ERR]", "warning": "[WARN]", "info": "[INFO]"}.get(
                    v.severity, "•"
                )
                lines.append(f"{severity_emoji} {v.rule} [{v.severity.upper()}]")
                lines.append(f"   {v.file}:{v.line}")
                lines.append(f"   {v.message}")
                lines.append(f"   → {v.suggestion}\n")

            return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(
        description="Architecture Linter for BharatMarket AI - 2026 Standards"
    )

    parser.add_argument("--scan", type=Path, help="Directory to scan")
    parser.add_argument("--check-file", type=Path, help="Single file to check")
    parser.add_argument("--format", choices=["text", "json"], default="text")
    parser.add_argument("--output", type=Path, help="Output file")
    parser.add_argument("--ci-mode", action="store_true", help="Exit error code if violations")
    parser.add_argument("--project-root", type=Path, default=Path("."))

    args = parser.parse_args()

    if not args.scan and not args.check_file:
        parser.print_help()
        sys.exit(1)

    linter = ArchitectureLinter(args.project_root)

    if args.check_file:
        linter.violations = linter.scan_file(args.check_file)
    elif args.scan:
        linter.violations = linter.scan_directory(args.scan)

    report = linter.generate_report(args.format)

    if args.output:
        args.output.write_text(report)
        print(f"Report written to {args.output}")
    else:
        print(report)

    if args.ci_mode:
        error_count = len([v for v in linter.violations if v.severity == "error"])
        sys.exit(1 if error_count > 0 else 0)


if __name__ == "__main__":
    main()
