"""Comprehensive tests for cache.py and ai_cache.py - Phase 6+ coverage uplift.

Targets:
- cache.py (92 lines, 0% -> 80%+)
- ai_cache.py (349 lines, 0% -> 60%+)
"""

import pytest
import json
import hashlib
from unittest.mock import AsyncMock, MagicMock, patch, ANY
import asyncio


# ============================================================================
# Cache Service Tests
# ============================================================================

class TestCacheServiceInit:
    """Tests for CacheService initialization."""

    def test_initialization(self):
        """Test CacheService initialization."""
        from backend.services.cache import CacheService
        
        mock_redis = MagicMock()
        service = CacheService(mock_redis)
        
        assert service.redis == mock_redis


class TestCacheServiceGet:
    """Tests for get method."""

    @pytest.mark.asyncio
    async def test_get_success(self):
        """Test successful cache get."""
        from backend.services.cache import CacheService
        
        mock_redis = AsyncMock()
        mock_redis.get = AsyncMock(return_value='{"data": "value"}')
        
        service = CacheService(mock_redis)
        result = await service.get("test_key")
        
        assert result == {"data": "value"}
        mock_redis.get.assert_called_once_with("test_key")

    @pytest.mark.asyncio
    async def test_get_empty(self):
        """Test cache get with empty result."""
        from backend.services.cache import CacheService
        
        mock_redis = AsyncMock()
        mock_redis.get = AsyncMock(return_value=None)
        
        service = CacheService(mock_redis)
        result = await service.get("missing_key")
        
        assert result is None

    @pytest.mark.asyncio
    async def test_get_error(self):
        """Test cache get with error."""
        from backend.services.cache import CacheService
        
        mock_redis = AsyncMock()
        mock_redis.get = AsyncMock(side_effect=Exception("Redis error"))
        
        with patch('backend.services.cache.logger') as mock_logger:
            service = CacheService(mock_redis)
            result = await service.get("test_key")
            
            assert result is None
            mock_logger.warning.assert_called_once()


class TestCacheServiceSet:
    """Tests for set method."""

    @pytest.mark.asyncio
    async def test_set_success(self):
        """Test successful cache set."""
        from backend.services.cache import CacheService
        
        mock_redis = AsyncMock()
        mock_redis.setex = AsyncMock(return_value=True)
        
        service = CacheService(mock_redis)
        result = await service.set("test_key", {"data": "value"}, ttl=300)
        
        assert result is True
        mock_redis.setex.assert_called_once()

    @pytest.mark.asyncio
    async def test_set_error(self):
        """Test cache set with error."""
        from backend.services.cache import CacheService
        
        mock_redis = AsyncMock()
        mock_redis.setex = AsyncMock(side_effect=Exception("Redis error"))
        
        with patch('backend.services.cache.logger') as mock_logger:
            service = CacheService(mock_redis)
            result = await service.set("test_key", {"data": "value"})
            
            assert result is False
            mock_logger.warning.assert_called_once()

    @pytest.mark.asyncio
    async def test_set_serialization(self):
        """Test cache set serializes data correctly."""
        from backend.services.cache import CacheService
        
        mock_redis = AsyncMock()
        
        service = CacheService(mock_redis)
        await service.set("test_key", {"nested": {"data": [1, 2, 3]}})
        
        # Check serialized data
        call_args = mock_redis.setex.call_args
        assert call_args[0][0] == "test_key"  # key
        assert call_args[0][1] == 300  # ttl (default)
        # Third argument should be JSON string
        json.loads(call_args[0][2])  # Should parse as JSON


class TestCacheServiceDelete:
    """Tests for delete method."""

    @pytest.mark.asyncio
    async def test_delete_success(self):
        """Test successful cache delete."""
        from backend.services.cache import CacheService
        
        mock_redis = AsyncMock()
        mock_redis.delete = AsyncMock(return_value=1)
        
        service = CacheService(mock_redis)
        result = await service.delete("test_key")
        
        assert result is True
        mock_redis.delete.assert_called_once_with("test_key")

    @pytest.mark.asyncio
    async def test_delete_not_found(self):
        """Test delete when key not found."""
        from backend.services.cache import CacheService
        
        mock_redis = AsyncMock()
        mock_redis.delete = AsyncMock(return_value=0)
        
        service = CacheService(mock_redis)
        result = await service.delete("missing_key")
        
        assert result is False

    @pytest.mark.asyncio
    async def test_delete_error(self):
        """Test delete with error."""
        from backend.services.cache import CacheService
        
        mock_redis = AsyncMock()
        mock_redis.delete = AsyncMock(side_effect=Exception("Redis error"))
        
        with patch('backend.services.cache.logger') as mock_logger:
            service = CacheService(mock_redis)
            result = await service.delete("test_key")
            
            assert result is False
            mock_logger.warning.assert_called_once()


class TestCacheServiceDeletePattern:
    """Tests for delete_pattern method."""

    @pytest.mark.asyncio
    async def test_delete_pattern_success(self):
        """Test successful pattern delete."""
        from backend.services.cache import CacheService
        
        mock_redis = AsyncMock()
        mock_redis.keys = AsyncMock(return_value=["key1", "key2"])
        mock_redis.delete = AsyncMock(return_value=2)
        
        service = CacheService(mock_redis)
        result = await service.delete_pattern("test:*")
        
        assert result == 2
        mock_redis.keys.assert_called_once_with("test:*")
        mock_redis.delete.assert_called_once_with("key1", "key2")

    @pytest.mark.asyncio
    async def test_delete_pattern_no_keys(self):
        """Test pattern delete with no matching keys."""
        from backend.services.cache import CacheService
        
        mock_redis = AsyncMock()
        mock_redis.keys = AsyncMock(return_value=[])
        
        service = CacheService(mock_redis)
        result = await service.delete_pattern("nomatch:*")
        
        assert result == 0
        mock_redis.delete.assert_not_called()

    @pytest.mark.asyncio
    async def test_delete_pattern_error(self):
        """Test pattern delete with error."""
        from backend.services.cache import CacheService
        
        mock_redis = AsyncMock()
        mock_redis.keys = AsyncMock(side_effect=Exception("Redis error"))
        
        with patch('backend.services.cache.logger') as mock_logger:
            service = CacheService(mock_redis)
            result = await service.delete_pattern("test:*")
            
            assert result == 0
            mock_logger.warning.assert_called_once()


class TestGetRedis:
    """Tests for get_redis function."""

    @pytest.mark.asyncio
    async def test_get_redis_creates_new(self):
        """Test get_redis creates new client."""
        from backend.services.cache import get_redis
        
        # Reset global state
        import backend.services.cache as cache_module
        cache_module._redis_client = None
        
        with patch('backend.services.cache.get_settings') as mock_settings:
            mock_settings.return_value.redis_url = "redis://localhost:6379"
            
            with patch('backend.services.cache.redis.from_url') as mock_from_url:
                mock_client = MagicMock()
                # Make from_url return a coroutine that returns the mock client
                async_mock = AsyncMock(return_value=mock_client)
                mock_from_url.return_value = async_mock()
                
                result = await get_redis()
                
                assert result == mock_client
                mock_from_url.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_redis_returns_existing(self):
        """Test get_redis returns existing client."""
        from backend.services.cache import get_redis
        
        mock_existing = AsyncMock()
        
        with patch('backend.services.cache._redis_client', mock_existing):
            result = await get_redis()
            
            assert result == mock_existing


class TestGetCache:
    """Tests for get_cache function."""

    @pytest.mark.asyncio
    async def test_get_cache(self):
        """Test get_cache returns CacheService."""
        from backend.services.cache import get_cache, CacheService
        
        mock_redis = AsyncMock()
        
        with patch('backend.services.cache.get_redis', return_value=mock_redis):
            result = await get_cache()
            
            assert isinstance(result, CacheService)
            assert result.redis == mock_redis


class TestCloseRedis:
    """Tests for close_redis function."""

    @pytest.mark.asyncio
    async def test_close_redis(self):
        """Test closing Redis connection."""
        from backend.services.cache import close_redis
        
        mock_client = AsyncMock()
        
        with patch('backend.services.cache._redis_client', mock_client):
            await close_redis()
            
            mock_client.close.assert_called_once()

    @pytest.mark.asyncio
    async def test_close_redis_none(self):
        """Test closing when no Redis client."""
        from backend.services.cache import close_redis
        
        with patch('backend.services.cache._redis_client', None):
            # Should not raise
            await close_redis()


# ============================================================================
# AI Cache Tests
# ============================================================================

class TestSemanticCacheEntry:
    """Tests for SemanticCacheEntry dataclass."""

    def test_cache_entry_creation(self):
        """Test creating SemanticCacheEntry."""
        from backend.services.ai_cache import SemanticCacheEntry
        
        entry = SemanticCacheEntry(
            key="test_key",
            prompt="test prompt",
            result={"data": "value"},
            embedding=[0.1, 0.2, 0.3],
            similarity_score=0.95
        )
        
        assert entry.key == "test_key"
        assert entry.prompt == "test prompt"
        assert entry.result == {"data": "value"}
        assert entry.embedding == [0.1, 0.2, 0.3]
        assert entry.similarity_score == 0.95

    def test_cache_entry_defaults(self):
        """Test SemanticCacheEntry defaults."""
        from backend.services.ai_cache import SemanticCacheEntry
        
        entry = SemanticCacheEntry(
            key="key",
            prompt="prompt",
            result="result"
        )
        
        assert entry.embedding is None
        assert entry.similarity_score == 0.0


class TestGenerateCacheKey:
    """Tests for generate_cache_key function."""

    def test_generate_cache_key_basic(self):
        """Test basic cache key generation."""
        from backend.services.ai_cache import generate_cache_key
        
        key = generate_cache_key("gemini", "test prompt", "gemini-2.5-pro")
        
        assert key.startswith("ai:gemini:")
        assert len(key) == 64 + 10  # sha256 hex + prefix

    def test_generate_cache_key_with_params(self):
        """Test cache key generation with params."""
        from backend.services.ai_cache import generate_cache_key
        
        key1 = generate_cache_key(
            "gemini",
            "test prompt",
            "gemini-2.5-pro",
            temperature=0.7,
            max_tokens=100
        )
        
        key2 = generate_cache_key(
            "gemini",
            "test prompt",
            "gemini-2.5-pro",
            temperature=0.7,
            max_tokens=100
        )
        
        # Same params should generate same key
        assert key1 == key2

    def test_generate_cache_key_different_params(self):
        """Test that different params generate different keys."""
        from backend.services.ai_cache import generate_cache_key
        
        key1 = generate_cache_key("gemini", "prompt", "model", temperature=0.7)
        key2 = generate_cache_key("gemini", "prompt", "model", temperature=0.8)
        
        assert key1 != key2

    def test_generate_cache_key_ignores_sensitive_params(self):
        """Test that api_key and key params are ignored."""
        from backend.services.ai_cache import generate_cache_key
        
        key1 = generate_cache_key("gemini", "prompt", "model")
        key2 = generate_cache_key("gemini", "prompt", "model", api_key="secret", key="another_secret")
        
        # Should be same key (sensitive params ignored)
        assert key1 == key2

    def test_generate_cache_key_normalization(self):
        """Test prompt normalization in key generation."""
        from backend.services.ai_cache import generate_cache_key
        
        # Same prompt with different casing/whitespace
        key1 = generate_cache_key("gemini", "TEST Prompt", "model")
        key2 = generate_cache_key("gemini", "test prompt", "model")
        
        assert key1 == key2


class TestNormalizeText:
    """Tests for _normalize_text function."""

    def test_normalize_lowercase(self):
        """Test text lowercasing."""
        from backend.services.ai_cache import _normalize_text
        
        result = _normalize_text("Hello World")
        assert result == "hello world"

    def test_normalize_whitespace(self):
        """Test whitespace normalization."""
        from backend.services.ai_cache import _normalize_text
        
        result = _normalize_text("  hello   world  ")
        assert result == "hello world"

    def test_normalize_punctuation(self):
        """Test punctuation removal."""
        from backend.services.ai_cache import _normalize_text
        
        result = _normalize_text("hello, world!")
        assert result == "hello world"


class TestCalculateSemanticSimilarity:
    """Tests for calculate_semantic_similarity function."""

    def test_identical_texts(self):
        """Test identical texts have high similarity."""
        from backend.services.ai_cache import calculate_semantic_similarity
        
        score = calculate_semantic_similarity("hello world", "hello world")
        
        assert score == 1.0

    def test_completely_different(self):
        """Test completely different texts."""
        from backend.services.ai_cache import calculate_semantic_similarity
        
        score = calculate_semantic_similarity("abc", "xyz")
        
        assert score == 0.0

    def test_partial_overlap(self):
        """Test partial overlap."""
        from backend.services.ai_cache import calculate_semantic_similarity
        
        score = calculate_semantic_similarity("hello world", "hello there")
        
        # Should have some overlap
        assert 0 < score < 1.0

    def test_both_empty(self):
        """Test both empty strings."""
        from backend.services.ai_cache import calculate_semantic_similarity
        
        score = calculate_semantic_similarity("", "")
        
        assert score == 0.0

    def test_one_empty(self):
        """Test one empty string."""
        from backend.services.ai_cache import calculate_semantic_similarity
        
        score = calculate_semantic_similarity("hello", "")
        
        assert score == 0.0


# ============================================================================
# Constants Tests
# ============================================================================

class TestSemanticThresholds:
    """Tests for semantic similarity thresholds."""

    def test_high_threshold(self):
        """Test high threshold constant."""
        from backend.services.ai_cache import SEMANTIC_SIMILARITY_THRESHOLD_HIGH
        
        assert SEMANTIC_SIMILARITY_THRESHOLD_HIGH == 0.95

    def test_low_threshold(self):
        """Test low threshold constant."""
        from backend.services.ai_cache import SEMANTIC_SIMILARITY_THRESHOLD_LOW
        
        assert SEMANTIC_SIMILARITY_THRESHOLD_LOW == 0.85

    def test_vector_dimensions(self):
        """Test vector dimensions constant."""
        from backend.services.ai_cache import VECTOR_DIMENSIONS
        
        assert VECTOR_DIMENSIONS == 768
