"""Unit tests for LLM service interactions.

Tests Gemini, OpenAI, and other LLM integrations.
"""

import pytest
from unittest.mock import Mock, AsyncMock, patch, MagicMock
import json


class TestGeminiService:
    """Test Gemini LLM service integration."""
    
    @pytest.fixture
    def gemini_service(self):
        """Create Gemini service instance."""
        try:
            from backend.services.gemini_service import GeminiService
            return GeminiService(api_key="test_key")
        except ImportError:
            pytest.skip("GeminiService not available")
    
    async def test_generate_campaign_content(self, gemini_service):
        """Test campaign content generation."""
        # Mock the Gemini client
        mock_response = MagicMock()
        mock_response.text = json.dumps({
            "hindi": "Test campaign content in Hindi",
            "gujarati": "Test campaign content in Gujarati"
        })
        
        with patch.object(gemini_service, '_client') as mock_client:
            mock_client.generate_content = AsyncMock(return_value=mock_response)
            
            result = await gemini_service.generate_campaign_content(
                city="jaipur",
                business_type="jewelry",
                festival="diwali_2024",
                budget=25000,
                languages=["hindi", "gujarati"]
            )
            
            assert "hindi" in result
            assert "gujarati" in result
    
    async def test_generate_with_fallback(self, gemini_service):
        """Test fallback when generation fails."""
        with patch.object(gemini_service, '_client') as mock_client:
            mock_client.generate_content = AsyncMock(side_effect=Exception("API Error"))
            
            result = await gemini_service.generate_campaign_content(
                city="jaipur",
                business_type="jewelry",
                festival="diwali_2024",
                budget=25000,
                languages=["hindi"]
            )
            
            # Should return fallback/template content
            assert result is not None
            assert "hindi" in result
    
    async def test_cultural_safety_check(self, gemini_service):
        """Test cultural safety validation."""
        content = "Test content about Diwali"
        
        with patch.object(gemini_service, '_client') as mock_client:
            mock_response = MagicMock()
            mock_response.text = "SAFE"
            mock_client.generate_content = AsyncMock(return_value=mock_response)
            
            result = await gemini_service.check_cultural_safety(
                content=content,
                city="jaipur",
                festival="diwali"
            )
            
            assert result.is_safe is True
    
    async def test_cultural_safety_flags_inappropriate(self, gemini_service):
        """Test cultural safety catches inappropriate content."""
        content = "Inappropriate content"
        
        with patch.object(gemini_service, '_client') as mock_client:
            mock_response = MagicMock()
            mock_response.text = "UNSAFE: Contains inappropriate references"
            mock_client.generate_content = AsyncMock(return_value=mock_response)
            
            result = await gemini_service.check_cultural_safety(
                content=content,
                city="jaipur",
                festival="diwali"
            )
            
            assert result.is_safe is False
            assert len(result.issues) > 0


class TestPromptEngineering:
    """Test prompt engineering for different use cases."""
    
    def test_campaign_generation_prompt_structure(self):
        """Test campaign generation prompt format."""
        from backend.services.gemini_service import build_campaign_prompt
        
        prompt = build_campaign_prompt(
            city="jaipur",
            business_type="jewelry",
            festival="diwali_2024",
            budget=25000,
            languages=["hindi"]
        )
        
        assert "jaipur" in prompt
        assert "jewelry" in prompt
        assert "diwali" in prompt
        assert "25000" in prompt
        assert "hindi" in prompt
    
    def test_cultural_context_inclusion(self):
        """Test cultural context is included in prompts."""
        from backend.services.gemini_service import build_campaign_prompt
        
        prompt = build_campaign_prompt(
            city="surat",
            business_type="textiles",
            festival="navratri",
            budget=50000,
            languages=["gujarati"]
        )
        
        # Should include cultural references
        assert len(prompt) > 100  # Substantial prompt
        assert "cultural" in prompt.lower() or "festival" in prompt.lower()


class TestLLMErrorHandling:
    """Test LLM service error handling."""
    
    async def test_api_timeout_handling(self):
        """Test timeout handling for LLM calls."""
        pytest.skip("Requires real LLM service")
    
    async def test_rate_limit_handling(self):
        """Test rate limit handling."""
        pytest.skip("Requires real LLM service")
    
    async def test_invalid_response_format(self):
        """Test handling of invalid LLM response format."""
        pytest.skip("Requires real LLM service")


class TestTimeGPTService:
    """Test TimeGPT forecasting service."""
    
    @pytest.fixture
    def timegpt_service(self):
        """Create TimeGPT service instance."""
        try:
            from backend.services.timegpt_service import TimeGPTService
            return TimeGPTService(api_key="test_key")
        except ImportError:
            pytest.skip("TimeGPTService not available")
    
    async def test_forecast_demand(self, timegpt_service):
        """Test demand forecasting."""
        with patch.object(timegpt_service, '_client') as mock_client:
            mock_response = {
                "forecast": [
                    {"date": "2024-01-01", "value": 150},
                    {"date": "2024-01-02", "value": 200},
                ]
            }
            mock_client.forecast = AsyncMock(return_value=mock_response)
            
            result = await timegpt_service.forecast_demand(
                city="jaipur",
                business_type="jewelry",
                festival="diwali_2024",
                days=30
            )
            
            assert "forecast" in result
            assert len(result["forecast"]) == 30
    
    async def test_forecast_fallback_on_failure(self, timegpt_service):
        """Test statistical fallback when TimeGPT fails."""
        with patch.object(timegpt_service, '_client') as mock_client:
            mock_client.forecast = AsyncMock(side_effect=Exception("API Error"))
            
            result = await timegpt_service.forecast_demand(
                city="jaipur",
                business_type="jewelry",
                festival="diwali_2024",
                days=30
            )
            
            # Should return fallback forecast
            assert "forecast" in result
            assert len(result["forecast"]) == 30
            # Fallback should have reasonable values
            assert all(f["value"] >= 0 for f in result["forecast"])


class TestPromptOptimizer:
    """Test prompt optimization service."""
    
    def test_optimize_prompt_length(self):
        """Test prompt length optimization."""
        from backend.services.prompt_optimizer import optimize_prompt
        
        long_prompt = "A" * 10000
        
        optimized = optimize_prompt(long_prompt, max_tokens=4000)
        
        assert len(optimized) <= 4000 * 4  # Approx 4 chars per token
    
    def test_prompt_cache_reuse(self):
        """Test prompt caching."""
        from backend.services.prompt_optimizer import get_cached_prompt
        
        # First call
        prompt1 = get_cached_prompt("campaign_template", context={"city": "jaipur"})
        # Second call with same context
        prompt2 = get_cached_prompt("campaign_template", context={"city": "jaipur"})
        
        # Should return cached result
        assert prompt1 == prompt2


class TestEmbeddingService:
    """Test embedding generation for semantic search."""
    
    async def test_generate_embedding(self):
        """Test text embedding generation."""
        pytest.skip("Requires embedding model")
    
    async def test_embedding_similarity(self):
        """Test embedding similarity calculation."""
        pytest.skip("Requires embedding model")


class TestLLMGuardrails:
    """Test LLM safety guardrails."""
    
    def test_input_validation(self):
        """Test input validation before LLM call."""
        from backend.services.llm_guardrails import validate_input
        
        # Valid input
        assert validate_input("Valid prompt") is True
        
        # Too long
        long_input = "A" * 100000
        assert validate_input(long_input) is False
        
        # Contains blocked terms
        assert validate_input("Some blocked_term here") is False
    
    def test_output_validation(self):
        """Test output validation after LLM call."""
        from backend.services.llm_guardrails import validate_output
        
        # Valid output
        assert validate_output("Valid response content") is True
        
        # Too short
        assert validate_output("Hi") is False
        
        # Contains PII patterns
        pii_output = "Contact me at test@example.com"
        assert validate_output(pii_output) is False
