# Current Issues Log

This file tracks known bugs and issues to be resolved systematically.

| ID | Module Affected | Description | Repro Steps | Status | Notes |
|----|-----------------|-------------|-------------|--------|-------|
| 1 | `utils/async_singleflight.py` | Distributed coalescing assert failure | Under load testing | Open | Debugging distributed coalescing locks, mentioned in recent convo. |
| 2 | `tests/test_coverage_definitive.py` | Test suite deduplication issues | Run test suite | Open | Need to finalize the test suite. |

## Workflow for adding issues:
1. Document the exact module.
2. Provide reproducible steps.
3. Formulate a hypothesis before execution.
4. Mark status: Open / In Progress / Testing / Fixed.
