"""Architecture Governance Tests for BharatMarket AI.
Enforces structural rules, security gates, and compliance contracts.
"""

import os
import pytest


ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BACKEND_SRC = os.path.join(ROOT, "apps", "backend")


# ── 1. Import Safety ─────────────────────────────────────────────────────────


@pytest.mark.architecture
def test_settings_importable():
    from backend.core.config.settings import get_settings

    assert callable(get_settings)


@pytest.mark.architecture
def test_domain_validators_importable():
    import backend.domain.validators as v

    assert hasattr(v, "validate_city")
    assert hasattr(v, "validate_festival")


@pytest.mark.architecture
def test_indian_validators_present():
    """Indian compliance validators must exist — HIGH priority business requirement."""
    import backend.domain.validators as v

    required = [
        "validate_gst",
        "validate_pan",
        "validate_phone",
        "validate_aadhaar",
        "validate_pincode",
        "validate_ifsc",
    ]
    missing = [fn for fn in required if not hasattr(v, fn)]
    assert not missing, f"Missing Indian validators: {missing}"


@pytest.mark.architecture
def test_privacy_router_importable():
    from backend.api.routes.privacy import router

    assert router is not None


# ── 2. Security Gates ─────────────────────────────────────────────────────────


@pytest.mark.architecture
def test_debug_production_gate_in_main():
    main_path = os.path.join(BACKEND_SRC, "api", "main.py")
    if not os.path.exists(main_path):
        pytest.skip("main.py not found")
    src = open(main_path).read()
    assert "is_production" in src, "Production gate for debug routes missing"
    assert (
        "include_router(debug_router)" in src
    ), "debug_router conditional include missing"


@pytest.mark.architecture
def test_metrics_auth_in_main():
    main_path = os.path.join(BACKEND_SRC, "api", "main.py")
    if not os.path.exists(main_path):
        pytest.skip("main.py not found")
    src = open(main_path).read()
    assert "MetricsAuthMiddleware" in src, "/metrics endpoint unprotected"


@pytest.mark.architecture
def test_privacy_router_registered_in_main():
    main_path = os.path.join(BACKEND_SRC, "api", "main.py")
    if not os.path.exists(main_path):
        pytest.skip("main.py not found")
    src = open(main_path).read()
    assert "privacy_router" in src, "DPDPA privacy routes not registered"


@pytest.mark.architecture
def test_clerk_auth_in_main():
    main_path = os.path.join(BACKEND_SRC, "api", "main.py")
    if not os.path.exists(main_path):
        pytest.skip("main.py not found")
    src = open(main_path).read()
    assert "ClerkAuthMiddleware" in src, "Authentication middleware missing"


# ── 3. DPDPA Compliance ───────────────────────────────────────────────────────


@pytest.mark.architecture
def test_privacy_router_prefix():
    from backend.api.routes.privacy import router

    assert router.prefix == "/api/v1/privacy", f"Wrong prefix: {router.prefix}"


@pytest.mark.architecture
def test_privacy_router_has_breach_route():
    from backend.api.routes.privacy import router

    paths = [r.path for r in router.routes if hasattr(r, "path")]
    assert any(
        "breach" in p for p in paths
    ), "Breach notification route missing (DPDP Rule 7)"


@pytest.mark.architecture
def test_privacy_router_has_grievance_timeline():
    from backend.api.routes.privacy import router

    paths = [r.path for r in router.routes if hasattr(r, "path")]
    assert any(
        "timeline" in p for p in paths
    ), "Grievance timeline missing (DPDP Rule 14(3))"


@pytest.mark.architecture
def test_privacy_router_has_dsar_route():
    from backend.api.routes.privacy import router

    paths = [r.path for r in router.routes if hasattr(r, "path")]
    assert any(
        "dsar" in p.lower() or "rights" in p.lower() for p in paths
    ), "DSAR route missing"


# ── 4. Configuration ──────────────────────────────────────────────────────────


@pytest.mark.architecture
def test_env_example_exists():
    env_example = os.path.join(ROOT, ".env.example")
    assert os.path.exists(env_example), ".env.example missing"


@pytest.mark.architecture
def test_env_example_has_required_vars():
    env_example = os.path.join(ROOT, ".env.example")
    if not os.path.exists(env_example):
        pytest.skip(".env.example not found")
    content = open(env_example).read()
    for var in ["DATABASE_URL", "REDIS_URL", "CLERK_SECRET_KEY"]:
        assert var in content, f"{var} missing from .env.example"


@pytest.mark.architecture
def test_migrations_exist():
    migrations_dir = os.path.join(ROOT, "migrations", "versions")
    if not os.path.exists(migrations_dir):
        pytest.skip("migrations/versions not found")
    files = [f for f in os.listdir(migrations_dir) if f.endswith(".py")]
    assert len(files) >= 3, f"Only {len(files)} migrations — expected at least 3"


@pytest.mark.architecture
def test_k8s_manifests_exist():
    k8s_dir = os.path.join(ROOT, "k8s")
    assert os.path.exists(k8s_dir), "k8s/ directory missing"
    yamls = [f for f in os.listdir(k8s_dir) if f.endswith(".yaml")]
    assert (
        len(yamls) >= 3
    ), f"Only {len(yamls)} K8s manifests — expected deployment/service/hpa"


@pytest.mark.architecture
def test_github_workflows_exist():
    workflows_dir = os.path.join(ROOT, ".github", "workflows")
    assert os.path.exists(workflows_dir), ".github/workflows missing"
    workflows = [f for f in os.listdir(workflows_dir) if f.endswith(".yml")]
    assert len(workflows) >= 5, f"Only {len(workflows)} CI workflows"


# ── 5. No print() in domain layer ─────────────────────────────────────────────


@pytest.mark.architecture
def test_no_print_in_domain():
    """Domain layer must use logging, not print()."""
    import ast

    violations = []
    domain_path = os.path.join(BACKEND_SRC, "domain")
    if not os.path.exists(domain_path):
        pytest.skip("domain directory not found")
    for dirpath, _, filenames in os.walk(domain_path):
        for fname in filenames:
            if not fname.endswith(".py"):
                continue
            fpath = os.path.join(dirpath, fname)
            try:
                tree = ast.parse(open(fpath, encoding="utf-8").read())
                for node in ast.walk(tree):
                    if (
                        isinstance(node, ast.Call)
                        and isinstance(node.func, ast.Name)
                        and node.func.id == "print"
                    ):
                        violations.append(f"{fpath}:{node.lineno}")
            except (SyntaxError, UnicodeDecodeError):
                pass
    assert not violations, "print() in domain (use logging):\n" + "\n".join(
        violations[:5]
    )


# ── 6. Architecture Purity (Post-Shim-Cleanup) ───────────────────────────────


@pytest.mark.architecture
def test_services_layer_is_dead():
    """backend.services directory must be deleted (shim cleanup complete)."""
    services_dir = os.path.join(BACKEND_SRC, "services")

    # If services directory doesn't exist, shim cleanup is complete
    if not os.path.exists(services_dir):
        assert True, "services/ directory deleted - shim cleanup complete"
        return

    # If it exists, it should only contain tombstone __init__.py
    files = []
    for dirpath, _, filenames in os.walk(services_dir):
        for fname in filenames:
            if fname.endswith(".py") and not fname.startswith("__pycache__"):
                files.append(os.path.join(dirpath, fname))

    # Should only have __init__.py (tombstone) or be empty
    unexpected = [f for f in files if not f.endswith("__init__.py")]
    assert not unexpected, f"Unexpected files in services/: {unexpected}"


@pytest.mark.architecture
def test_no_backend_services_imports_in_production_code():
    """No production code should import from backend.services outside try/except."""
    import ast

    def is_inside_try_block(node, tree):
        """Check if a node is inside a try block."""
        for parent in ast.walk(tree):
            if isinstance(parent, ast.Try):
                # Check if node is within the try block body
                for try_node in ast.walk(parent):
                    if try_node is node:
                        return True
        return False

    violations = []
    backend_dir = os.path.join(BACKEND_SRC)

    for dirpath, _, filenames in os.walk(backend_dir):
        # Skip tests and __pycache__
        if "tests" in dirpath or "__pycache__" in dirpath:
            continue

        for fname in filenames:
            if not fname.endswith(".py"):
                continue

            fpath = os.path.join(dirpath, fname)

            try:
                with open(fpath, encoding="utf-8") as f:
                    content = f.read()

                tree = ast.parse(content)

                for node in ast.walk(tree):
                    # Check for backend.services imports
                    if isinstance(node, ast.Import):
                        for alias in node.names:
                            if alias.name.startswith("backend.services"):
                                # Check if NOT inside try block
                                if not is_inside_try_block(node, tree):
                                    violations.append(
                                        f"{fpath}:{node.lineno}: import {alias.name}"
                                    )

                    elif isinstance(node, ast.ImportFrom):
                        if node.module and node.module.startswith("backend.services"):
                            # Check if NOT inside try block
                            if not is_inside_try_block(node, tree):
                                violations.append(
                                    f"{fpath}:{node.lineno}: from {node.module}"
                                )

            except (SyntaxError, UnicodeDecodeError):
                pass

    # Filter out services/__init__.py (tombstone)
    violations = [v for v in violations if "services/__init__.py" not in v]

    # Filter out dependencies.py (known try/except pattern for reset functions)
    violations = [v for v in violations if "dependencies.py" not in v]

    assert not violations, (
        "backend.services imports detected (outside try/except):\n"
        + "\n".join(violations[:10])
    )


@pytest.mark.architecture
def test_domain_has_no_infra_imports_at_top_level():
    """Domain layer must not import infrastructure at module level."""
    import ast

    infra_modules = [
        "backend.infrastructure",
        "chromadb",
        "google.generativeai",
        "sentence_transformers",
    ]

    violations = []
    domain_dir = os.path.join(BACKEND_SRC, "domain")

    for dirpath, _, filenames in os.walk(domain_dir):
        for fname in filenames:
            if not fname.endswith(".py"):
                continue

            fpath = os.path.join(dirpath, fname)

            try:
                with open(fpath, encoding="utf-8") as f:
                    content = f.read()

                tree = ast.parse(content)
                lines = content.split("\n")

                for node in ast.walk(tree):
                    if isinstance(node, ast.ImportFrom) and node.module:
                        # Check if it's an infrastructure import
                        for infra in infra_modules:
                            if node.module.startswith(infra):
                                # Check top-level (indent = 0)
                                lineno = node.lineno - 1  # 0-indexed
                                if lineno >= 0:
                                    line = lines[lineno]
                                    indent = len(line) - len(line.lstrip())
                                    if indent == 0:
                                        violations.append(
                                            f"{fpath}:{node.lineno}: from {node.module}"
                                        )

            except (SyntaxError, UnicodeDecodeError):
                pass

    assert not violations, (
        "Domain has infrastructure imports at top level:\n" + "\n".join(violations[:10])
    )


@pytest.mark.architecture
def test_di_registry_only_imports_domain_and_core():
    """DI registry must only import from domain and core layers."""
    import ast

    registry_path = os.path.join(BACKEND_SRC, "di", "registry.py")
    if not os.path.exists(registry_path):
        pytest.skip("registry.py not found")

    with open(registry_path, encoding="utf-8") as f:
        tree = ast.parse(f.read())

    forbidden_prefixes = ["backend.services.", "backend.infrastructure."]
    violations = []

    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            for forbidden in forbidden_prefixes:
                if node.module.startswith(forbidden):
                    violations.append(f"from {node.module}")

    assert not violations, "DI registry has forbidden imports:\n" + "\n".join(
        violations
    )


@pytest.mark.architecture
def test_no_chromadb_imports_in_domain():
    """Domain must not import ChromaDB directly at top level."""
    import ast

    violations = []
    domain_dir = os.path.join(BACKEND_SRC, "domain")

    for dirpath, _, filenames in os.walk(domain_dir):
        for fname in filenames:
            if not fname.endswith(".py"):
                continue

            fpath = os.path.join(dirpath, fname)

            try:
                with open(fpath, encoding="utf-8") as f:
                    content = f.read()

                tree = ast.parse(content)
                lines = content.split("\n")

                for node in ast.walk(tree):
                    if isinstance(node, ast.ImportFrom) and node.module:
                        if "chromadb" in node.module:
                            lineno = node.lineno - 1
                            if lineno >= 0:
                                line = lines[lineno]
                                indent = len(line) - len(line.lstrip())
                                if indent == 0:
                                    violations.append(f"{fpath}:{node.lineno}")

            except (SyntaxError, UnicodeDecodeError):
                pass

    # Note: ChromaDB imports are allowed INSIDE methods (lazy loading)
    # This test only catches top-level imports
    assert not violations, "ChromaDB imported at top level in domain:\n" + "\n".join(
        violations[:5]
    )
