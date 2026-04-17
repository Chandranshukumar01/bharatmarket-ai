"""Learning Store - System memory of past incidents and resolutions.

Enables pattern matching and self-improving decision making.
System gets smarter over time by learning from past incidents.
"""
from dataclasses import dataclass, asdict
from typing import List, Optional, Dict, Any
from datetime import datetime
import json
import hashlib
import os

from monitoring.causal_analyzer import QualitySignals, CausalReport


@dataclass
class IncidentPattern:
    """Pattern extracted from incident for matching."""
    drift_signature: str  # Hash of drift characteristics
    signal_fingerprint: str  # Key signal values
    root_cause: str
    resolution: str
    timestamp: datetime
    success: bool  # Did resolution work?
    version: Optional[str] = None


@dataclass
class LearningEntry:
    """Single learning entry."""
    pattern: IncidentPattern
    context: Dict[str, Any]
    effectiveness_score: float  # 0-1
    occurrence_count: int = 1  # How many times seen


class LearningStore:
    """System memory of past incidents and resolutions."""
    
    DEFAULT_STORAGE_PATH = "monitoring/learning_data.json"
    SIMILARITY_THRESHOLD = 0.85
    
    def __init__(self, storage_path: Optional[str] = None):
        self.storage_path = storage_path or self.DEFAULT_STORAGE_PATH
        self.entries: List[LearningEntry] = []
        self._ensure_dir()
        self._load()
    
    def _ensure_dir(self):
        """Ensure storage directory exists."""
        dir_path = os.path.dirname(self.storage_path)
        if dir_path and not os.path.exists(dir_path):
            os.makedirs(dir_path, exist_ok=True)
    
    def _load(self):
        """Load learning data from storage."""
        if not os.path.exists(self.storage_path):
            self.entries = []
            return
        
        try:
            with open(self.storage_path, 'r') as f:
                data = json.load(f)
                self.entries = [self._deserialize_entry(e) for e in data]
            print(f"📚 Loaded {len(self.entries)} learning entries")
        except (FileNotFoundError, json.JSONDecodeError) as e:
            print(f"⚠️ Could not load learning data: {e}")
            self.entries = []
    
    def _save(self):
        """Persist learning data."""
        try:
            with open(self.storage_path, 'w') as f:
                json.dump([self._serialize_entry(e) for e in self.entries], f, indent=2)
        except Exception as e:
            print(f"⚠️ Could not save learning data: {e}")
    
    async def record(
        self,
        signals: QualitySignals,
        causal: CausalReport,
        resolution: str,
        success: bool,
        version: Optional[str] = None
    ):
        """Record incident and resolution for future learning."""
        
        pattern = IncidentPattern(
            drift_signature=self._hash_drift(signals),
            signal_fingerprint=self._fingerprint_signals(signals),
            root_cause=causal.root_cause.name,
            resolution=resolution,
            timestamp=datetime.now(),
            success=success,
            version=version
        )
        
        # Check if similar pattern already exists
        existing = await self._find_exact_match(pattern)
        
        if existing:
            # Update existing entry
            existing.occurrence_count += 1
            # Update effectiveness score
            existing.effectiveness_score = (
                existing.effectiveness_score * (existing.occurrence_count - 1) +
                (1.0 if success else 0.0)
            ) / existing.occurrence_count
            print(f"📚 Updated pattern (count: {existing.occurrence_count}, score: {existing.effectiveness_score:.2f})")
        else:
            # Create new entry
            entry = LearningEntry(
                pattern=pattern,
                context={
                    "drift_value": signals.drift_value,
                    "slo_name": signals.slo_name,
                    "sample_size": signals.sample_size,
                },
                effectiveness_score=1.0 if success else 0.0,
                occurrence_count=1
            )
            self.entries.append(entry)
            print(f"📚 Learned: {causal.root_cause.name} → {resolution} (success={success})")
        
        self._save()
    
    async def _find_exact_match(self, pattern: IncidentPattern) -> Optional[LearningEntry]:
        """Find exact pattern match."""
        for entry in self.entries:
            if (entry.pattern.drift_signature == pattern.drift_signature and
                entry.pattern.root_cause == pattern.root_cause):
                return entry
        return None
    
    async def find_similar(
        self,
        signals: QualitySignals,
        threshold: Optional[float] = None
    ) -> Optional[LearningEntry]:
        """Find similar past incident."""
        
        threshold = threshold or self.SIMILARITY_THRESHOLD
        
        if not self.entries:
            return None
        
        current_fingerprint = self._fingerprint_signals(signals)
        
        # Find best match
        best_match = None
        best_score = 0.0
        
        for entry in self.entries:
            similarity = self._calculate_similarity(
                current_fingerprint,
                entry.pattern.signal_fingerprint
            )
            
            # Boost score for high-effectiveness entries
            effectiveness_boost = entry.effectiveness_score * 0.1
            adjusted_score = similarity + effectiveness_boost
            
            if similarity > threshold and adjusted_score > best_score:
                best_score = adjusted_score
                best_match = entry
        
        if best_match:
            print(f"🔍 Pattern match: {best_match.pattern.root_cause} "
                  f"(similarity: {best_score:.2f}, "
                  f"resolution: {best_match.pattern.resolution}, "
                  f"score: {best_match.effectiveness_score:.2f})")
        
        return best_match
    
    async def get_recommended_action(
        self,
        signals: QualitySignals,
        causal: CausalReport
    ) -> Optional[str]:
        """Get recommended action based on past incidents."""
        
        similar = await self.find_similar(signals)
        
        if not similar:
            return None
        
        # Only recommend if past resolution was successful
        if similar.effectiveness_score > 0.7 and similar.pattern.success:
            return similar.pattern.resolution
        
        # If resolution failed, suggest opposite or investigation
        if similar.effectiveness_score < 0.3 and not similar.pattern.success:
            if similar.pattern.resolution == "proceed":
                return "investigate"  # Failed proceed → investigate
            elif similar.pattern.resolution == "rollback":
                return "manual_review"  # Failed rollback → manual
        
        return None
    
    def get_learned_patterns(self, root_cause: Optional[str] = None) -> List[LearningEntry]:
        """Get learned patterns, optionally filtered by root cause."""
        if root_cause:
            return [e for e in self.entries if e.pattern.root_cause == root_cause]
        return self.entries
    
    def get_effectiveness_summary(self) -> Dict[str, Any]:
        """Get summary of learning effectiveness."""
        if not self.entries:
            return {"total_entries": 0}
        
        by_cause = {}
        for entry in self.entries:
            cause = entry.pattern.root_cause
            if cause not in by_cause:
                by_cause[cause] = []
            by_cause[cause].append(entry.effectiveness_score)
        
        return {
            "total_entries": len(self.entries),
            "avg_effectiveness": sum(e.effectiveness_score for e in self.entries) / len(self.entries),
            "by_root_cause": {
                cause: {
                    "count": len(scores),
                    "avg_effectiveness": sum(scores) / len(scores)
                }
                for cause, scores in by_cause.items()
            },
            "most_common": max(by_cause.items(), key=lambda x: len(x[1]))[0] if by_cause else None
        }
    
    def _hash_drift(self, signals: QualitySignals) -> str:
        """Create hash of drift characteristics."""
        drift_data = f"{signals.drift_value}:{signals.sample_size}:{signals.traffic_spike}"
        return hashlib.md5(drift_data.encode()).hexdigest()[:16]
    
    def _fingerprint_signals(self, signals: QualitySignals) -> str:
        """Create fingerprint of key signals."""
        parts = []
        
        if signals.traffic_spike != 1.0:
            parts.append(f"traffic:{signals.traffic_spike:.1f}")
        
        if signals.drift_value > 0:
            parts.append(f"drift:{signals.drift_value:.2f}")
        
        if signals.latency_p99 > 0:
            parts.append(f"latency:{signals.latency_p99:.0f}")
        
        if signals.error_rate > 0:
            parts.append(f"error:{signals.error_rate:.3f}")
        
        if signals.slo_breached:
            parts.append("slo_breach")
        
        if signals.drift_critical:
            parts.append("critical_drift")
        elif signals.drift_warning:
            parts.append("warning_drift")
        
        return "|".join(parts) if parts else "normal"
    
    def _calculate_similarity(self, fp1: str, fp2: str) -> float:
        """Calculate similarity between two fingerprints."""
        if fp1 == fp2:
            return 1.0
        
        parts1 = set(fp1.split("|"))
        parts2 = set(fp2.split("|"))
        
        if not parts1 or not parts2:
            return 0.0
        
        intersection = parts1 & parts2
        union = parts1 | parts2
        
        return len(intersection) / len(union)
    
    def _serialize_entry(self, entry: LearningEntry) -> Dict[str, Any]:
        """Serialize entry for storage."""
        return {
            "pattern": {
                "drift_signature": entry.pattern.drift_signature,
                "signal_fingerprint": entry.pattern.signal_fingerprint,
                "root_cause": entry.pattern.root_cause,
                "resolution": entry.pattern.resolution,
                "timestamp": entry.pattern.timestamp.isoformat(),
                "success": entry.pattern.success,
                "version": entry.pattern.version
            },
            "context": entry.context,
            "effectiveness_score": entry.effectiveness_score,
            "occurrence_count": entry.occurrence_count
        }
    
    def _deserialize_entry(self, data: Dict[str, Any]) -> LearningEntry:
        """Deserialize entry from storage."""
        pattern_data = data["pattern"]
        return LearningEntry(
            pattern=IncidentPattern(
                drift_signature=pattern_data["drift_signature"],
                signal_fingerprint=pattern_data["signal_fingerprint"],
                root_cause=pattern_data["root_cause"],
                resolution=pattern_data["resolution"],
                timestamp=datetime.fromisoformat(pattern_data["timestamp"]),
                success=pattern_data["success"],
                version=pattern_data.get("version")
            ),
            context=data["context"],
            effectiveness_score=data["effectiveness_score"],
            occurrence_count=data.get("occurrence_count", 1)
        )
    
    def export_to_file(self, path: str):
        """Export learning data to file."""
        with open(path, 'w') as f:
            json.dump([self._serialize_entry(e) for e in self.entries], f, indent=2)
        print(f"📚 Exported {len(self.entries)} learning entries to {path}")
    
    def clear(self):
        """Clear all learning data."""
        self.entries = []
        self._save()
        print("📚 Learning store cleared")
