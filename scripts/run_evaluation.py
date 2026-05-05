from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean
from typing import Any, Dict, List, Tuple

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))

from apps.backend.services.evaluation import compare_campaign_to_experts, load_expert_campaigns
OUTPUT_PATH = ROOT / "data" / "evaluation" / "baseline.json"


def _normalize_key(value: str) -> str:
    return (value or "").strip().lower()


def _normalize_festival(value: str) -> str:
    festival_key = _normalize_key(value)
    return festival_key.split("_")[0] if festival_key else festival_key


def _bucket_key(example: Dict[str, Any]) -> Tuple[str, str, str, str]:
    return (
        _normalize_key(example.get("city", "")),
        _normalize_festival(example.get("festival", "")),
        _normalize_key(example.get("business_type", "")),
        _normalize_key(example.get("language", "")),
    )


def main() -> int:
    examples = load_expert_campaigns()
    if not examples:
        print("No expert campaigns found. Add data/ground_truth/expert_campaigns.jsonl first.")
        return 1

    bucket_counts: Dict[Tuple[str, str, str, str], int] = {}
    for example in examples:
        key = _bucket_key(example)
        bucket_counts[key] = bucket_counts.get(key, 0) + 1

    similarity_scores: List[float] = []
    cultural_scores: List[float] = []
    low_similarity: List[Dict[str, Any]] = []
    per_example: List[Dict[str, Any]] = []

    for example in examples:
        key = _bucket_key(example)
        exclude_id = example.get("id") if bucket_counts.get(key, 0) > 1 else None
        result = compare_campaign_to_experts(
            text=str(example.get("text", "")),
            city=example.get("city", ""),
            festival=example.get("festival", ""),
            business_type=example.get("business_type", ""),
            language=example.get("language", ""),
            expert_examples=examples,
            exclude_id=exclude_id,
        )

        similarity = float(result.get("similarity_score", 0.0))
        cultural = float(result.get("cultural_safety", {}).get("score", 0.0))
        similarity_scores.append(similarity)
        cultural_scores.append(cultural)

        entry = {
            "id": example.get("id"),
            "city": example.get("city"),
            "festival": example.get("festival"),
            "business_type": example.get("business_type"),
            "language": example.get("language"),
            "similarity_score": similarity,
            "cultural_score": cultural,
            "warnings": result.get("warnings", []),
        }
        per_example.append(entry)

        if similarity < 0.6:
            low_similarity.append(entry)

    avg_similarity = round(mean(similarity_scores), 3) if similarity_scores else 0.0
    avg_cultural = round(mean(cultural_scores), 3) if cultural_scores else 0.0

    summary = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "total_examples": len(examples),
        "avg_similarity": avg_similarity,
        "avg_cultural_safety": avg_cultural,
        "min_similarity": round(min(similarity_scores), 3) if similarity_scores else 0.0,
        "max_similarity": round(max(similarity_scores), 3) if similarity_scores else 0.0,
        "low_similarity_count": len(low_similarity),
        "low_similarity_examples": low_similarity,
        "per_example": per_example,
    }

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    print("Baseline evaluation complete.")
    print(f"Saved results to: {OUTPUT_PATH}")
    print(f"Total examples: {summary['total_examples']}")
    print(f"Avg similarity: {summary['avg_similarity']}")
    print(f"Avg cultural safety: {summary['avg_cultural_safety']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
