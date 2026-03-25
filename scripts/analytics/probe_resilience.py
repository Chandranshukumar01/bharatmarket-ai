"""Cortex Probe: Resilience & Self-Healing Analysis (2026 Standard)"""

import sys
import os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
import json
import asyncio
from datetime import datetime
from sqlalchemy import select, func
from backend.services.db import get_async_session
from backend.services.db_models import HealIncident

async def analyze_resilience():
    """Analyze MTTSH and healing ratios."""
    try:
        async with get_async_session() as session:
            # 1. Total Incidents
            result_total = await session.execute(select(func.count()).select_from(HealIncident))
            total = result_total.scalar_one()
            
            # 2. Proactive (Healing) vs Reactive (Fallback)
            result_healing = await session.execute(select(func.count()).select_from(HealIncident).where(HealIncident.action_taken == 'heal'))
            healing_count = result_healing.scalar_one()
            
            result_fallback = await session.execute(select(func.count()).select_from(HealIncident).where(HealIncident.action_taken == 'fallback'))
            fallback_count = result_fallback.scalar_one()
            
            # 3. Success Rate
            result_success = await session.execute(select(func.count()).select_from(HealIncident).where(HealIncident.success == True))
            success_count = result_success.scalar_one()
            
            # 4. MTTSH Approximation
            result_incidents = await session.execute(select(HealIncident).order_by(HealIncident.created_at.asc()).limit(100))
            incidents = result_incidents.scalars().all()
            
            mttsh_seconds = None
            if len(incidents) > 1:
                deltas = []
                for i in range(1, len(incidents)):
                    delta = (incidents[i].created_at - incidents[i-1].created_at).total_seconds()
                    # Filter out massive gaps (days) which aren't the same incident
                    if delta < 3600: 
                        deltas.append(delta)
                if deltas:
                    mttsh_seconds = sum(deltas) / len(deltas)
            
            import datetime as dt
            report = {
                "timestamp": dt.datetime.now(dt.timezone.utc).replace(tzinfo=None).isoformat(),
                "domain": "Resilience",
                "metrics": {
                    "total_incidents": total,
                    "proactive_resolution_rate": f"{(healing_count/total*100):.1f}%" if total else "0%",
                    "fallback_rate": f"{(fallback_count/total*100):.1f}%" if total else "0%",
                    "healing_success_rate": f"{(success_count/total*100):.1f}%" if total else "0%",
                    "mttsh_seconds": round(mttsh_seconds, 2) if mttsh_seconds else None
                }
            }
            
            print(json.dumps(report, indent=2))
            return 0
            
    except Exception as e:
        print(json.dumps({"error": str(e)}))
        return 1

if __name__ == "__main__":
    if hasattr(asyncio, "WindowsSelectorEventLoopPolicy"):
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    sys.exit(asyncio.run(analyze_resilience()))
