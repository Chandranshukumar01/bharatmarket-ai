# 00_GLOBAL_RULES.md — UNIT TEST INTELLIGENCE SYSTEM
## 🚨 ABSOLUTE NON-NEGOTIABLE RULES

### RULE 1: MEMORY DOC = ONLY SOURCE OF TRUTH
- All values MUST be extracted from actual test files
- NO external knowledge
- NO assumptions about behavior
- NO "typical" or "expected" values

### RULE 2: EXACT VALUES ONLY
- Input vectors: exact literals from test code
- Assertions: raw code strings, not interpretations
- Coverage: line numbers from .coverage file or "UNKNOWN"
- Expected outputs: exact return values or "UNKNOWN"

### RULE 3: NO ESTIMATION
- NO "approximately"
- NO "likely"
- NO "probably"
- NO percentage guesses
- IF NOT EXACTLY MEASURED → "UNKNOWN"

### RULE 4: NO GUESSING
- DO NOT infer missing inputs
- DO NOT complete partial information
- DO NOT assume default values
- DO NOT guess function behavior

### RULE 5: NO MISSING VALUES
- Every field MUST have a value
- Valid values: exact data | "UNKNOWN" | "N/A" | null
- Never leave field empty

### RULE 6: STRICT PHASE COMPLIANCE
MANDATORY SEQUENCE:
1. EXTRACTION → 2. NORMALIZATION → 3. MAPPING → 4. INPUT SPACE → 5. ASSERTION ANALYSIS → 6. COVERAGE → 7. DUPLICATE DETECTION → 8. CONFLICT DETECTION → 9. SCORING → 10. VERIFICATION

NEVER SKIP PHASE
NEVER REORDER PHASES

### RULE 7: VERIFICATION LOOP MANDATORY
Every result MUST be re-checked:
- Input vector exact match? YES/NO
- Assertion comparison valid? YES/NO
- Coverage data verified? YES/NO

IF ANY NO → MARK INVALID

### RULE 8: DETERMINISTIC OUTPUT
Same input → Same output, always.
No randomness. No variability. No "context-dependent" results.

### RULE 9: FAILURE MODE
IF CANNOT COMPLY WITH ANY RULE:
OUTPUT: `"ERROR: RULE_VIOLATION_<RULE_NUMBER>"`

---

## 🔒 DATA INTEGRITY CONTRACT

### Source Files
- ONLY analyze: `tests/unit/**/*.py`
- IGNORE: integration tests, e2e tests, `conftest.py`, `__init__.py`

### Output Format
- ONLY JSON for data files
- Markdown ONLY for rules/protocols
- NO summaries in data files
- NO interpretation in data files

### Value Extraction Rules
```
INPUT_VECTOR:
  - Extract from test function parameters
  - Extract from fixture return values
  - Extract from mock setup (call_args, return_value)
  - Format: {"param_name": exact_value, ...}

ASSERTIONS:
  - Extract raw assertion code line
  - Format: ["assert response.status_code == 200", ...]
  - NO simplification
  - NO interpretation

FIXTURES:
  - List fixture names only
  - Format: ["db_mock", "client", ...]

MOCKS:
  - List mock.patch paths
  - Format: ["backend.api.routes.privacy.get_db", ...]

EXPECTED_OUTPUT:
  - From mock return_value
  - From assertion right-hand side
  - Format: exact_value or "UNKNOWN"
```

---

## 📊 DETERMINISTIC FORMULAS

### DUPLICATE DETECTION FORMULA
```
TEST_A and TEST_B are DUPLICATE if:
  TEST_A.function == TEST_B.function
  AND TEST_A.input_vector == TEST_B.input_vector (exact match)
  AND TEST_A.fixtures == TEST_B.fixtures
  AND TEST_A.coverage_target == TEST_B.coverage_target
  AND (
    TEST_A.assertions == TEST_B.assertions (exact)
    OR TEST_A.assertions ⊂ TEST_B.assertions (subset)
    OR TEST_B.assertions ⊂ TEST_A.assertions (subset)
  )
```

### CONFLICT DETECTION FORMULA
```
TEST_A and TEST_B are CONFLICT if:
  TEST_A.function == TEST_B.function
  AND TEST_A.input_vector == TEST_B.input_vector
  AND TEST_A.expected_output != TEST_B.expected_output
  AND NOT (TEST_A.assertions ⊂ TEST_B.assertions OR TEST_B.assertions ⊂ TEST_A.assertions)
```

### VALUE SCORE FORMULA
```
VALUE_SCORE(TEST) =
  +5 if input_vector is unique for function
  +5 if coverage_target includes new branch
  +3 if assertion pattern is new
  +2 if fixture combination is unique
  -10 if marked as duplicate
```

---

## 🎯 EXECUTION MODES

### MODE 1: FULL_ANALYSIS
Run all 10 phases on complete test suite.
Output: Complete JSON files for all modules.

### MODE 2: SINGLE_FILE_ANALYSIS
Run all 10 phases on single test file.
Output: JSON files for that file only.

### MODE 3: INCREMENTAL_UPDATE
Update existing JSON with new test data.
Preserves existing analysis, adds new tests.

### MODE 4: DUPLICATE_SCAN_ONLY
Run phases 1, 7, 8, 10 only.
Fast detection of duplicates/conflicts.

---

## 🚫 PROHIBITED OPERATIONS

- NEVER modify test files
- NEVER delete existing JSON data (append only)
- NEVER use fuzzy matching
- NEVER use semantic similarity
- NEVER interpret business logic
- NEVER generate synthetic test data
- NEVER assume test intent

---

## ✅ VALIDATION CHECKLIST

Before marking complete:
- [ ] All 10 phases executed
- [ ] All values extracted from source
- [ ] No "UNKNOWN" where data exists
- [ ] Verification loop passed
- [ ] JSON schema validated
- [ ] No hallucinated values
- [ ] Exact string matches confirmed

---

## 🔧 ERROR CODES

| Code | Meaning | Action |
|------|---------|--------|
| RULE_VIOLATION_1 | Used external knowledge | Re-extract from source |
| RULE_VIOLATION_2 | Estimated instead of exact | Re-measure |
| RULE_VIOLATION_3 | Guessed missing value | Mark "UNKNOWN" |
| RULE_VIOLATION_6 | Skipped phase | Re-run full sequence |
| RULE_VIOLATION_7 | No verification loop | Add verification |
| EXTRACTION_FAILED | Cannot parse test file | Manual review |
| COVERAGE_UNAVAILABLE | No .coverage data | Run pytest --cov |
| SCHEMA_VIOLATION | JSON doesn't match schema | Fix structure |

---

**VERSION**: 1.0.0  
**LOCKED**: 2026-04-17  
**MUTATION**: Requires system admin approval
