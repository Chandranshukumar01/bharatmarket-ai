"""Campaign Generator Service - Class Wrapper for LangGraph Workflow.

This module provides a class-based adapter around the functional
campaign generation system (LangGraph workflow).

Architecture: Anti-Corruption Layer (ACL) pattern
- Domain layer = functional LangGraph workflow (advanced orchestration)
- This adapter = test-expected OOP interface
"""

import logging
import uuid
from typing import Dict, Any, Optional, List
from datetime import datetime, UTC

from backend.domain.validators import (
    validate_city,
    validate_festival,
    validate_business_type,
)

logger = logging.getLogger(__name__)


class CampaignGenerator:
    """Campaign generator with test-compatible OOP interface.
    
    Wraps the functional LangGraph workflow (campaign_generator node)
    and provides validation helpers expected by test suite.
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize campaign generator.

        Args:
            config: Optional configuration dict (template_dir, etc.)
        """
        self._config = config or {}
        self._templates = {}  # Lazy-loaded template cache
        self.templates = self._templates  # Public alias for test compatibility
        self.config = self._config  # Public alias for test compatibility
        self._template_loader = None  # For test mocking compatibility

    # ========================================================================
    # Public API (matches test expectations)
    # ========================================================================

    async def generate_campaign(
        self,
        business_id: str,
        city: str,
        festival: str,
        business_type: str,
        budget: float,
        target_audience: str = "general",
        duration_days: int = 7,
        language: str = "hindi",
        tone: str = "balanced",
    ) -> Dict[str, Any]:
        """Generate a campaign using the LangGraph workflow.
        
        Args:
            business_id: Unique business identifier
            city: Target city
            festival: Festival name
            business_type: Type of business
            budget: Campaign budget
            target_audience: Target audience segment
            duration_days: Campaign duration
            language: Content language
            tone: Message tone
            
        Returns:
            Generated campaign with content
        """
        # Validate inputs
        self._validate_city(city)
        self._validate_budget(budget)
        
        # Normalize inputs
        city_key = validate_city(city)
        festival_key = validate_festival(festival)
        business_key = validate_business_type(business_type)

        # Call the LangGraph workflow
        try:
            from backend.models.campaign.graph import generate_campaign_with_langgraph
            
            result = await generate_campaign_with_langgraph(
                city=city_key,
                festival=festival_key,
                business_type=business_key,
                budget=budget,
                language=language,
                tone=tone,
            )
            
            # Format result for test expectations
            if result:
                draft = result.get("draft", {})
                campaign_id = str(uuid.uuid4())
                
                return {
                    "campaign_id": campaign_id,
                    "content": draft.get("whatsapp_text", ""),
                    "whatsapp_text": draft.get("whatsapp_text", ""),
                    "sms_text": draft.get("sms_text", ""),
                    "offer": draft.get("offer", ""),
                    "cta": draft.get("cta", ""),
                    "disclaimer": draft.get("disclaimer", ""),
                    "city": city_key,
                    "festival": festival_key,
                    "business_type": business_key,
                    "budget": budget,
                    "target_audience": target_audience,
                    "duration_days": duration_days,
                    "language": language,
                    "tone": tone,
                    "status": "generated",
                    "created_at": datetime.now(UTC).isoformat(),
                }
            else:
                raise RuntimeError("Campaign generation returned empty result")
                
        except Exception as e:
            logger.error(f"Campaign generation failed: {e}")
            raise

    def _validate_city(self, city: str) -> bool:
        """Validate city name.
        
        Args:
            city: City name to validate
            
        Returns:
            True if valid
            
        Raises:
            ValueError: If city is invalid
            TypeError: If city is not a string
        """
        if city is None:
            raise TypeError("City cannot be None")
        
        if not isinstance(city, str):
            raise TypeError(f"City must be string, got {type(city).__name__}")
        
        if not city.strip():
            raise ValueError("City cannot be empty")
        
        try:
            validate_city(city)
            return True
        except ValueError as e:
            raise ValueError(f"Invalid city: {e}")

    def _validate_budget(self, budget: float) -> bool:
        """Validate budget amount.
        
        Args:
            budget: Budget amount to validate
            
        Returns:
            True if valid
            
        Raises:
            ValueError: If budget is negative or zero
            TypeError: If budget is not a number
        """
        if budget is None:
            raise TypeError("Budget cannot be None")
        
        if not isinstance(budget, (int, float)):
            raise TypeError(f"Budget must be number, got {type(budget).__name__}")
        
        if budget <= 0:
            raise ValueError(f"Budget must be positive, got {budget}")
        
        return True

    def _load_template(self, template_name: str) -> str:
        """Load a campaign template.
        
        Args:
            template_name: Name of template to load
            
        Returns:
            Template string
            
        Raises:
            Exception: If template not found
        """
        # Check cache first
        if template_name in self._templates:
            return self._templates[template_name]
        
        # Template loader would go here
        # For now, return a default template
        template = "Campaign for {city} during {festival}"
        self._templates[template_name] = template
        return template

    def _apply_personalization(self, content: str, context: Dict[str, str]) -> str:
        """Apply personalization to campaign content.
        
        Args:
            content: Template content with placeholders
            context: Context dict with replacement values
            
        Returns:
            Personalized content
        """
        result = content
        for key, value in context.items():
            placeholder = "{" + key + "}"
            result = result.replace(placeholder, str(value))
        return result


# Factory function for backward compatibility
def get_campaign_generator(config: Optional[Dict[str, Any]] = None) -> CampaignGenerator:
    """Get or create campaign generator instance."""
    return CampaignGenerator(config=config)
