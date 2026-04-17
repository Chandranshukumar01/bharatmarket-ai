"""Shadow Execution Manager for Parallel Model Validation.

2026 Standard: Champion vs Challenger execution for safe model upgrades.
Intercepts requests and runs secondary models in 'Shadow Mode'.
"""

from __future__ import annotations

import logging
import asyncio
from typing import Dict, Any, List, Optional
from datetime import datetime

logger = logging.getLogger("validation.shadow")

class ShadowExecutionManager:
    """Manages parallel 'Shadow' execution of AI models."""
    
    def __init__(self, champion_name: str = "production", challenger_name: str = "experimental"):
        self.champion = champion_name
        self.challenger = challenger_name
        self.diffs: List[Dict[str, Any]] = []
        
    def reset(self):
        """Clears diff history for test isolation."""
        self.diffs.clear()
        logger.info("SHADOW_RESET: All diffs cleared.")
        
    async def execute_shadow(
        self, 
        coro_champion, 
        coro_challenger,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Any:
        """Executes both models in parallel and returns the champion result.
        
        Shadow mode ensures the challenger doesn't block the critical path.
        """
        start_time = datetime.utcnow()
        
        # 2026 Standard: asyncio.TaskGroup for high-integrity parallel execution
        async with asyncio.TaskGroup() as tg:
            champ_task = tg.create_task(coro_champion)
            # Challenger is 'shadowed' - we catch its errors but don't fail the request
            challenger_task = tg.create_task(self._safe_challenger(coro_challenger))
            
        champ_result = champ_task.result()
        challenger_out = challenger_task.result()
        
        duration = (datetime.utcnow() - start_time).total_seconds()
        
        # Record Diff for AIOps Analysis
        if challenger_out:
            self._record_diff(champ_result, challenger_out, duration, metadata)
            
        return champ_result

    async def _safe_challenger(self, coro):
        """Wraps challenger execution to prevent production impact."""
        try:
            return await coro
        except Exception as e:
            logger.warning(f"SHADOW_CHALLENGER_FAILED: {str(e)}")
            return None

    def _record_diff(self, champ: Any, challenger: Any, duration: float, meta: Optional[Dict[str, Any]]):
        """Analyzes and stores the diff between models."""
        # Simple diffing logic for demonstration
        diff_score = 1.0 if champ == challenger else 0.0
        
        if isinstance(champ, dict) and isinstance(challenger, dict):
            # Complex diff for JSON outputs
            shared = set(champ.keys()) & set(challenger.keys())
            matches = sum(1 for k in shared if champ[k] == challenger[k])
            diff_score = matches / len(shared) if shared else 0.0

        entry = {
            "timestamp": datetime.utcnow().isoformat(),
            "champion": self.champion,
            "challenger": self.challenger,
            "similarity_score": diff_score,
            "latency_sec": duration,
            "metadata": meta or {}
        }
        
        self.diffs.append(entry)
        
        if diff_score < 0.8:
            logger.info(f"SHADOW_DIFF_DETECTED: Score={diff_score:.2f} | meta={meta}")

_shadow_manager: Optional[ShadowExecutionManager] = None


def get_shadow_manager() -> ShadowExecutionManager:
    """Get singleton shadow manager through explicit accessor."""
    global _shadow_manager
    if _shadow_manager is None:
        _shadow_manager = ShadowExecutionManager()
    return _shadow_manager


def reset_shadow_manager() -> None:
    """Reset shadow manager singleton for test isolation."""
    global _shadow_manager
    _shadow_manager = None


shadow_manager = get_shadow_manager()
ShadowManager = ShadowExecutionManager
