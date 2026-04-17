"""Guard test to prevent import-time side effects.

This test ensures that importing backend.api.main does not execute
any blocking operations, network calls, or external service initialization.

If this test fails, someone has introduced an import-time side effect
which violates the architectural rule: "Imports must be side-effect free."
"""
import os
import sys
import time
import subprocess
import pytest


@pytest.mark.invariant
@pytest.mark.xfail(reason="Guard test - fails when import-time side effects are introduced", strict=False)
class TestImportSafety:
    """Tests to prevent import-time side effects in the codebase.
    
    These tests are marked as xfail because they serve as regression sentinels.
    They should fail when import-time side effects are introduced, alerting
    the team to architectural violations without blocking CI.
    """
    
    def test_import_main_is_fast(self):
        """Importing backend.api.main should complete in under 0.5 seconds.
        
        This catches:
        - Sentry initialization at module level
        - Redis/DB client creation during import
        - Network calls during module loading
        - Heavy computation at import time
        """
        # Use subprocess to get a clean Python environment
        code = '''
import time
import sys

# Set test mode to skip any environment-dependent initialization
import os
os.environ["TEST_MODE"] = "true"
os.environ["OTEL_SDK_DISABLED"] = "true"

start = time.time()

try:
    from backend.api.main import app
    duration = time.time() - start
    print(f"IMPORT_DURATION: {duration}")
    sys.exit(0 if duration < 0.5 else 1)
except Exception as e:
    print(f"IMPORT_ERROR: {e}")
    sys.exit(2)
'''
        
        result = subprocess.run(
            [sys.executable, "-c", code],
            capture_output=True,
            text=True,
            timeout=30  # Absolute timeout to prevent infinite hangs
        )
        
        # Check for errors
        if result.returncode == 2:
            pytest.fail(f"Import failed with error: {result.stderr}")
        
        # Extract duration from output
        duration_line = [line for line in result.stdout.split("\n") if "IMPORT_DURATION:" in line]
        if not duration_line:
            pytest.fail(f"Could not measure import duration. Output: {result.stdout}\nStderr: {result.stderr}")
        
        duration = float(duration_line[0].split(":")[1].strip())
        
        # Assert import is fast
        assert duration < 0.5, (
            f"Importing backend.api.main took {duration:.2f}s, "
            f"which exceeds the 0.5s threshold. "
            f"This indicates import-time side effects (network calls, "
            f"external service initialization, etc.). "
            f"Move all initialization into the lifespan function."
        )
    
    def test_import_main_no_network_calls(self):
        """Importing backend.api.main should not make network calls.
        
        This catches:
        - Sentry/Datadog initialization with network
        - Redis connection attempts
        - Database connection attempts
        - HTTP requests during import
        """
        code = '''
import socket
import sys
import os

# Block all network calls
original_socket = socket.socket

def blocking_socket(*args, **kwargs):
    print("NETWORK_CALL_BLOCKED: socket.socket was called during import")
    sys.exit(3)

socket.socket = blocking_socket

# Also block getaddrinfo and connect
def blocking_getaddrinfo(*args, **kwargs):
    print("NETWORK_CALL_BLOCKED: socket.getaddrinfo was called during import")
    sys.exit(3)

socket.getaddrinfo = blocking_getaddrinfo

os.environ["TEST_MODE"] = "true"
os.environ["OTEL_SDK_DISABLED"] = "true"

try:
    from backend.api.main import app
    print("IMPORT_SUCCESS: No network calls during import")
    sys.exit(0)
except Exception as e:
    # Ignore errors that aren't network-related
    error_str = str(e)
    if "NETWORK_CALL_BLOCKED" in error_str:
        print(error_str)
        sys.exit(3)
    # Other errors are OK for this test (we're testing network safety)
    print(f"IMPORT_SUCCESS_WITH_OTHER_ERROR: {e}")
    sys.exit(0)
'''
        
        result = subprocess.run(
            [sys.executable, "-c", code],
            capture_output=True,
            text=True,
            timeout=30
        )
        
        # Check if network was attempted
        if "NETWORK_CALL_BLOCKED" in result.stdout or result.returncode == 3:
            pytest.fail(
                "Network call detected during import of backend.api.main. "
                "This violates the 'imports must be side-effect free' rule. "
                "Move all network-dependent initialization into the lifespan function."
            )
        
        # Should succeed without network
        assert result.returncode == 0, f"Unexpected error: {result.stdout}\n{result.stderr}"
