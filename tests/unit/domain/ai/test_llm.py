"""Consolidated LLM Service Tests for BharatMarket AI.

Standard: 2026 Industrial Unit (Isolated)
Merges:
- test_llm.py
- test_llm_critical.py
"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from apps.backend.domain.ai.llm import GeminiService


@pytest.mark.unit
class TestGeminiService:
    """Core functionality tests for GeminiService."""

    @pytest.fixture
    def service(self):
        return GeminiService(api_key="test-key")

    @pytest.mark.asyncio
    async def test_generate_content_success(self, service):
        """Should return formatted text and metadata on success."""
        mock_response = MagicMock()
        mock_response.text = "Hello World"

        # Patch the internal to_thread call to the genai client
        with (
            patch("asyncio.to_thread", AsyncMock(return_value=mock_response)),
            patch.object(service, "_get_genai", MagicMock()),
        ):
            result = await service.generate_content("Hi")
            assert result["text"] == "Hello World"
            assert result["metadata"]["ai_generated"] is True

    @pytest.mark.asyncio
    async def test_generate_content_retries_on_failure(self, service):
        """Should retry up to 3 times on failure."""
        with (
            patch(
                "asyncio.to_thread",
                AsyncMock(
                    side_effect=[
                        Exception("Err"),
                        Exception("Err"),
                        MagicMock(text="Success"),
                    ]
                ),
            ),
            patch.object(service, "_get_genai", MagicMock()),
            patch("asyncio.sleep", AsyncMock()),
        ):
            result = await service.generate_content("Hi")
            assert result["text"] == "Success"

    @pytest.mark.asyncio
    async def test_generate_content_exhausted_retries(self, service):
        """Should raise RuntimeError after max retries."""
        with (
            patch("asyncio.to_thread", AsyncMock(side_effect=Exception("Hard Fail"))),
            patch.object(service, "_get_genai", MagicMock()),
            patch("asyncio.sleep", AsyncMock()),
        ):
            with pytest.raises(RuntimeError, match="Failed to generate content"):
                await service.generate_content("Hi")


@pytest.mark.unit
class TestLLMResilience:
    """Advanced resilience pattern tests."""

    @pytest.mark.asyncio
    async def test_streaming_content_handles_chunks(self):
        """Should yield text chunks correctly."""
        service = GeminiService(api_key="test-key")

        mock_client = MagicMock()
        chunk1 = MagicMock()
        chunk1.text = "Part 1"
        chunk2 = MagicMock()
        chunk2.text = "Part 2"
        mock_client.models.generate_content_stream.return_value = [chunk1, chunk2]

        with (
            patch.object(service, "_get_genai", return_value=mock_client),
            patch("asyncio.to_thread", AsyncMock()),
        ):  # Mock the initial call
            chunks = []
            async for chunk in service.stream_content("Hi"):
                chunks.append(chunk)

            assert chunks == ["Part 1", "Part 2"]
