"""
Architecture Tests - Layer Boundary Validation

These tests enforce the test architecture rules.
They run FIRST before any other tests to validate
the testing system's integrity.

RULE: All tests must pass before other test layers run.

SOURCE OF TRUTH: config/architecture_rules.json
All rules are loaded from centralized system configuration.

NOTE: config/ is SYSTEM LAYER (permanent, CI-enforced)
      memory/ is AI CONTEXT (temporary, human-readable)
"""

import ast
import json
from pathlib import Path

import pytest

# Load unified architecture rules from SYSTEM LAYER (config/)
# These files are permanent, CI-enforced, NOT optional
RULES_PATH = Path("config/architecture_rules.json")
VIOLATIONS_PATH = Path("config/violations_log.json")


def load_architecture_rules():
    """Load centralized architecture rules."""
    if not RULES_PATH.exists():
        pytest.fail(f"CRITICAL: Architecture rules not found at {RULES_PATH}")

    return json.loads(RULES_PATH.read_text(encoding="utf-8"))


def load_violations_log():
    """Load known violations for regression prevention."""
    if not VIOLATIONS_PATH.exists():
        return {"violations": []}
    return json.loads(VIOLATIONS_PATH.read_text(encoding="utf-8"))


# Load rules at module level
ARCH_RULES = load_architecture_rules()
VIOLATIONS_LOG = load_violations_log()


class TestLayerBoundaries:
    """Validate that tests are in correct layers."""

    def test_unit_tests_no_db_access(self):
        """
        BEHAVIOR_ID: ARCH_001
        """
        unit_dir = Path("tests/unit")
        if not unit_dir.exists():
            pytest.skip("No unit tests yet")

        db_modules = {
            "sqlalchemy",
            "asyncpg",
            "psycopg",
            "psycopg2",
            "redis",
            "aioredis",
        }
        db_function_patterns = {"get_db_session", "get_async_session", "get_db", "get_async_db"}

        violations = []
        for test_file in unit_dir.rglob("test_*.py"):
            content = test_file.read_text(encoding="utf-8")
            try:
                tree = ast.parse(content)
            except SyntaxError:
                continue  # Skip malformed files

            # Check imports
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        if alias.name in db_modules:
                            violations.append(f"{test_file}: import {alias.name}")

                elif isinstance(node, ast.ImportFrom):
                    module_name = node.module or ""
                    if any(db_mod in module_name for db_mod in db_modules):
                        violations.append(f"{test_file}: from {module_name} import ...")

                # Check function calls
                elif isinstance(node, ast.Call):
                    if isinstance(node.func, ast.Name):
                        if node.func.id in db_function_patterns:
                            violations.append(f"{test_file}: calls {node.func.id}()")

        assert not violations, f"Unit tests with DB deps found: {violations}"

    def test_unit_tests_no_network_calls(self):
        """
        BEHAVIOR_ID: ARCH_002
        """
        unit_dir = Path("tests/unit")
        if not unit_dir.exists():
            pytest.skip("No unit tests yet")

        http_imports = {"requests", "httpx", "urllib.request", "aiohttp", "http.client"}
        http_call_patterns = {"get", "post", "put", "delete", "patch", "request"}

        violations = []
        for test_file in unit_dir.rglob("test_*.py"):
            content = test_file.read_text(encoding="utf-8")
            try:
                tree = ast.parse(content)
            except SyntaxError:
                continue

            # Track imported names that map to HTTP modules
            http_aliases = set()

            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        if alias.name in http_imports:
                            http_aliases.add(alias.asname or alias.name)

                elif isinstance(node, ast.ImportFrom):
                    if node.module in http_imports:
                        for alias in node.names:
                            http_aliases.add(alias.asname or alias.name)

                # Check for HTTP method calls
                elif isinstance(node, ast.Call):
                    if isinstance(node.func, ast.Attribute):
                        # Check module.method() pattern
                        if isinstance(node.func.value, ast.Name):
                            if node.func.value.id in http_aliases:
                                if node.func.attr in http_call_patterns:
                                    violations.append(
                                        f"{test_file}: {node.func.value.id}.{node.func.attr}()"
                                    )

        assert not violations, f"Unit tests with network calls: {violations}"

    def test_e2e_tests_have_marker(self):
        """
        BEHAVIOR_ID: ARCH_003
        """
        e2e_dir = Path("tests/e2e")
        if not e2e_dir.exists():
            pytest.skip("No E2E tests yet")

        violations = []
        for test_file in e2e_dir.rglob("test_*.py"):
            content = test_file.read_text(encoding="utf-8")
            try:
                tree = ast.parse(content)
            except SyntaxError:
                continue

            for node in ast.walk(tree):
                if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
                    # Check decorators
                    has_e2e_marker = False
                    for decorator in node.decorator_list:
                        if isinstance(decorator, ast.Call):
                            if isinstance(decorator.func, ast.Attribute):
                                if decorator.func.attr == "e2e":
                                    has_e2e_marker = True
                        elif isinstance(decorator, ast.Attribute):
                            if decorator.attr == "e2e":
                                has_e2e_marker = True

                    if not has_e2e_marker:
                        violations.append(f"{test_file}:{node.name}")

        assert not violations, f"E2E tests missing @pytest.mark.e2e: {violations}"

    def test_no_empty_test_files(self):
        """
        BEHAVIOR_ID: ARCH_004
        """
        tests_dir = Path("tests")
        if not tests_dir.exists():
            pytest.skip("No tests directory")

        empty_files = []
        for test_file in tests_dir.rglob("test_*.py"):
            if "architecture" in str(test_file):
                continue

            content = test_file.read_text(encoding="utf-8")
            try:
                tree = ast.parse(content)
            except SyntaxError:
                continue

            # Count actual test functions
            test_count = 0
            for node in ast.walk(tree):
                if isinstance(
                    node, (ast.FunctionDef, ast.AsyncFunctionDef)
                ) and node.name.startswith("test_"):
                    test_count += 1

            if test_count == 0:
                empty_files.append(str(test_file))

        assert not empty_files, f"Empty test files found: {empty_files}"

    def test_no_duplicate_test_names(self):
        """
        BEHAVIOR_ID: ARCH_005
        """
        tests_dir = Path("tests")
        if not tests_dir.exists():
            pytest.skip("No tests directory")

        test_names = {}
        duplicates = []

        for test_file in tests_dir.rglob("test_*.py"):
            content = test_file.read_text(encoding="utf-8")
            try:
                tree = ast.parse(content)
            except SyntaxError:
                continue  # Skip malformed files (e.g. BOM issues or incomplete edits)

            class TestVisitor(ast.NodeVisitor):
                def __init__(self, filename):
                    self.filename = filename
                    self.current_class = None
                    self.found = []

                def visit_ClassDef(self, node):
                    old_class = self.current_class
                    self.current_class = node.name
                    self.generic_visit(node)
                    self.current_class = old_class

                def visit_FunctionDef(self, node):
                    self._check_test(node)

                def visit_AsyncFunctionDef(self, node):
                    self._check_test(node)

                def _check_test(self, node):
                    if not node.name.startswith("test_"):
                        return

                    # Skip fixtures
                    is_fixture = any(
                        (isinstance(dec, ast.Name) and dec.id == "fixture")
                        or (isinstance(dec, ast.Attribute) and dec.attr == "fixture")
                        or (isinstance(dec, ast.Call) and getattr(dec.func, "id", "") == "fixture")
                        or (
                            isinstance(dec, ast.Call) and getattr(dec.func, "attr", "") == "fixture"
                        )
                        for dec in node.decorator_list
                    )
                    if is_fixture:
                        return

                    # We are already visiting, so this captures top-level or class-level.
                    name = f"{self.current_class}.{node.name}" if self.current_class else node.name
                    self.found.append(name)

            visitor = TestVisitor(test_file)
            visitor.visit(tree)

            for full_name in visitor.found:
                if full_name in test_names:
                    duplicates.append(f"{full_name} in {test_file} and {test_names[full_name]}")
                else:
                    test_names[full_name] = str(test_file)

        assert not duplicates, f"Duplicate test names: {duplicates}"


class TestTestQualityRules:
    """Validate test quality standards."""

    def test_tests_have_docstrings(self):
        """
        BEHAVIOR_ID: ARCH_006
        """
        tests_dir = Path("tests")
        if not tests_dir.exists():
            pytest.skip("No tests directory")

        violations = []
        for test_file in tests_dir.rglob("test_*.py"):
            if "architecture" in str(test_file):
                continue  # Skip self

            content = test_file.read_text(encoding="utf-8")
            try:
                tree = ast.parse(content)
            except SyntaxError:
                continue

            for node in ast.walk(tree):
                if isinstance(
                    node, (ast.FunctionDef, ast.AsyncFunctionDef)
                ) and node.name.startswith("test_"):
                    # CRITICAL: Ignore nested functions (e.g. mock handlers or internal helper functions)
                    # Only check top-level functions or class methods
                    is_nested = False
                    for parent in ast.walk(tree):
                        if parent is node:
                            continue
                        if isinstance(parent, (ast.FunctionDef, ast.AsyncFunctionDef)):
                            for child in ast.walk(parent):
                                if child is node:
                                    is_nested = True
                                    break
                        if is_nested:
                            break

                    if is_nested:
                        continue

                    # Skip fixtures
                    is_fixture = any(
                        (isinstance(dec, ast.Name) and dec.id == "fixture")
                        or (isinstance(dec, ast.Attribute) and dec.attr == "fixture")
                        or (
                            isinstance(dec, ast.Call)
                            and isinstance(dec.func, ast.Name)
                            and dec.func.id == "fixture"
                        )
                        or (
                            isinstance(dec, ast.Call)
                            and isinstance(dec.func, ast.Attribute)
                            and dec.func.attr == "fixture"
                        )
                        for dec in node.decorator_list
                    )
                    if is_fixture:
                        continue

                    if not ast.get_docstring(node):
                        violations.append(f"{test_file}:{node.name}")

        assert not violations, f"Tests missing docstrings: {violations}"

    def test_tests_assert_something(self):
        """
        BEHAVIOR_ID: ARCH_007
        """
        tests_dir = Path("tests")
        if not tests_dir.exists():
            pytest.skip("No tests directory")

        violations = []
        for test_file in tests_dir.rglob("test_*.py"):
            if "architecture" in str(test_file):
                continue  # Skip self

            content = test_file.read_text(encoding="utf-8")
            try:
                tree = ast.parse(content)
            except SyntaxError:
                continue

            for node in ast.walk(tree):
                if isinstance(
                    node, (ast.FunctionDef, ast.AsyncFunctionDef)
                ) and node.name.startswith("test_"):
                    # CRITICAL: Ignore nested functions (e.g. mock handlers or internal helper functions)
                    # Only check top-level functions or class methods
                    is_nested = False
                    for parent in ast.walk(tree):
                        if parent is node:
                            continue
                        if isinstance(parent, (ast.FunctionDef, ast.AsyncFunctionDef)):
                            for child in ast.walk(parent):
                                if child is node:
                                    is_nested = True
                                    break
                        if is_nested:
                            break

                    if is_nested:
                        continue

                    # Skip fixtures
                    is_fixture = any(
                        (isinstance(dec, ast.Name) and dec.id == "fixture")
                        or (isinstance(dec, ast.Attribute) and dec.attr == "fixture")
                        or (
                            isinstance(dec, ast.Call)
                            and isinstance(dec.func, ast.Name)
                            and dec.func.id == "fixture"
                        )
                        or (
                            isinstance(dec, ast.Call)
                            and isinstance(dec.func, ast.Attribute)
                            and dec.func.attr == "fixture"
                        )
                        for dec in node.decorator_list
                    )
                    if is_fixture:
                        continue

                    # Check for assert statements or pytest.raises or mock asserts
                    has_assert = False
                    for n in ast.walk(node):
                        if isinstance(n, ast.Assert):
                            has_assert = True
                            break
                        if isinstance(n, ast.Call):
                            # Check for pytest.raises
                            func_name = ""
                            if isinstance(n.func, ast.Attribute):
                                func_name = n.func.attr
                            elif isinstance(n.func, ast.Name):
                                func_name = n.func.id

                            if func_name in ("raises", "fail") or func_name.startswith("assert_"):
                                has_assert = True
                                break

                    if not has_assert:
                        violations.append(f"{test_file}:{node.name}")

        assert not violations, f"Tests without assertions: {violations}"


class TestFolderStructure:
    """Validate physical test folder structure."""

    def test_only_allowed_test_folders(self):
        """
        BEHAVIOR_ID: ARCH_008
        """
        allowed = {
            "unit",
            "integration",
            "e2e",
            "architecture",
            "contract",
            "fixtures",
            "resilience",
            "helpers",
            "conftest.py",
            "__pycache__",
        }
        ignored = {"__pycache__", ".git", ".pytest_cache", "node_modules"}

        tests_dir = Path("tests")
        if not tests_dir.exists():
            pytest.skip("No tests directory")

        violations = []
        for item in tests_dir.iterdir():
            if item.is_dir() and item.name not in allowed and item.name not in ignored:
                violations.append(item.name)

        assert (
            not violations
        ), f"UNAUTHORIZED TEST FOLDERS: {violations}. Allowed: {allowed - ignored}"

    def test_no_test_files_in_root(self):
        """
        BEHAVIOR_ID: ARCH_009
        """
        tests_dir = Path("tests")
        if not tests_dir.exists():
            pytest.skip("No tests directory")

        root_tests = list(tests_dir.glob("test_*.py"))

        assert not root_tests, f"TEST FILES IN ROOT (move to appropriate layer): {root_tests}"


class TestSystemArchitecture:
    """
    CRITICAL: Enforce actual system architecture rules (not test hygiene).

    These tests validate the DDD layer structure, dependency direction,
    and async-first mandate defined in 01_ARCHITECTURE.md.

    FAILURE MODE: Silent architecture decay, broken layering, hidden coupling.
    """

    def test_domain_purity_no_framework_imports(self):
        """
        BEHAVIOR_ID: ARCH_010
        """
        domain_config = ARCH_RULES["enforcement"]["layers"]["domain"]
        domain_dir = Path(domain_config["path"])
        if not domain_dir.exists():
            pytest.skip("No domain layer found")

        forbidden_imports = set(domain_config["forbidden_imports"])

        violations = []
        for py_file in domain_dir.rglob("*.py"):
            if "__pycache__" in str(py_file):
                continue

            content = py_file.read_text(encoding="utf-8")
            try:
                tree = ast.parse(content)
            except SyntaxError:
                continue

            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        if alias.name in forbidden_imports:
                            violations.append(f"{py_file}: import {alias.name}")

                elif isinstance(node, ast.ImportFrom):
                    module_name = node.module or ""
                    if any(forbidden in module_name for forbidden in forbidden_imports):
                        violations.append(f"{py_file}: from {module_name} import ...")

        assert (
            not violations
        ), f"DOMAIN PURITY VIOLATIONS (domain/ must not import frameworks): {violations}"

    def test_domain_no_infra_imports(self):
        """
        BEHAVIOR_ID: ARCH_011
        """
        domain_config = ARCH_RULES["enforcement"]["layers"]["domain"]
        domain_dir = Path(domain_config["path"])
        if not domain_dir.exists():
            pytest.skip("No domain layer found")

        forbidden_patterns = domain_config["forbidden_patterns"]
        allowed_stdlib = set(domain_config.get("allowed_stdlib_modules", []))

        violations = []
        for py_file in domain_dir.rglob("*.py"):
            if "__pycache__" in str(py_file):
                continue

            content = py_file.read_text(encoding="utf-8")
            lines = content.split("\n")

            for line_num, line in enumerate(lines, 1):
                stripped = line.strip()
                if not stripped.startswith("from "):
                    continue

                # Skip stdlib imports
                import_match = stripped.replace("from ", "").split(" import")[0].strip()
                if any(stdlib in import_match for stdlib in allowed_stdlib):
                    continue

                for pattern in forbidden_patterns:
                    if pattern in stripped:
                        violations.append(f"{py_file}:{line_num}: {stripped}")
                        break

        assert not violations, f"LAYER VIOLATION (domain importing outer layers): {violations}"

    def test_async_first_no_requests(self):
        """
        BEHAVIOR_ID: ARCH_012
        """
        async_rules = ARCH_RULES["enforcement"]["async_rules"]
        backend_dir = Path("apps/backend")
        if not backend_dir.exists():
            pytest.skip("No backend directory found")

        forbidden_sync = set(async_rules["forbidden_sync_libraries"])

        violations = []
        for py_file in backend_dir.rglob("*.py"):
            # Skip tests - they might mock requests
            if "__pycache__" in str(py_file) or "test_" in py_file.name:
                continue

            content = py_file.read_text(encoding="utf-8")
            try:
                tree = ast.parse(content)
            except SyntaxError:
                continue

            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        if alias.name in forbidden_sync:
                            violations.append(
                                f"{py_file}: import {alias.name} (use {async_rules['required_async_libraries']['http']})"
                            )

                elif isinstance(node, ast.ImportFrom):
                    if node.module in forbidden_sync:
                        violations.append(
                            f"{py_file}: from {node.module} import ... (use {async_rules['required_async_libraries']['http']})"
                        )

        assert not violations, f"ASYNC VIOLATION (sync HTTP found): {violations}"

    def test_no_untracked_create_task(self):
        """
        BEHAVIOR_ID: ARCH_013
        """
        async_rules = ARCH_RULES["enforcement"]["async_rules"]
        structured = async_rules["structured_concurrency"]

        backend_dir = Path("apps/backend")
        if not backend_dir.exists():
            pytest.skip("No backend directory found")

        # Load authorized whitelist from rules
        whitelist_entries = structured["exceptions"]["whitelist"]
        whitelist = [entry["file"] for entry in whitelist_entries]

        violations = []
        for py_file in backend_dir.rglob("*.py"):
            if "__pycache__" in str(py_file) or "test_" in py_file.name:
                continue

            # Skip backend/tests/ - test utilities handled separately (V005)
            if "backend/tests/" in str(py_file).replace("\\", "/"):
                continue

            # Normalize path for matching (handle Windows backslashes)
            file_path_str = str(py_file).replace("\\", "/")

            # Skip whitelisted files - check if any whitelist entry is in the path
            is_whitelisted = False
            for allowed in whitelist:
                allowed_normalized = allowed.replace("\\", "/")
                if allowed_normalized in file_path_str:
                    is_whitelisted = True
                    break

            if is_whitelisted:
                continue

            content = py_file.read_text(encoding="utf-8")
            try:
                tree = ast.parse(content)
            except SyntaxError:
                continue

            for node in ast.walk(tree):
                if isinstance(node, ast.Call):
                    if isinstance(node.func, ast.Attribute):
                        # Check asyncio.create_task pattern
                        if (
                            isinstance(node.func.value, ast.Name)
                            and node.func.value.id == "asyncio"
                            and node.func.attr == "create_task"
                        ):
                            violations.append(
                                f"{py_file}: asyncio.create_task() (use TaskManager/TaskGroup)"
                            )

        assert not violations, f"CONCURRENCY VIOLATION (untracked create_task): {violations}"
