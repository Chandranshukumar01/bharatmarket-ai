# 01_SCHEMA_DEFINITION — JSON SCHEMAS FOR TEST INTELLIGENCE
## SCHEMA VERSION: 1.0.0

---

## SCHEMA 1: FUNCTION_MAP.json

**Purpose**: Index all functions under test and their test coverage

```json
{
  "module": "string (e.g., 'api', 'domain')",
  "file_path": "string (relative path to test file)",
  "functions": [
    {
      "function_name": "string",
      "source_file": "string (path to source)",
      "total_tests": "integer",
      "test_ids": ["string array"],
      "location": {
        "line_start": "integer",
        "line_end": "integer"
      }
    }
  ]
}
```

---

## SCHEMA 2: INPUT_SPACE.json

**Purpose**: Map all unique input vectors to their tests

```json
{
  "function": "string",
  "inputs": [
    {
      "input_vector": "object (exact values)",
      "tests": ["string array (test_ids)"],
      "hash": "string (SHA256 of input_vector)",
      "count": "integer"
    }
  ],
  "unique_inputs": "integer",
  "total_tests": "integer"
}
```

---

## SCHEMA 3: TEST_MATRIX.json

**Purpose**: Atomic truth for each test - canonical form

```json
{
  "file_path": "string",
  "module": "string",
  "tests": [
    {
      "test_id": "string",
      "function": "string",
      "line_number": "integer",
      "input_vector": "object",
      "fixtures": ["string array"],
      "mocks": ["string array (patch paths)"],
      "assertions": ["string array (raw code)"],
      "expected_output": "any or object",
      "exception_type": "string or null",
      "side_effects": ["string array"],
      "coverage_target": ["string array (line/branch ids)"]
    }
  ]
}
```

---

## SCHEMA 4: COVERAGE_MAP.json

**Purpose**: Line-level and branch-level coverage mapping

```json
{
  "function": "string",
  "source_file": "string",
  "coverage": {
    "type": "string (function/branch/statement)",
    "lines": ["integer array"],
    "branches": ["string array (branch ids)"],
    "percentage": "number or UNKNOWN"
  },
  "test_mapping": {
    "test_id": ["line/branch ids covered by this test"]
  }
}
```

---

## SCHEMA 5: ASSERTION_MAP.json

**Purpose**: Pattern detection for duplicate/subset detection

```json
{
  "function": "string",
  "patterns": [
    {
      "pattern_id": "string (e.g., 'P1')",
      "assertions": ["string array"],
      "hash": "string (SHA256 of assertions)"
    }
  ],
  "mapping": {
    "test_id": "pattern_id"
  }
}
```

---

## SCHEMA 6: DUPLICATE_INDEX.json

**Purpose**: Clustered duplicate test groups

```json
{
  "clusters": [
    {
      "cluster_id": "string (e.g., 'D1')",
      "function": "string",
      "tests": ["string array (test_ids)"],
      "type": "string (EXACT/SUBSET/REDUNDANT)",
      "reason": "string (explanation)",
      "recommended_action": "string (KEEP/MERGE/DELETE)"
    }
  ],
  "total_clusters": "integer",
  "tests_in_clusters": "integer"
}
```

---

## SCHEMA 7: CONFLICT_INDEX.json

**Purpose**: Same input, different expected output

```json
{
  "conflicts": [
    {
      "conflict_id": "string",
      "function": "string",
      "input_vector_hash": "string",
      "tests": [
        {
          "test_id": "string",
          "expected_output": "any",
          "assertions": ["string array"]
        }
      ],
      "severity": "string (CRITICAL/HIGH/MEDIUM)"
    }
  ]
}
```

---

## SCHEMA 8: VALUE_SCORE.json

**Purpose**: Computed value score for each test

```json
{
  "scores": [
    {
      "test_id": "string",
      "function": "string",
      "score": "integer",
      "breakdown": {
        "unique_input": "boolean (+5 if true)",
        "new_branch": "boolean (+5 if true)",
        "new_assertion": "boolean (+3 if true)",
        "duplicate": "boolean (-10 if true)"
      }
    }
  ]
}
```

---

## VALUE TYPES REFERENCE

| Field | Type | Example | Unknown Value |
|-------|------|---------|---------------|
| test_id | string | "test_privacy_valid_user" | "UNKNOWN" |
| function | string | "get_privacy_settings" | "UNKNOWN" |
| input_vector | object | {"user_id": 1} | {} |
| fixtures | array | ["db_mock"] | [] |
| mocks | array | ["path.to.func"] | [] |
| assertions | array | ["assert x == 1"] | [] |
| line_number | integer | 45 | -1 |
| hash | string | "a1b2c3..." | "UNKNOWN" |
| percentage | number | 85.5 | "UNKNOWN" |

---

## VALIDATION RULES

1. **test_id** MUST match function name in test file
2. **hash** MUST be SHA256 of canonical JSON (sorted keys)
3. **input_vector** MUST be extractable from test code
4. **assertions** MUST be raw strings from assert statements
5. **No field** may be null (use "UNKNOWN", [], {}, or -1)

---

**LOCKED**: 2026-04-17
