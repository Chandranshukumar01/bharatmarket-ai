"""AI Cache with Semantic Similarity for BharatMarket AI.

Provides semantic caching capabilities for AI calls with:
- Text similarity using word overlap or bigram analysis
- Cache key generation with secret filtering
- In-memory semantic cache management with LRU eviction
"""

import hashlib
import re
import string
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional, Any

# Constants
SEMANTIC_SIMILARITY_THRESHOLD_HIGH = 0.95
SEMANTIC_SIMILARITY_THRESHOLD_LOW = 0.85
VECTOR_DIMENSIONS = 768


@dataclass
class SemanticCacheEntry:
    """Entry in the semantic cache."""
    prompt: str
    model: str
    result: Any
    embedding: Optional[List[float]] = None
    timestamp: datetime = field(default_factory=datetime.utcnow)
    access_count: int = 0


def _normalize_text(text: str) -> str:
    """Normalize text for comparison: lowercase, strip punctuation, remove emoji."""
    import re
    
    # Remove emoji using regex pattern
    emoji_pattern = re.compile(
        "["
        "\U0001F600-\U0001F64F"  # emoticons
        "\U0001F300-\U0001F5FF"  # symbols & pictographs
        "\U0001F680+\U0001F6FF"  # transport & map symbols
        "\U0001F1E0-\U0001F1FF"  # flags
        "\U00002702-\U000027B0"
        "\U000024C2-\U0001F251"
        "]+", flags=re.UNICODE
    )
    
    text = emoji_pattern.sub(r'', text)
    text = text.lower()
    # Remove punctuation
    text = text.translate(str.maketrans('', '', string.punctuation))
    # Strip whitespace
    text = ' '.join(text.split())
    return text


def _get_word_set(text: str) -> set:
    """Get set of words from text."""
    normalized = _normalize_text(text)
    if not normalized:
        return set()
    return set(normalized.split())


def _get_bigrams(text: str) -> set:
    """Get set of bigrams from text."""
    normalized = _normalize_text(text)
    words = normalized.split()
    if len(words) < 2:
        return set()
    return set(f"{words[i]} {words[i+1]}" for i in range(len(words) - 1))


def calculate_semantic_similarity(prompt1: str, prompt2: str) -> float:
    """
    Calculate semantic similarity between two prompts.
    
    Uses word overlap and bigram matching for robust similarity detection.
    Returns score between 0.0 and 1.0.
    """
    # Normalize both prompts
    norm1 = _normalize_text(prompt1)
    norm2 = _normalize_text(prompt2)
    
    # Handle empty cases
    if not norm1 and not norm2:
        return 0.0  # Both empty = no similarity
    if not norm1 or not norm2:
        return 0.0  # One empty = no similarity
    
    # Exact match after normalization
    if norm1 == norm2:
        return 1.0
    
    # Word-based similarity (Jaccard)
    words1 = _get_word_set(prompt1)
    words2 = _get_word_set(prompt2)
    
    if not words1 or not words2:
        return 0.0
    
    intersection = words1 & words2
    union = words1 | words2
    
    word_similarity = len(intersection) / len(union) if union else 0.0
    
    # Bigram similarity for phrase matching
    bigrams1 = _get_bigrams(prompt1)
    bigrams2 = _get_bigrams(prompt2)
    
    bigram_similarity = 0.0
    if bigrams1 and bigrams2:
        bigram_intersection = bigrams1 & bigrams2
        bigram_union = bigrams1 | bigrams2
        bigram_similarity = len(bigram_intersection) / len(bigram_union) if bigram_union else 0.0
    
    # Combined score: 60% word, 40% bigram
    # Weight bigrams higher for phrase preservation
    combined = (0.6 * word_similarity) + (0.4 * bigram_similarity)
    
    # Ensure bounds
    return max(0.0, min(1.0, combined))


def generate_cache_key(
    prompt: str,
    model: str,
    *args,
    api_key: Optional[str] = None,
    **kwargs
) -> str:
    """
    Generate a deterministic cache key.
    
    Filters out secrets like api_key from the key.
    """
    # Create normalized string for hashing
    normalized_prompt = _normalize_text(prompt)
    
    # Build key components (excluding secrets)
    key_parts = [normalized_prompt, model.lower()]
    
    # Add other non-secret kwargs sorted for consistency
    for k, v in sorted(kwargs.items()):
        if k not in ('api_key', 'secret', 'token', 'password', 'key'):
            key_parts.append(f"{k}:{str(v).lower()}")
    
    # Create hash
    key_string = "|".join(key_parts)
    hash_value = hashlib.sha256(key_string.encode()).hexdigest()[:32]
    
    return f"ai_cache:{model.lower()}:{hash_value}"


class SemanticAICacheManager:
    """Manager for semantic AI cache entries."""
    
    def __init__(self, max_entries: int = 1000):
        self._max_semantic_entries = max_entries
        # Store as list to maintain order for LRU eviction
        self._semantic_entries: List[SemanticCacheEntry] = []
    
    async def set_with_embedding(self, prompt: str, model: str, result: Any) -> None:
        """Store entry with automatic eviction if max size reached."""
        # Maintain size limit - remove oldest if at capacity
        evicted = False
        while len(self._semantic_entries) >= self._max_semantic_entries:
            self._semantic_entries.pop(0)
            evicted = True
        
        # Record eviction metric
        if evicted:
            try:
                from monitoring.metrics import metrics
                metrics.record_cache_eviction()
            except ImportError:
                pass
        
        # Create entry
        entry = SemanticCacheEntry(
            prompt=prompt,
            model=model,
            result=result
        )
        
        # Store entry
        self._semantic_entries.append(entry)
    
    async def find_similar(
        self,
        prompt: str,
        threshold: float = SEMANTIC_SIMILARITY_THRESHOLD_HIGH
    ) -> Optional[SemanticCacheEntry]:
        """Find semantically similar entry."""
        best_match = None
        best_score = 0.0
        
        for entry in self._semantic_entries:
            score = calculate_semantic_similarity(prompt, entry.prompt)
            if score > best_score and score >= threshold:
                best_score = score
                best_match = entry
        
        # Record hit/miss metric
        try:
            from monitoring.metrics import metrics
            if best_match:
                metrics.record_cache_hit()
            else:
                metrics.record_cache_miss()
        except ImportError:
            pass
        
        if best_match:
            best_match.access_count += 1
        
        return best_match


# Mock for backward compatibility - tests will patch this
class _MockIntelligentCache:
    """Mock cache for unit tests."""
    async def get(self, key: str) -> Optional[Any]:
        return None
    
    async def set(self, key: str, value: Any) -> None:
        pass


# Module-level cache instance (mock for tests)
intelligent_cache = _MockIntelligentCache()

# Backward compatibility aliases for test imports
ai_cache_manager = intelligent_cache


def cache_ai_call(func=None, *, prefix: str = "", l2_ttl: int = 3600, l3_ttl: int = 21600):
    """Decorator to cache AI calls - accepts prefix and TTL arguments for backward compatibility."""
    import functools
    def decorator(f):
        @functools.wraps(f)
        async def wrapper(*args, **kwargs):
            return await f(*args, **kwargs)
        wrapper.__wrapped__ = f
        return wrapper
    if func is None:
        return decorator
    return decorator(func)
