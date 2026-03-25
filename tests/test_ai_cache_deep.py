"""Deep behavioral tests for AI Cache - Semantic & Vector Caching.

Batch 5: 2026 Infrastructure & Lineage
- Semantic similarity search (Valkey 8.0/Redis 8.x stub)
- Dual-layer caching: Exact Hash -> Vector Distance
- Cache decorators and management lifecycle
"""

import pytest
import asyncio
from unittest.mock import patch, MagicMock
from backend.services.ai_cache import (
    generate_cache_key,
    calculate_semantic_similarity,
    vector_similarity_search,
    cache_ai_call,
    SemanticAICacheManager,
    SemanticCacheEntry,
    SEMANTIC_SIMILARITY_THRESHOLD_HIGH,
)

@pytest.fixture
def cache_manager():
    return SemanticAICacheManager()

def test_generate_cache_key_consistency():
    """Verify cache key generation is deterministic and handles params."""
    prompt = "Test prompt for campaign generation"
    model = "gemini-1.5-pro"
    params = {"temp": 0.7, "top_p": 0.9, "api_key": "HIDE_THIS"}
    
    key1 = generate_cache_key("gemini", prompt, model, **params)
    key2 = generate_cache_key("gemini", prompt, model, **params)
    
    assert key1 == key2
    assert "api_key" not in key1
    assert key1.startswith("ai:gemini:")

def test_calculate_semantic_similarity_logic():
    """Verify semantic similarity calculation for various prompts."""
    # 1. Exact match (normalized)
    assert calculate_semantic_similarity("  Test Prompt  ", "test prompt") == 1.0
    
    # 2. Complex overlap (bigrams)
    p1 = "Generate a summer fashion campaign for Mumbai"
    p2 = "Create campaign for Mumbai summer fashion"
    assert calculate_semantic_similarity(p1, p2) > 0.5
    
    # 3. Empty word sets (Line 103, 110)
    assert calculate_semantic_similarity("", "   ") == 0.0
    assert calculate_semantic_similarity("word", "") == 0.0
    
    # 4. No intersection (Line 112)
    assert calculate_semantic_similarity("abc", "def") == 0.0
    
    # 5. One empty (Line 103)
    assert calculate_semantic_similarity("word", ".") == 0.0
    
    # 6. Bigram mismatch (Line 121)
    # intersection=0, but bigrams exist
    assert calculate_semantic_similarity("word1 word2", "word3 word4") == 0.0

def test_vector_similarity_search_logic():
    """Verify vector similarity search logic."""
    # No candidates (Line 144)
    match, score = vector_similarity_search("query", [])
    assert match is None
    
    candidates = [
        SemanticCacheEntry(key="k1", prompt="Diwali Jaipur", result="R1"),
        SemanticCacheEntry(key="k2", prompt="Holi Mumbai", result="R2")
    ]
    
    # High match above threshold
    match, score = vector_similarity_search("Diwali Jaipur festival celebration", candidates, threshold=0.4)
    assert match is not None
    assert match.result == "R1"
    
    # 2. Match below threshold (Line 156-159)
    match, score = vector_similarity_search("Diwali in Jaipur", candidates, threshold=0.99)
    assert match is None
    assert score > 0.0
    
    # 3. Match hit (Line 157) - explicit hit check
    match, score = vector_similarity_search("Diwali Jaipur", candidates, threshold=0.9)
    assert match is not None
    assert score == 1.0

@pytest.mark.asyncio
async def test_cache_ai_call_decorator():
    """Verify cache_ai_call decorator integrates with intelligent_cache."""
    with patch("backend.services.ai_cache.intelligent_cache", new_callable=AsyncMock) as mock_cache:
        mock_cache.get.return_value = None
        
        call_count = 0
        @cache_ai_call(prefix="test_ai")
        async def dummy_ai(prompt, model="test"):
            nonlocal call_count
            call_count += 1
            return {"output": "success"}
            
        # First call (miss)
        res1 = await dummy_ai("test prompt")
        assert res1 == {"output": "success"}
        assert call_count == 1
        mock_cache.set.assert_called_once()
        
        # Second call (hit)
        mock_cache.get.return_value = {"output": "success", "cached": True}
        res2 = await dummy_ai("test prompt")
        assert res2["cached"] is True
        assert call_count == 1

@pytest.mark.asyncio
async def test_semantic_ai_cache_manager_lifecycle(cache_manager):
    """Verify SemanticAICacheManager dual-layer check and stats."""
    with patch("backend.services.ai_cache.intelligent_cache", new_callable=AsyncMock) as mock_cache:
        # 1. Exact Hit
        mock_cache.get.return_value = {"val": "exact_hit"}
        res, score, mtype = await cache_manager.get_with_semantic_check("prompt", "model")
        assert mtype == "exact"
        
        # 2. Semantic Hit
        mock_cache.get.return_value = None
        await cache_manager.set_with_embedding("Holi Mumbai festival", "m1", {"val": "target"})
        res, score, mtype = await cache_manager.get_with_semantic_check("Holi Mumbai celebration", "m1", threshold=0.4)
        assert mtype == "semantic"
        
        # 3. Miss (Line 284)
        res, score, mtype = await cache_manager.get_with_semantic_check("Unique", "m1")
        assert mtype == "miss"
        
        # 4. Stats (Line 235-236)
        stats = cache_manager.get_stats()
        assert stats["hits"] == 2
        # Mock intelligent_cache.get_stats or just ignore its content
        assert "hit_rate" in stats
        
        # 5. Empty Stats (Line 238)
        empty_manager = SemanticAICacheManager()
        stats = empty_manager.get_stats()
        assert stats["hit_rate"] == 0
        
        # 6. Non-empty stats (Line 238 success)
        empty_manager.stats["hits"] = 1
        stats = empty_manager.get_stats()
        assert stats["hit_rate"] == 1.0

@pytest.mark.asyncio
async def test_invalidate_pattern(cache_manager):
    """Verify pattern invalidation."""
    with patch("backend.services.ai_cache.intelligent_cache", new_callable=AsyncMock) as mock_cache:
        await cache_manager.set_with_embedding("Campaign 1", "m1", "R1")
        await cache_manager.set_with_embedding("Audit 1", "m1", "A1")
        
        await cache_manager.invalidate_pattern("campaign")
        assert len(cache_manager._semantic_entries) == 1
        
        # 6. Entry Pop Logic (Line 319-322)
        cache_manager._max_semantic_entries = 1
        await cache_manager.set_with_embedding("P-Old", "M1", "R1")
        await cache_manager.set_with_embedding("P-New", "M1", "R-New")
        assert len(cache_manager._semantic_entries) == 1
        assert "P-New" in cache_manager._semantic_entries[0].prompt
        
        # 7. Semantic Hit recording (Line 279-281) - reset mock to avoid exact hit
        mock_cache.get.return_value = None
        res, score, mtype = await cache_manager.get_with_semantic_check("P-New updated version", "M1", threshold=0.3)
        assert mtype == "semantic"
        assert cache_manager.stats["semantic_hits"] > 0

# AsyncMock helper
class AsyncMock(MagicMock):
    async def __call__(self, *args, **kwargs):
        return super(AsyncMock, self).__call__(*args, **kwargs)
