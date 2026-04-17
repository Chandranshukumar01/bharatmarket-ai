# 05 — UNIT TEST PROTOCOL

> **Version**: 1.0.0  
> **Status**: 🟢 ACTIVE  
> **Scope**: Backend Unit Testing (`tests/unit/*`)  
> **Last Updated**: 2026-04-17  

---

## 1. Technical Standards (2026 Industrial FastAPI)

### 1.1 Async-First Testing
*   **Mandatory Pattern**: Use `httpx.AsyncClient` + `httpx.ASGITransport(app=app)`.
*   **Rationale**: Ensures true async lifecycle management, proper DB transaction handling, and background task visibility.
*   **Standard Hook**:
    ```python
    @pytest_asyncio.fixture
    async def client():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            yield client
    ```

### 1.2 Event Loop Management
*   **Fixture**: Every unit test suite must have an `anyio_backend` fixture defined as `"asyncio"`.
*   **Safety**: Use `@pytest.mark.anyio` (preferred) or `@pytest.mark.asyncio`.
*   **Cleanup**: Background tasks spawned during tests must be awaited or explicitly cancelled to prevent event loop "hangs".

### 1.3 Restricted `TestClient` Usage
*   **Rule**: `TestClient` (Sync) is permitted ONLY for pure logic tests where NO async dependencies, database calls, or middleware are involved.
*   **Default**: When in doubt, use `AsyncClient`.

---

## 2. Test Design & Quality

### 2.1 Atomic Behaviors
*   **Rule**: One behavior per test function.
*   **Structure**: Use a class-based hierarchy for readability:
    *   `TestSuccessCases`: Happy path scenarios.
    *   `TestFailureCases`: Expected error paths (400, 401, 403, 404, 500).
    *   `TestEdgeCases`: Boundary values, empty lists, extreme strings.
    *   `TestSecurity`: Authentication/Authorization bypass attempts.

### 2.2 Deterministic Mocking
*   **Async Mocks**: Use `new_callable=AsyncMock` for all internal async dependencies.
*   **Side Effects**: Use `side_effect` for simulating error modes (e.g., `PredictionServiceError`).
*   **Cleanup**: Mocks should be contained within `with patch(...)` blocks or handled via fixtures to prevent leakage.

### 2.3 Idempotency & State
*   **Auto-Cleaning**: Use the `clean_cache` autouse fixture to ensure Redis/L1 cache state never leaks between tests.
*   **No DB Persistence**: Unit tests must NEVER write to a real database. Use mocks for repository layers.

---

## 3. Deduplication Protocol ("The Great Merge")

### 3.1 The Invariant
> **"Every deleted test must map to a preserved assertion in the master file."**

### 3.2 Merge Verification Checklist
Before deleting a redundant file (e.g., `*_critical.py`), verify the master file covers:
- `[ ]` All HTTP Status Codes (Success & Error).
- `[ ]` All JSON schema validation edge cases.
- `[ ]` All Business Rule exceptions (422 validation guards).
- `[ ]` All Security/Consent flows (DPDPA, RBAC).
- `[ ]` All external service failure modes (500/Circuit Breakers).

### 3.3 Name Uniqueness
*   **Pattern**: `test_<method>_<scenario>_<expected_result>`
*   **Example**: `test_predict_festival_invalid_city_returns_422`

---

## 4. Coverage Requirements

| Target Area | Required Coverage | Enforcement |
|-------------|-------------------|-------------|
| **Global Backend** | 80% | CI Gate |
| **API Routes** (`api/routes/*`) | 95% | Manual Review |
| **Core Business Logic** | 100% | Mandatory |

---

## 5. Signal Verification (Mutation)

To verify test suite quality after a merge:
1.  **Inject Fault**: Intentionally break the code (e.g., return `403` instead of `401`).
2.  **Run Tests**: Verify that at least one unit test fails.
3.  **Revert**: If no test fails, the test suite has **zero signal** and must be improved.
