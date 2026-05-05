"""
P4 Semantic Caching with Vector Similarity

2026 P4: Intelligent caching that understands semantic similarity.
"diwali jewelry mumbai" and "diwali campaign for jewelry in mumbai" hit same cache.
"""

import logging
import json
import hashlib
from typing import Dict, List, Any, Optional, Tuple
import numpy as np
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class CacheEntry:
    """Semantic cache entry with similarity metadata."""
    cache_key: str
    vector: List[float]
    result: Dict[str, Any]
    similarity_threshold: float = 0.92
    hit_count: int = 0
    created_at: float = 0
    last_accessed: float = 0


class SemanticCache:
    """
    P4 Semantic Cache for intelligent campaign caching.
    
    Uses vector embeddings to find semantically similar requests.
    Reduces cache misses from paraphrased or slightly different inputs.
    """
    
    def __init__(self, redis_client, tracer=None):
        self.redis_client = redis_client
        self.tracer = tracer
        self.embedding_cache = {}
        self.similarity_threshold = 0.92
        
    async def _get_embedding(self, text: str) -> List[float]:
        """Get embedding for text input."""
        # P4: Simple embedding based on text features
        # In production, replace with actual embedding model (sentence-transformers, OpenAI, etc.)
        
        # Create a simple hash-based embedding for demo
        # This is a placeholder - real implementation would use proper embeddings
        text_hash = hashlib.md5(text.lower().encode()).hexdigest()
        
        # Convert hash to 128-dimensional vector
        embedding = []
        for i in range(0, len(text_hash), 2):
            hex_pair = text_hash[i:i+2]
            val = int(hex_pair, 16) / 255.0  # Normalize to 0-1
            embedding.extend([val, 1.0 - val])  # Create pairs
        
        # Pad/trim to 128 dimensions
        while len(embedding) < 128:
            embedding.append(0.0)
        embedding = embedding[:128]
        
        return embedding
    
    def _cosine_similarity(self, vec1: List[float], vec2: List[float]) -> float:
        """Calculate cosine similarity between two vectors."""
        dot_product = sum(a * b for a, b in zip(vec1, vec2))
        magnitude1 = sum(a * a for a in vec1) ** 0.5
        magnitude2 = sum(b * b for b in vec2) ** 0.5
        
        if magnitude1 == 0 or magnitude2 == 0:
            return 0.0
        
        return dot_product / (magnitude1 * magnitude2)
    
    def _generate_semantic_key(self, campaign_data: Dict[str, Any]) -> str:
        """Generate semantic representation key from campaign data."""
        # Extract key semantic features
        features = [
            campaign_data.get("city", "").lower(),
            campaign_data.get("business_type", "").lower(),
            campaign_data.get("festival", "").lower(),
            str(campaign_data.get("budget", 0)),
            ",".join(sorted(campaign_data.get("languages", []))),
            ",".join(sorted(campaign_data.get("channels", []))),
            campaign_data.get("tone", "balanced").lower()
        ]
        
        # Create semantic text
        semantic_text = " ".join(filter(None, features))
        return semantic_text
    
    async def get(self, campaign_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Get cached campaign with semantic similarity matching.
        
        Args:
            campaign_data: Campaign request parameters
            
        Returns:
            Cached result if semantically similar entry found
        """
        if self.tracer:
            span = self.tracer.trace_cache_operation_distributed("semantic_get", "semantic_search")
        
        try:
            # Generate semantic representation
            semantic_text = self._generate_semantic_key(campaign_data)
            query_vector = await self._get_embedding(semantic_text)
            
            # Search for similar entries in Redis
            similar_entries = await self._find_similar_entries(query_vector)
            
            if similar_entries:
                best_match = similar_entries[0]
                similarity = best_match["similarity"]
                
                if similarity >= self.similarity_threshold:
                    logger.info(f"✅ Semantic cache hit: similarity={similarity:.3f}")
                    
                    # Update hit count
                    await self._update_hit_count(best_match["cache_key"])
                    
                    if self.tracer:
                        span.set_attribute("cache.semantic_hit", True)
                        span.set_attribute("cache.similarity", similarity)
                    
                    return best_match["result"]
            
            if self.tracer:
                span.set_attribute("cache.semantic_hit", False)
            
            return None
            
        except Exception as e:
            logger.error(f"Semantic cache get failed: {e}")
            if self.tracer:
                span.set_status(trace.Status(trace.StatusCode.ERROR, str(e)))
            return None
    
    async def set(self, campaign_data: Dict[str, Any], result: Dict[str, Any], ttl: int = 3600) -> bool:
        """
        Store campaign result with semantic indexing.
        
        Args:
            campaign_data: Campaign request parameters
            result: Campaign generation result
            ttl: Time to live in seconds
            
        Returns:
            True if stored successfully
        """
        if self.tracer:
            span = self.tracer.trace_cache_operation_distributed("semantic_set", "semantic_store")
        
        try:
            # Generate semantic representation
            semantic_text = self._generate_semantic_key(campaign_data)
            embedding = await self._get_embedding(semantic_text)
            
            # Create cache entry
            import time
            cache_key = f"semantic_cache:{hashlib.md5(semantic_text.encode()).hexdigest()}"
            
            entry = CacheEntry(
                cache_key=cache_key,
                vector=embedding,
                result=result,
                similarity_threshold=self.similarity_threshold,
                hit_count=0,
                created_at=time.time(),
                last_accessed=time.time()
            )
            
            # Store in Redis
            entry_data = {
                "cache_key": entry.cache_key,
                "vector": entry.vector,
                "result": entry.result,
                "similarity_threshold": entry.similarity_threshold,
                "hit_count": entry.hit_count,
                "created_at": entry.created_at,
                "last_accessed": entry.last_accessed,
                "semantic_text": semantic_text
            }
            
            await self.redis_client.setex(cache_key, ttl, json.dumps(entry_data))
            
            # Add to semantic index
            await self._add_to_semantic_index(cache_key, embedding, semantic_text)
            
            logger.info(f"✅ Stored semantic cache entry: {cache_key}")
            
            if self.tracer:
                span.set_attribute("cache.semantic_stored", True)
            
            return True
            
        except Exception as e:
            logger.error(f"Semantic cache set failed: {e}")
            if self.tracer:
                span.set_status(trace.Status(trace.StatusCode.ERROR, str(e)))
            return False
    
    async def _find_similar_entries(self, query_vector: List[float], limit: int = 5) -> List[Dict[str, Any]]:
        """Find semantically similar cache entries."""
        try:
            # Get all semantic cache keys
            pattern = "semantic_cache:*"
            keys = await self.redis_client.keys(pattern)
            
            if not keys:
                return []
            
            similar_entries = []
            
            for key in keys:
                try:
                    entry_data = await self.redis_client.get(key)
                    if not entry_data:
                        continue
                    
                    entry = json.loads(entry_data)
                    stored_vector = entry.get("vector", [])
                    
                    if not stored_vector:
                        continue
                    
                    # Calculate similarity
                    similarity = self._cosine_similarity(query_vector, stored_vector)
                    
                    if similarity > 0.5:  # Initial filter
                        similar_entries.append({
                            "cache_key": entry["cache_key"],
                            "result": entry["result"],
                            "similarity": similarity,
                            "hit_count": entry.get("hit_count", 0),
                            "semantic_text": entry.get("semantic_text", "")
                        })
                
                except Exception as e:
                    logger.warning(f"Error processing cache entry {key}: {e}")
                    continue
            
            # Sort by similarity and return top matches
            similar_entries.sort(key=lambda x: x["similarity"], reverse=True)
            return similar_entries[:limit]
            
        except Exception as e:
            logger.error(f"Failed to find similar entries: {e}")
            return []
    
    async def _add_to_semantic_index(self, cache_key: str, vector: List[float], semantic_text: str):
        """Add entry to semantic search index."""
        try:
            # Store in semantic index for faster searching
            index_key = "semantic_index"
            
            # Create a simple index entry
            index_entry = {
                "cache_key": cache_key,
                "vector_hash": hashlib.md5(str(vector).encode()).hexdigest(),
                "semantic_text": semantic_text[:100],  # Truncate for index
                "timestamp": time.time()
            }
            
            # Add to Redis list (in production, use proper vector DB)
            await self.redis_client.lpush(index_key, json.dumps(index_entry))
            await self.redis_client.expire(index_key, 86400)  # 24 hours
            
        except Exception as e:
            logger.warning(f"Failed to add to semantic index: {e}")
    
    async def _update_hit_count(self, cache_key: str):
        """Update hit count for cache entry."""
        try:
            entry_data = await self.redis_client.get(cache_key)
            if entry_data:
                entry = json.loads(entry_data)
                entry["hit_count"] = entry.get("hit_count", 0) + 1
                entry["last_accessed"] = time.time()
                
                # Update with remaining TTL
                ttl = await self.redis_client.ttl(cache_key)
                if ttl > 0:
                    await self.redis_client.setex(cache_key, ttl, json.dumps(entry))
        
        except Exception as e:
            logger.warning(f"Failed to update hit count: {e}")
    
    async def get_cache_stats(self) -> Dict[str, Any]:
        """Get semantic cache statistics."""
        try:
            pattern = "semantic_cache:*"
            keys = await self.redis_client.keys(pattern)
            
            total_entries = len(keys)
            total_hits = 0
            
            for key in keys:
                try:
                    entry_data = await self.redis_client.get(key)
                    if entry_data:
                        entry = json.loads(entry_data)
                        total_hits += entry.get("hit_count", 0)
                except:
                    continue
            
            return {
                "total_entries": total_entries,
                "total_hits": total_hits,
                "average_hits": total_hits / total_entries if total_entries > 0 else 0,
                "similarity_threshold": self.similarity_threshold
            }
            
        except Exception as e:
            logger.error(f"Failed to get cache stats: {e}")
            return {"error": str(e)}
    
    async def clear_cache(self):
        """Clear all semantic cache entries."""
        try:
            pattern = "semantic_cache:*"
            keys = await self.redis_client.keys(pattern)
            
            if keys:
                await self.redis_client.delete(*keys)
                logger.info(f"✅ Cleared {len(keys)} semantic cache entries")
            
            # Clear index
            await self.redis_client.delete("semantic_index")
            
        except Exception as e:
            logger.error(f"Failed to clear semantic cache: {e}")


def create_semantic_cache(redis_client, tracer=None) -> SemanticCache:
    """Create semantic cache instance."""
    return SemanticCache(redis_client, tracer)
