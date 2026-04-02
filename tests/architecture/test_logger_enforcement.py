"""Logger Enforcement Test

2026 Industrial Standard: Architecture guardrail test to ensure observability
integrity. Every service must have module-level logger initialization.

Missing logger = silent failures when errors occur before logger init.
This test prevents the NameError: 'logger' is not defined bug class.
"""
from pathlib import Path
import pytest


def test_logger_defined_in_services():
    """Observability Integrity: Every service must have module-level logger.
    
    2026 Standard: logger = logging.getLogger(__name__) or structlog.get_logger(__name__) at module level.
    
    Fixes applied:
    - backend/services/evaluation.py: Added missing import and logger
    
    See: https://docs.python.org/3/library/logging.html#logger-objects
         https://www.structlog.org/en/stable/
    """
    services_dir = Path("backend/services")
    missing_logger = []
    late_import = []
    
    # Files that legitimately don't need loggers
    whitelist = {
        "__init__.py",
        "base.py",  # Abstract base classes
        "constants.py",  # Constants only
    }
    
    for py_file in services_dir.rglob("*.py"):
        # Skip whitelisted files
        if py_file.name in whitelist or py_file.name.startswith("test_"):
            continue
            
        content = py_file.read_text(encoding='utf-8')
        
        # Check if file uses logger (has logger. calls or logger assignment)
        uses_logger = 'logger.' in content or 'logger =' in content
        
        if uses_logger:
            # Must have getLogger or get_logger at module level
            has_getlogger = (
                'getLogger(__name__)' in content or 
                'get_logger(__name__)' in content or  # structlog
                'getLogger("' in content or
                'get_logger("' in content
            )
            if not has_getlogger:
                missing_logger.append(str(py_file))
            
            # Must NOT import logging inside functions/methods (indicates late init)
            # EXCEPTION: Allow inside exception handlers for optional dependency handling
            lines = content.split('\n')
            for i, line in enumerate(lines):
                # Skip comment lines
                stripped = line.strip()
                if stripped.startswith('#'):
                    continue
                # Check for indented import logging (inside function/class)
                if stripped == 'import logging' and i > 0:
                    # Check if this line is indented
                    if line.startswith(' ') or line.startswith('\t'):
                        # Check context - allow if inside exception handler
                        context_start = max(0, i-5)
                        context_end = min(len(lines), i+2)
                        context = '\n'.join(lines[context_start:context_end])
                        
                        # Skip if inside exception handler (legitimate pattern)
                        if 'except' in context:
                            continue
                            
                        late_import.append(f"{py_file}:{i+1}")
                        break
    
    errors = []
    if missing_logger:
        errors.append(f"Missing getLogger(__name__): {missing_logger}")
    if late_import:
        errors.append(f"Late import inside functions (lines): {late_import}")
    
    assert not errors, "\n".join(errors) + (
        "\n\n2026 Fix Pattern:"
        "\nimport logging"
        "\nlogger = logging.getLogger(__name__)"
        "\n# Place at top of file, module level"
    )


def test_no_inline_logging_import():
    """Prevent inline logging imports which indicate code smell.
    
    Inline imports suggest:
    - Circular import issues
    - Late initialization bugs
    - Missing module-level observability setup
    """
    services_dir = Path("backend/services")
    violations = []
    
    for py_file in services_dir.rglob("*.py"):
        if py_file.name.startswith("__") or py_file.name.startswith("test_"):
            continue
            
        content = py_file.read_text(encoding='utf-8')
        lines = content.split('\n')
        
        for i, line in enumerate(lines):
            # Check for indented import logging
            if 'import logging' in line and (line.startswith(' ') or line.startswith('\t')):
                # Skip if it's inside a try/except for optional import
                context = '\n'.join(lines[max(0,i-2):i+2])
                if 'try:' not in context and 'except' not in context:
                    violations.append(f"{py_file}:{i+1}")
    
    assert not violations, (
        f"Inline logging imports found: {violations}\n"
        f"Move all imports to module level for proper observability setup"
    )
