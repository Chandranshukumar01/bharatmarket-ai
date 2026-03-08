"""Gemini AI Service for content generation and streaming.

Provides async interface to Google's Gemini models with retry logic
and error handling for resilient AI operations.
"""

from __future__ import annotations

import asyncio
import logging
from typing import AsyncGenerator, Optional

import google.generativeai as genai
from google.generativeai.types import GenerationConfig

logger = logging.getLogger(__name__)


class GeminiService:
    """Service for generating content using Google's Gemini models."""

    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        """Initialize Gemini service.

        Args:
            api_key: Google API key. If None, must be set via environment.
            model: Model name to use. Defaults to gemini-1.5-flash.
        """
        self.api_key = api_key
        self.model_name = model or "gemini-1.5-flash"
        self._model: Optional[genai.GenerativeModel] = None

        if api_key:
            genai.configure(api_key=api_key)

    def _get_model(self) -> genai.GenerativeModel:
        """Get or create the GenerativeModel instance."""
        if self._model is None:
            self._model = genai.GenerativeModel(self.model_name)
        return self._model

    async def generate_content(
        self,
        prompt: str,
        temperature: float = 0.4,
        max_tokens: int = 2048,
        **kwargs
    ) -> str:
        """Generate content from a prompt.

        Args:
            prompt: The input prompt for generation.
            temperature: Sampling temperature (0.0 to 1.0).
            max_tokens: Maximum tokens to generate.
            **kwargs: Additional generation parameters.

        Returns:
            Generated text content.

        Raises:
            RuntimeError: If generation fails after retries.
        """
        model = self._get_model()

        config = GenerationConfig(
            temperature=temperature,
            max_output_tokens=max_tokens,
            **kwargs
        )

        # Retry with exponential backoff
        max_retries = 3
        for attempt in range(max_retries):
            try:
                response = await asyncio.to_thread(
                    model.generate_content,
                    prompt,
                    generation_config=config
                )

                if response.text:
                    return response.text
                else:
                    logger.warning("Gemini returned empty response")
                    return ""

            except Exception as e:
                logger.warning(f"Gemini generation attempt {attempt + 1} failed: {e}")
                if attempt < max_retries - 1:
                    wait_time = 2 ** attempt  # 1, 2, 4 seconds
                    await asyncio.sleep(wait_time)
                else:
                    logger.error(f"Gemini generation failed after {max_retries} attempts: {e}")
                    raise RuntimeError(f"Failed to generate content: {e}") from e

        return ""  # Should never reach here

    async def stream_content(
        self,
        prompt: str,
        temperature: float = 0.4,
        max_tokens: int = 2048,
        **kwargs
    ) -> AsyncGenerator[str, None]:
        """Stream content generation from a prompt.

        Args:
            prompt: The input prompt for generation.
            temperature: Sampling temperature (0.0 to 1.0).
            max_tokens: Maximum tokens to generate.
            **kwargs: Additional generation parameters.

        Yields:
            Chunks of generated text.
        """
        model = self._get_model()

        config = GenerationConfig(
            temperature=temperature,
            max_output_tokens=max_tokens,
            **kwargs
        )

        try:
            response = await asyncio.to_thread(
                model.generate_content,
                prompt,
                generation_config=config,
                stream=True
            )

            for chunk in response:
                if chunk.text:
                    yield chunk.text

        except Exception as e:
            logger.error(f"Gemini streaming failed: {e}")
            raise RuntimeError(f"Streaming failed: {e}") from e

    async def generate_structured(
        self,
        prompt: str,
        output_schema: dict,
        temperature: float = 0.4,
        **kwargs
    ) -> dict:
        """Generate structured JSON output.

        Args:
            prompt: The input prompt.
            output_schema: JSON schema for expected output.
            temperature: Sampling temperature.
            **kwargs: Additional parameters.

        Returns:
            Parsed JSON response as dict.
        """
        import json

        structured_prompt = f"""{prompt}

Please respond with valid JSON matching this schema:
{json.dumps(output_schema, indent=2)}

Return ONLY the JSON object, no markdown formatting, no explanation."""

        response_text = await self.generate_content(
            structured_prompt,
            temperature=temperature,
            **kwargs
        )

        # Clean up common formatting issues
        text = response_text.strip()
        if text.startswith("```json"):
            text = text[7:]
        if text.startswith("```"):
            text = text[3:]
        if text.endswith("```"):
            text = text[:-3]
        text = text.strip()

        try:
            return json.loads(text)
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse Gemini response as JSON: {e}")
            logger.debug(f"Response text: {text[:500]}...")
            raise RuntimeError(f"Invalid JSON response: {e}") from e


# Singleton instance for lazy loading
_gemini_service: Optional[GeminiService] = None


def get_gemini_service(api_key: Optional[str] = None) -> GeminiService:
    """Get or create Gemini service singleton.

    Args:
        api_key: Optional API key override.

    Returns:
        GeminiService instance.
    """
    global _gemini_service
    if _gemini_service is None or api_key:
        _gemini_service = GeminiService(api_key=api_key)
    return _gemini_service
