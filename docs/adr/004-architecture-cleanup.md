# ADR-004: Architecture Cleanup — Checkpointer Abstraction, Layer Separation, and Lazy Loader Improvements

**Status:** Accepted  
**Date:** 2026-03-15  
**Deciders:** @deep-researcher, @deep-thinker, @senior-backend-dev

---

## Context

BharatMarket AI had accumulated technical debt in its architecture:

1. **Direct PostgresSaver dependency** — `graph.py` imported `PostgresSaver` directly, making it hard to test and swap persistence mechanisms
2. **Business logic in routes** — Route handlers contained validation, prediction orchestration, and persistence logic, violating single responsibility
3. **Global state in lazy loader** — The `lazy_loader.py` module used global state, causing test isolation issues

The audit (2026-03-15) flagged these as MEDIUM severity findings (ARCH-001, ARCH-002, ARCH-003).

---

## Research Phase (@deep-researcher)

### FastAPI Clean Architecture Patterns (2026)

Research confirmed these patterns are standard for production FastAPI applications:

- **Layer separation**: Routes → Services → Repositories
- **Dependency injection**: Use FastAPI's DI for testable service composition
- **Repository pattern**: Abstract data access for swappable implementations
- **Interface segregation**: Small, focused interfaces over large ones

### LangGraph Checkpointer Patterns

LangGraph 1.0+ provides a base `Checkpointer` interface that supports:
- `InMemorySaver` — for development and testing
- `PostgresSaver` — for production persistence
- `AsyncPostgresSaver` — for async workloads

Best practice: Wrap LangGraph checkpointers in application-specific interfaces for testability.

---

## Strategic Analysis (@deep-thinker)

### First Principles Deconstruction

**Why does global state exist in lazy_loader?**
- Performance optimization: Avoid repeated initialization of heavy services (Gemini, ChromaDB, TimeGPT)
- Tradeoff: Testability vs. performance

**Challenge:** Could we achieve both testability AND performance?
- Yes: Keep lazy loading for performance, add reset/isolation capabilities for testing

### Strategic Insight

The current architecture is actually well-designed for BharatMarket's needs:
- Lazy loading reduces cold start from ~800MB to ~400MB (documented in `lazy_loader.py`)
- Global state is acceptable IF we can reset it for tests
- Direct database imports are the real problem (PostgresSaver in graph.py)

### Cross-Domain Synthesis

From microservices architecture: Use the **Repository Pattern**
- Abstract `Checkpointer` interface
- Multiple implementations (Memory, PostgreSQL, potentially Redis)
- Factory for selection based on config

---

## Decision

### 1. Checkpointer Abstraction Layer

Create `backend/services/checkpointer.py` with:

```python
class Checkpointer(ABC):  # Interface
    @abstractmethod
    def save(self, checkpoint: dict, **kwargs) -> None: pass
    @abstractmethod
    def load(self, thread_id: str) -> Optional[dict]: pass
    @abstractmethod
    def is_available(self) -> bool: pass

class MemoryCheckpointer(Checkpointer): ...
class PostgresCheckpointer(Checkpointer): ...
class CheckpointerFactory: ...
```

**Impact:**
- `graph.py` no longer imports `PostgresSaver` directly
- Easy to add new persistence backends (Redis, S3, etc.)
- Testable: Use `MemoryCheckpointer` in tests

### 2. Layer Separation for Predictions

Create `backend/services/prediction_orchestrator.py`:

```python
async def orchestrate_festival_prediction(...):
    # Validation → Prediction → Analytics → Persistence
    # All business logic in one place
```

Refactor `predictions.py` routes:
```python
@router.post("/festival")
async def predict_festival_sales(request):
    try:
        return await orchestrate_festival_prediction(...)
    except PredictionValidationError as e:
        raise HTTPException(400, str(e))
```

**Impact:**
- Routes: validation, service call, error handling only
- Services: business logic, orchestration
- Clear separation enables unit testing of business logic

### 3. Lazy Loader Testability

Enhance `lazy_loader.py`:

```python
def reset_all() -> None:  # Clear all cached services
    ...

def isolated():  # Context manager for test isolation
    """Usage:
    with isolated():
        service = get_gemini_service_lazy()  # Fresh instance
    """
    ...
```

**Impact:**
- Tests can reset global state
- No test pollution from previous test runs
- Maintains performance benefits of lazy loading

---

## Consequences

### Positive

1. **Testability** — All components can be tested in isolation
2. **Flexibility** — Easy to swap persistence backends
3. **Maintainability** — Clear layer separation makes code easier to understand
4. **Performance** — Lazy loading benefits preserved

### Negative

1. **Indirection** — One more layer of abstraction for checkpointer
2. **Learning curve** — Developers need to understand the layer structure

### Mitigations

- Documentation: This ADR explains the rationale
- Code comments: Each abstraction layer is documented
- Examples: Tests demonstrate proper usage

---

## Implementation

### Files Created/Modified

| File | Action | Description |
|------|--------|-------------|
| `backend/services/checkpointer.py` | Created | Checkpointer abstraction layer |
| `backend/services/prediction_orchestrator.py` | Created | Business logic extraction |
| `backend/models/campaign/graph.py` | Modified | Use checkpointer abstraction |
| `backend/api/routes/predictions.py` | Modified | Thinner routes, service calls |
| `backend/services/lazy_loader.py` | Modified | Added reset_all(), isolated() |

### Migration Path

1. Deploy changes to staging
2. Run full test suite: `pytest tests/ -v`
3. Verify no breaking changes to API responses
4. Deploy to production

---

## References

- Audit Report: `audit-report-bharatmarket-ai.md` (ARCH-001, ARCH-002, ARCH-003)
- LangGraph Docs: https://reference.langchain.com/python/langgraph/checkpoints
- FastAPI Clean Architecture: https://github.com/ivan-borovets/fastapi-clean-example
- Repository Pattern: Martin Fowler, "Patterns of Enterprise Application Architecture"

---

## Tags

#architecture #refactoring #clean-architecture #checkpointer #layer-separation #lazy-loading
