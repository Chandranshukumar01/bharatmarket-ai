#!/usr/bin/env python3
"""
🔥 One-click async test migration system for bharatmarket-ai
Fixes:
- Missing await on async method calls
- Missing @pytest.mark.asyncio decorators
- AsyncMock assertion mismatches (assert_called -> assert_awaited)

2026 Industrial Grade - Batch Test Suite Recovery
"""

import re
import sys
from pathlib import Path
from typing import Tuple

# Methods that became async in production but tests still call synchronously
ASYNC_METHODS = [
    # prediction_cache.py
    "find_semantic_match",
    "store",
    # self_healing.py
    "_heal_database",
    "_heal_redis", 
    "_heal_service",
    "_heal_memory",
    "_check_database",
    "_check_redis",
    "_check_lazy_services",
    "_handle_failure",
    "heal_with_fallback",
    # campaign generation
    "_get_active_campaigns",
    "_fetch_performance",
    "_get_variant_stats",
    # prediction_cache
    "get_prediction",
    "set_prediction",
    "invalidate_prediction",
]

# Regex patterns for common object prefixes that have async methods
ASYNC_OBJECT_PATTERNS = [
    r"cache\.",
    r"manager\.",
    r"prediction_cache\.",
    r"semantic_prediction_cache\.",
    r"optimizer\.",
    r"self_healing_manager\.",
]


def add_asyncio_marker(content: str) -> Tuple[str, int]:
    """Add @pytest.mark.asyncio to test functions that need it."""
    # Find all test function definitions
    pattern = r"^(def\s+(test_\w+)\s*\([^)]*\):)"
    matches = list(re.finditer(pattern, content, re.MULTILINE))
    changes = 0
    
    # Process from end to start to preserve line numbers
    for match in reversed(matches):
        func_start = match.start()
        
        # Get the 5 lines before this function
        before_content = content[:func_start]
        lines_before = before_content.split('\n')[-5:]
        context = '\n'.join(lines_before)
        
        # Skip if already has @pytest.mark.asyncio
        if "@pytest.mark.asyncio" in context:
            continue
            
        # Check if function body contains await (already async)
        func_end = match.end()
        next_func = re.search(r"^def\s+test_", content[func_end:], re.MULTILINE)
        if next_func:
            func_body = content[func_end:func_end + next_func.start()]
        else:
            func_body = content[func_end:]
        
        # Check if this function calls async methods without await
        needs_async = False
        for method in ASYNC_METHODS:
            # Look for calls without await
            call_pattern = rf"(?<!await\s)\b\w+\.{method}\s*\("
            if re.search(call_pattern, func_body):
                needs_async = True
                break
        
        if needs_async:
            # Insert @pytest.mark.asyncio before the function
            content = (
                content[:func_start]
                + "@pytest.mark.asyncio\n"
                + content[func_start:]
            )
            changes += 1
    
    return content, changes


def add_missing_awaits(content: str) -> Tuple[str, int]:
    """Add await to async method calls that are missing it."""
    changes = 0
    
    for method in ASYNC_METHODS:
        # Pattern: object.method( -> await object.method(
        # But not if already preceded by await
        for prefix in ASYNC_OBJECT_PATTERNS:
            pattern = rf"(?<!await\s)({prefix}{method}\s*\()"
            replacement = rf"await \1"
            content, count = re.subn(pattern, replacement, content)
            changes += count
    
    return content, changes


def fix_asyncmock_assertions(content: str) -> Tuple[str, int]:
    """Fix AsyncMock assertion patterns."""
    changes = 0
    
    # Replace assert_called_once() with assert_awaited_once() 
    # when the mock is AsyncMock (heuristic: variable named mock_*)
    patterns = [
        (r"(mock_\w+)\.assert_called_once\(\)", r"\1.assert_awaited_once()"),
        (r"(mock_\w+)\.assert_called_with\(([^)]+)\)", r"\1.assert_awaited_with(\2)"),
        (r"(mock_\w+)\.assert_called\(\)", r"\1.assert_awaited()"),
        (r"(mock_\w+)\.assert_any_call\(([^)]+)\)", r"\1.assert_awaited_with(\2)"),
    ]
    
    for pattern, replacement in patterns:
        content, count = re.subn(pattern, replacement, content)
        changes += count
    
    return content, changes


def process_file(filepath: Path) -> int:
    """Process a single test file and apply all fixes."""
    try:
        content = filepath.read_text(encoding='utf-8')
    except Exception as e:
        print(f"❌ Failed to read {filepath}: {e}")
        return 0
    
    original = content
    total_changes = 0
    
    # Apply all fix phases
    content, c1 = add_asyncio_marker(content)
    content, c2 = add_missing_awaits(content)
    content, c3 = fix_asyncmock_assertions(content)
    
    total_changes = c1 + c2 + c3
    
    if total_changes > 0:
        try:
            filepath.write_text(content, encoding='utf-8')
            print(f"✅ {filepath.name}: +{c1} asyncio, +{c2} awaits, +{c3} assertions")
        except Exception as e:
            print(f"❌ Failed to write {filepath}: {e}")
            return 0
    
    return total_changes


def main():
    """Main entry point."""
    test_dir = Path("tests")
    
    if not test_dir.exists():
        print("❌ tests/ directory not found")
        sys.exit(1)
    
    print("🔥 Starting async test migration...\n")
    total = 0
    files_processed = 0
    
    for file in test_dir.rglob("test_*.py"):
        if file.name == "conftest.py":
            continue
        files_processed += 1
        total += process_file(file)
    
    print(f"\n{'='*50}")
    print(f"📊 SUMMARY")
    print(f"   Files processed: {files_processed}")
    print(f"   Total fixes: {total}")
    print(f"{'='*50}")
    
    if total > 0:
        print("\n🚀 Next: Run 'py -3.12 -m pytest tests/ -x --tb=short' to verify")
    else:
        print("\n✨ No changes needed - tests already async-compliant")


if __name__ == "__main__":
    main()
