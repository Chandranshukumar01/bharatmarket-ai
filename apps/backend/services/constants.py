"""
Shared constants — single source of truth.
Never hardcode these values elsewhere.

Created as part of Step 2g fix plan.
Decision log:
  D4 = 30 days (SLA_GRIEVANCE_USER_DAYS)
  D3 = 90% (COVERAGE_THRESHOLD)
"""

# DPDPA compliance
SLA_GRIEVANCE_USER_DAYS = 30       # D4 decision: 30 days, user-facing
SLA_GRIEVANCE_INTERNAL_DAYS = 30   # Internal alerting — matches user-facing
CONSENT_DEFAULT_EXPIRY_DAYS = 365

# Data retention
DATA_RETENTION_DAYS = 30
SECONDS_PER_DAY = 86_400
DATA_RETENTION_SECONDS = SECONDS_PER_DAY * DATA_RETENTION_DAYS

# Attribution
ATTRIBUTION_HALF_LIFE_DAYS = 7

# Coverage
COVERAGE_THRESHOLD = 90

# Audit log event names — single source of truth
# Tests must match these. Implementation must use these.
LOG_DATA_CORRECTED = "DATA_CORRECTED"
LOG_DATA_ERASED = "DATA_ERASED"
LOG_GRIEVANCE_FILED = "GRIEVANCE_FILED"
LOG_GRIEVANCE_STORED = "GRIEVANCE_STORED"
LOG_CONSENT_REQUESTED = "CONSENT_REQUESTED"
LOG_CONSENT_GRANTED = "CONSENT_GRANTED"
LOG_CONSENT_WITHDRAWN = "CONSENT_WITHDRAWN"

# Log format: structured key=value for machine parsing
LOG_FORMAT_CORRECTION = "{event}: user={user_id}, fields={fields}"
LOG_FORMAT_ERASURE = "{event}: user={user_id}"
LOG_FORMAT_GRIEVANCE = "{event}: user={user_id}, id={ref_id}, deadline={deadline}"
LOG_FORMAT_CONSENT = "{event}: user={user_id}, purpose={purpose}"
