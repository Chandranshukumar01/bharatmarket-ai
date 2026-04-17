# 02_EXECUTION_PROTOCOL — 10-PHASE DETERMINISTIC PROCESS

## EXECUTION FLOW
PHASE 1: EXTRACTION → PHASE 2: NORMALIZATION → PHASE 3: FUNCTION MAPPING → PHASE 4: INPUT SPACE → PHASE 5: ASSERTION ANALYSIS → PHASE 6: COVERAGE → PHASE 7: DUPLICATE DETECTION → PHASE 8: CONFLICT DETECTION → PHASE 9: SCORING → PHASE 10: VERIFICATION

## PHASE 1: TEST EXTRACTION
Extract EXACT values from test code:
- TEST_ID: function name
- FILE_PATH: relative path
- FUNCTION_UNDER_TEST: from mock.patch or calls
- INPUT_VECTOR: exact literals (NO inference)
- FIXTURES: from function parameters
- MOCKS: @mock.patch paths
- ASSERTIONS: raw assert strings
- EXPECTED_OUTPUT: from assertion RHS
- EXCEPTION_TYPE: from pytest.raises
- SIDE_EFFECTS: from mock side_effect

## PHASE 2: NORMALIZATION
Convert to canonical JSON form with fields: test_id, function, input_vector, fixtures, mocks, assertions, expected_output, exception_type, side_effects, coverage_target

## PHASE 3: FUNCTION MAPPING
Group tests by function. Count total_tests and unique_inputs per function.

## PHASE 4: INPUT SPACE
Compute SHA256 hash of each input_vector. Group tests by hash. Count unique inputs.

## PHASE 5: ASSERTION ANALYSIS
Compute SHA256 hash of assertion list. Detect EXACT/SUBSET/DIFFERENT patterns.

## PHASE 6: COVERAGE EXTRACTION
Read .coverage file (SQLite). Map lines and branches to tests. If unavailable: "UNKNOWN"

## PHASE 7: DUPLICATE DETECTION
DUPLICATE if: same function AND same input_vector (exact) AND same fixtures AND (same assertions OR subset assertions)

## PHASE 8: CONFLICT DETECTION
CONFLICT if: same input BUT different expected_output AND not subset assertions

## PHASE 9: VALUE SCORING
SCORE = +5 (unique input) +5 (new branch) +3 (new assertion) +2 (unique fixtures) -10 (duplicate)

## PHASE 10: VERIFICATION
Re-check: input match? assertion valid? coverage verified? IF NO → MARK INVALID

## OUTPUT FILES (6 JSON files per test module)
1. FUNCTION_MAP.json - Function coverage index
2. INPUT_SPACE.json - Input vectors per function
3. TEST_MATRIX.json - Atomic test data
4. COVERAGE_MAP.json - Line/branch coverage
5. ASSERTION_MAP.json - Assertion patterns
6. DUPLICATE_INDEX.json - Duplicate clusters
7. CONFLICT_INDEX.json - Same input, diff output
8. VALUE_SCORE.json - Computed scores

## DETERMINISTIC FORMULAS
- EXACT MATCH: identical values, hash match
- SUBSET: A all elements in B, A.length < B.length
- HASH: SHA256(sorted_json(value))
- UNKNOWN: use when data not available

LOCKED: 2026-04-17
