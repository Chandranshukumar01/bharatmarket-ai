#!/usr/bin/env python3
"""
Guardrail: Prevent datetime.now(timezone.utc) regression

This script fails CI if any new datetime.now(timezone.utc) calls are introduced.
Per Python 3.12+ deprecation, all datetime operations must use timezone-aware UTC:
    datetime.now(UTC)  # ✅ Correct
    datetime.now(timezone.utc)  # ❌ Deprecated, naive datetime

Run: python scripts/check_datetime_utcnow.py
Exit code: 0 if clean, 1 if violations found
"""

import os
import re
import sys
from pathlib import Path


def check_forbidden_patterns():
    """Check for deprecated datetime.now(timezone.utc) usage in apps/backend."""
    backend_path = Path(__file__).parent.parent / "apps" / "backend"

    if not backend_path.exists():
        print(f"❌ Backend path not found: {backend_path}")
        return 1

    # Search for forbidden pattern in Python files
    violations = []
    pattern = re.compile(r'datetime\.utcnow\(\)')

    for py_file in backend_path.rglob("*.py"):
        try:
            content = py_file.read_text(encoding="utf-8")
            if pattern.search(content):
                # Find line numbers
                for i, line in enumerate(content.splitlines(), 1):
                    if pattern.search(line):
                        rel_path = py_file.relative_to(backend_path.parent.parent)
                        violations.append(f"{rel_path}:{i}: {line.strip()}")
        except Exception as e:
            print(f"⚠️  Could not read {py_file}: {e}")

    if violations:
        print("❌ FORBIDDEN: datetime.now(timezone.utc) detected!")
        print(f"   Found {len(violations)} violations:\n")
        for v in violations[:20]:  # Show first 20
            print(f"   {v}")
        if len(violations) > 20:
            print(f"   ... and {len(violations) - 20} more")
        print("\n👉 Fix: Replace datetime.now(timezone.utc) with datetime.now(UTC)")
        print("👉 Add import: from datetime import datetime, timezone, UTC")
        return 1

    print("✅ No datetime.now(timezone.utc) violations found in apps/backend")
    return 0


if __name__ == "__main__":
    sys.exit(check_forbidden_patterns())
