"""Base contract testing infrastructure.

Validates schema compatibility between domains.
AI systems fail more from data issues than code issues.
"""

import jsonschema
from typing import Dict, Any, List, Tuple


class ContractValidator:
    """Validates data contracts between system boundaries."""

    def __init__(self, schema: Dict[str, Any]):
        self.validator = jsonschema.Draft7Validator(schema)

    def validate(
        self, data: Dict[str, Any]
    ) -> Tuple[bool, List[jsonschema.ValidationError]]:
        """Returns (is_valid, list_of_errors)"""
        errors = list(self.validator.iter_errors(data))
        return len(errors) == 0, errors

    def assert_valid(self, data: Dict[str, Any], context: str = "") -> None:
        """Assert with descriptive error message."""
        is_valid, errors = self.validate(data)
        if not is_valid:
            error_msg = f"Contract violation in {context}:\n"
            for e in errors:
                error_msg += f"  - {e.message} at {list(e.path)}\n"
            raise AssertionError(error_msg)


# ============================================================================
# SCHEMA DEFINITIONS
# ============================================================================

CAMPAIGN_GENERATION_RESPONSE_SCHEMA = {
    "type": "object",
    "required": ["campaign_id", "content", "confidence"],
    "properties": {
        "campaign_id": {"type": "string"},
        "content": {"type": "string", "minLength": 100},
        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
        "targeting": {"type": "object"},
        "budget_allocation": {"type": "object"},
    },
}

PREDICTION_RESPONSE_SCHEMA = {
    "type": "object",
    "required": ["predicted_uplift", "confidence", "factors"],
    "properties": {
        "predicted_uplift": {"type": "number"},
        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
        "factors": {"type": "array", "items": {"type": "string"}},
        "cached": {"type": "boolean"},
        "degraded": {"type": "boolean"},
    },
}

CONSENT_RECORD_SCHEMA = {
    "type": "object",
    "required": ["consent_id", "user_id", "purpose", "status"],
    "properties": {
        "consent_id": {"type": "string", "minLength": 3, "maxLength": 64},
        "user_id": {"type": "string"},
        "purpose": {
            "enum": [
                "authentication",
                "campaign_generation",
                "analytics",
                "marketing",
                "third_party_sharing",
            ]
        },
        "status": {"enum": ["granted", "withdrawn", "expired", "pending"]},
        "granted_at": {"type": "string", "format": "date-time"},
        "expires_at": {"type": "string", "format": "date-time"},
        "audit_hash": {"type": "string", "pattern": "^[a-f0-9]{64}$"},
    },
}

CAMPAIGN_CREATED_EVENT_SCHEMA = {
    "type": "object",
    "required": ["event_type", "campaign_id", "timestamp", "payload"],
    "properties": {
        "event_type": {"const": "campaign_created"},
        "campaign_id": {"type": "string"},
        "timestamp": {"type": "string", "format": "date-time"},
        "payload": {
            "type": "object",
            "required": ["city", "business_type", "festival", "budget"],
            "properties": {
                "city": {"type": "string"},
                "business_type": {"type": "string"},
                "festival": {"type": "string"},
                "budget": {"type": "number"},
            },
        },
    },
}

PREDICTION_COMPLETED_EVENT_SCHEMA = {
    "type": "object",
    "required": ["event_type", "prediction_id", "timestamp", "result"],
    "properties": {
        "event_type": {"const": "prediction_completed"},
        "prediction_id": {"type": "string"},
        "timestamp": {"type": "string", "format": "date-time"},
        "result": {
            "type": "object",
            "required": ["predicted_uplift", "confidence"],
            "properties": {
                "predicted_uplift": {"type": "number"},
                "confidence": {"type": "number", "minimum": 0, "maximum": 1},
            },
        },
    },
}

ERROR_RESPONSE_SCHEMA = {
    "type": "object",
    "required": ["error", "code", "message"],
    "properties": {
        "error": {"type": "string"},
        "code": {"type": "string"},
        "message": {"type": "string"},
        "details": {"type": "object"},
        "request_id": {"type": "string"},
    },
}

# Pre-configured validators
VALIDATORS = {
    "campaign": ContractValidator(CAMPAIGN_GENERATION_RESPONSE_SCHEMA),
    "prediction": ContractValidator(PREDICTION_RESPONSE_SCHEMA),
    "consent": ContractValidator(CONSENT_RECORD_SCHEMA),
    "campaign_event": ContractValidator(CAMPAIGN_CREATED_EVENT_SCHEMA),
    "prediction_event": ContractValidator(PREDICTION_COMPLETED_EVENT_SCHEMA),
    "error": ContractValidator(ERROR_RESPONSE_SCHEMA),
}
