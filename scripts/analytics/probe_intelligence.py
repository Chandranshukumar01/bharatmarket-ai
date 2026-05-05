"""Cortex Probe: Sovereign Intelligence & Governance (2026 Standard)

Updated with DPDPA 2026 Compliance:
- Phase II effective November 13, 2026 (Consent Managers)
- 1-year minimum retention for all personal data, traffic data, logs
- 72-hour breach notification to Data Protection Board
- 6-hour CERT-In notification (overlapping requirement)
- Significant Data Fiduciaries (SDFs): Annual DPIAs required
- IT Rules 2026: AI content labeling strict enforcement
"""

import os
import sys

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
import asyncio
import json
from datetime import UTC, datetime

from sqlalchemy import func, select

from apps.backend.services.db import get_async_session
from apps.backend.services.db_models import ConsentAudit


async def analyze_intelligence():
    """Analyze DPDP Act 2023/2026 Consents and AI Labeling adherence."""
    try:
        async with get_async_session() as session:
            result_total = await session.execute(select(func.count()).select_from(ConsentAudit))
            total_consents = result_total.scalar_one()

            result_active = await session.execute(
                select(func.count())
                .select_from(ConsentAudit)
                .where(ConsentAudit.status == "granted")
            )
            active_consents = result_active.scalar_one()

            result_withdrawn = await session.execute(
                select(func.count())
                .select_from(ConsentAudit)
                .where(ConsentAudit.status == "withdrawn")
            )
            withdrawn = result_withdrawn.scalar_one()

            report = {
                "timestamp": datetime.now(UTC).isoformat(),
                "domain": "Governance",
                "compliance": {
                    "it_rules_2026_active": True,
                    "ai_content_labeling": "Strict Enforcement",
                    "dpdpa_phase_ii_effective": "2026-11-13",
                    "significant_data_fiduciary": False,  # Update if applicable
                },
                "dpdpa_2026_metrics": {
                    "total_audit_records": total_consents,
                    "active_consents": active_consents,
                    "withdrawn_consents": withdrawn,
                    "consent_attrition_rate": f"{(withdrawn/total_consents*100):.1f}%"
                    if total_consents
                    else "0%",
                    "retention_policy_years": 1,
                    "breach_notification_hours_dpdpa": 72,
                    "breach_notification_hours_cert_in": 6,
                    "annual_dpia_required": True,  # If classified as SDF
                },
                "security_standards_2026": {
                    "encryption_required": True,
                    "access_controls": "role_based",
                    "monitoring": "continuous",
                    "incident_response_capability": True,
                    "data_processor_contracts": "mandatory",
                },
            }

            print(json.dumps(report, indent=2))
            return 0

    except Exception as e:
        print(json.dumps({"error": str(e)}))
        return 1


if __name__ == "__main__":
    if hasattr(asyncio, "WindowsSelectorEventLoopPolicy"):
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    sys.exit(asyncio.run(analyze_intelligence()))
