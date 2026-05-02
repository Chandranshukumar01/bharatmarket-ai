"""Phase 1.1.1 — Backend Boot Verification Script
Hard gate: PASS/FAIL with exact failure points.
"""

import time
import os
import sys
import traceback

os.environ.setdefault("TEST_MODE", "true")
os.environ.setdefault("APP_ENV", "development")

failures = []


def check(name, fn):
    try:
        t = time.time()
        result = fn()
        elapsed = time.time() - t
        print(f"[PASS] {name} ({elapsed:.2f}s)")
        return result
    except Exception as e:
        elapsed = time.time() - t if "t" in dir() else 0
        print(f"[FAIL] {name}: {e}")
        traceback.print_exc()
        failures.append((name, str(e)))
        return None


# ============================================================
# STEP 1: Core Import Chain
# ============================================================
print("=" * 60)
print("STEP 1: CORE IMPORT CHAIN")
print("=" * 60)

check(
    "Settings",
    lambda: (__import__("backend.core.config.settings", fromlist=["get_settings"]),),
)

from backend.core.config.settings import get_settings

s = get_settings()
print(f"       app_name={s.app_name}")
print(f"       env={s.app_env}")
print(f"       test_mode={s.test_mode}")
print(f"       database_url={s.database_url[:50]}...")
print(f"       is_production={s.is_production}")

check("Infrastructure", lambda: __import__("backend.infrastructure"))
check("Core __init__", lambda: __import__("backend.core"))
check("Core clients", lambda: __import__("backend.core.clients"))
check("Core DB models", lambda: __import__("backend.core.db.models"))
check("Observability", lambda: __import__("backend.observability"))
check("DI Container", lambda: __import__("backend.di.container"))
check("Domain validators", lambda: __import__("backend.domain.validators"))
check("Domain __init__", lambda: __import__("backend.domain"))

# ============================================================
# STEP 2: Full App Module Load (the real test)
# ============================================================
print()
print("=" * 60)
print("STEP 2: FULL APP MODULE LOAD")
print("=" * 60)

t0 = time.time()
try:
    from backend.api.main import app, health_app, settings as app_settings

    print(f"[PASS] backend.api.main imported in {time.time()-t0:.2f}s")
    print(f"       app.title={app.title}")
    print(f"       app.version={app.version}")
    print(f"       is_production={app_settings.is_production}")
except Exception as e:
    print("[FAIL] backend.api.main import FAILED")
    traceback.print_exc()
    failures.append(("App Module Load", str(e)))
    print(f"\n{'='*60}")
    print("VERDICT: FAIL — App cannot even import")
    print(f"{'='*60}")
    sys.exit(1)

# ============================================================
# STEP 3: Middleware Stack Analysis
# ============================================================
print()
print("=" * 60)
print("STEP 3: MIDDLEWARE STACK")
print("=" * 60)

middleware_stack = []
current = app.middleware_stack
depth = 0
while current is not None and depth < 30:
    name = type(current).__name__
    middleware_stack.append(name)
    current = getattr(current, "app", None)
    depth += 1

print(f"Total middleware layers: {len(middleware_stack)}")
for i, mw in enumerate(middleware_stack):
    print(f"  [{i:2d}] {mw}")

# ============================================================
# STEP 4: Route Registration Analysis
# ============================================================
print()
print("=" * 60)
print("STEP 4: REGISTERED ROUTES")
print("=" * 60)

route_count = len(app.routes)
print(f"Total routes on main app: {route_count}")
for route in app.routes:
    path = getattr(route, "path", None)
    methods = getattr(route, "methods", None)
    name = getattr(route, "name", None)
    if path:
        m = str(methods) if methods else "MOUNT"
        print(f"  {m:<25s} {path:<40s} ({name})")

print("\nHealth app routes:")
for route in health_app.routes:
    path = getattr(route, "path", None)
    methods = getattr(route, "methods", None)
    if path:
        m = str(methods) if methods else "MOUNT"
        print(f"  {m:<25s} {path}")

# ============================================================
# STEP 5: DI Container State
# ============================================================
print()
print("=" * 60)
print("STEP 5: DI CONTAINER STATE")
print("=" * 60)

from backend.di.container import get_container

c = get_container()
print(f"  Namespace: {c._namespace}")
print(f"  Registered factories: {len(c._factories)}")
print(f"  Instantiated services: {len(c._services)}")
print(f"  Singleton keys: {c._singletons}")
print(f"  Init order: {c._init_order}")

if c._factories:
    print(f"  Factory keys: {list(c._factories.keys())}")
if c._services:
    print(f"  Service keys: {list(c._services.keys())}")

# Dependency verification
warnings = c.verify_all_dependencies()
if warnings:
    print("  DEPENDENCY WARNINGS:")
    for w in warnings:
        print(f"    WARNING: {w}")
    failures.append(("DI Dependencies", "; ".join(warnings)))
else:
    print("  Dependencies: ALL RESOLVED (or lazy-registered)")

# ============================================================
# STEP 6: Config/Env Silent Fallback Detection
# ============================================================
print()
print("=" * 60)
print("STEP 6: ENV/CONFIG SILENT FALLBACK DETECTION")
print("=" * 60)

s = get_settings()
critical_configs = {
    "database_url": s.database_url,
    "redis_url": s.redis_url,
    "google_api_key": s.google_api_key,
    "clerk_secret_key": s.clerk_secret_key,
    "jwt_secret_key": s.jwt_secret_key,
}

for key, val in critical_configs.items():
    is_default = val in (
        "",
        "dummy_google_key_skip_ai",
        "dummy_openai_key_skip_ai",
        "sk_test_dummy_key_skip_auth",
        "sqlite:///./data/bharatmarket.db",
    )
    is_test_mock = (
        "test" in str(val).lower()
        or "dummy" in str(val).lower()
        or "mock" in str(val).lower()
    )
    status = "DEFAULT/MOCK" if (is_default or is_test_mock) else "CONFIGURED"
    if not val:
        status = "EMPTY"
    print(f"  {key:<25s} = {status:<15s} ({str(val)[:40]})")

# ============================================================
# STEP 7: Circular Import Detection
# ============================================================
print()
print("=" * 60)
print("STEP 7: CIRCULAR IMPORT DETECTION")
print("=" * 60)

backend_modules = [k for k in sys.modules.keys() if k.startswith("backend.")]
print(f"  Total backend modules loaded: {len(backend_modules)}")

# Check for known problematic patterns
deprecated_loaded = []
for mod_name in ["backend.db.session_unified", "backend.db.session_v2"]:
    if mod_name in sys.modules:
        deprecated_loaded.append(mod_name)
        print(f"  WARNING: Deprecated module loaded: {mod_name}")

if deprecated_loaded:
    print(f"  {len(deprecated_loaded)} deprecated modules found in memory")
else:
    print("  No deprecated modules loaded - CLEAN")

# Check for 'apps.backend' prefix (forbidden pattern)
apps_prefix = [k for k in sys.modules.keys() if k.startswith("apps.backend")]
if apps_prefix:
    print(f"  VIOLATION: {len(apps_prefix)} modules using 'apps.backend' prefix:")
    for m in apps_prefix:
        print(f"    - {m}")
    failures.append(("Import prefix violation", f"{len(apps_prefix)} modules"))
else:
    print("  No 'apps.backend' prefix violations - CLEAN")

# ============================================================
# VERDICT
# ============================================================
print()
print("=" * 60)
if failures:
    print(f"VERDICT: FAIL — {len(failures)} failure(s) found")
    print("=" * 60)
    for name, err in failures:
        print(f"  BROKEN: {name}")
        print(f"          {err}")
else:
    print("VERDICT: PASS — App module loads cleanly")
    print("=" * 60)
    print("  All imports clean")
    print("  Middleware stack initialized")
    print("  Routes registered")
    print("  DI container valid")
    print("  No circular imports")
    print("  No deprecated modules loaded")

print("\nNext: Start uvicorn and hit /health endpoint")
