"""Campaign Generation API Routes
Uses LangGraph agentic workflows + IndicBART for culturally-appropriate campaigns.
"""

import asyncio
import json
import logging
from typing import Dict, List

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from backend.api.routes.validators import (
    validate_business_type,
    validate_channels,
    validate_city,
    validate_festival,
    validate_languages,
)
from backend.models.langgraph_workflow import generate_campaign_with_langgraph
from backend.services.analytics_store import record_campaign
from backend.services.config_loader import load_cities
from backend.services.email_service import get_email_service
from backend.services.graph_attribution import record_campaign_node
from backend.services.persistence import save_campaign_run
from backend.services.search_service import get_search_service
from backend.services.validation import evaluate_cultural_safety
from backend.services.webhook_service import get_webhook_service
from backend.services.whatsapp_service import get_whatsapp_service

router = APIRouter()
logger = logging.getLogger(__name__)


class CampaignGenerationRequest(BaseModel):
    """Request model for campaign generation."""

    city: str = Field(..., min_length=1, max_length=64, description="Target city")
    business_type: str = Field(
        ..., min_length=1, max_length=64, description="Business type"
    )
    festival: str = Field(..., min_length=1, max_length=128, description="Festival ID")
    budget: float = Field(..., gt=0, le=1_000_000, description="Campaign budget in INR")
    languages: List[str] = Field(
        default=["hindi"], min_length=1, max_length=4, description="Target languages"
    )
    channels: List[str] = Field(
        default=["whatsapp", "sms"],
        min_length=1,
        max_length=2,
        description="Marketing channels",
    )
    tone: str = Field(
        default="balanced",
        description="Campaign tone (traditional, modern, urgent, balanced)",
    )

    class Config:
        json_schema_extra = {
            "example": {
                "city": "jaipur",
                "business_type": "jewelry",
                "festival": "dhanteras_2024",
                "budget": 25000,
                "languages": ["hindi", "english"],
                "channels": ["whatsapp", "sms"],
            }
        }


class CampaignGenerationResponse(BaseModel):
    """Response model for campaign generation."""

    campaign_plan: dict
    templates: dict
    cultural_validation: dict
    expected_roi: dict


class CulturalValidationRequest(BaseModel):
    text: str = Field(
        ..., min_length=1, max_length=5000, description="Campaign text to validate"
    )
    city: str = Field(..., min_length=1, max_length=64, description="Target city")
    festival: str = Field(..., min_length=1, max_length=128, description="Festival ID")
    language: str = Field(
        ..., min_length=1, max_length=32, description="Language of the campaign text"
    )


@router.post("/generate", response_model=CampaignGenerationResponse)
async def generate_campaign(request: CampaignGenerationRequest):
    """Generate culturally-appropriate marketing campaign (Parallel Execution)."""
    try:
        city_key = validate_city(request.city)
        validate_festival(request.festival)
        business_key = validate_business_type(request.business_type)
        languages = validate_languages(request.languages)
        channels = validate_channels(request.channels)

        if request.budget <= 0:
            raise HTTPException(status_code=400, detail="Budget must be positive.")

        templates_by_channel: Dict[str, Dict[str, str]] = {
            channel: {} for channel in channels
        }
        cultural_scores: Dict[str, float] = {}
        expected_rois: Dict[str, float] = {}
        validations_by_lang: Dict[str, dict] = {}
        results: List[Dict] = []

        # Parallel Execution using TaskGroup

        async def _generate_single_language(lang: str) -> Dict:
            try:
                res = await generate_campaign_with_langgraph(
                    city=city_key,
                    festival=request.festival,
                    business_type=business_key,
                    budget=request.budget,
                    language=lang,
                    tone=request.tone,
                )
                return {"language": lang, "result": res}
            except Exception as e:
                logger.error(f"Generation failed for {lang}: {e}")
                return {"language": lang, "result": None, "error": str(e)}

        async with asyncio.TaskGroup() as tg:
            tasks = [
                tg.create_task(_generate_single_language(lang)) for lang in languages
            ]

        # Collect results after all tasks complete
        for task in tasks:
            data = task.result()
            lang = data["language"]
            last_result = data["result"]

            if not last_result:
                continue

            results.append(last_result)
            draft = last_result.get("draft", {}) or {}

            if "whatsapp" in templates_by_channel:
                templates_by_channel["whatsapp"][lang] = draft.get(
                    "whatsapp_text"
                ) or last_result.get("message", "")
            if "sms" in templates_by_channel:
                templates_by_channel["sms"][lang] = draft.get("sms_text", "")

            cultural_scores[lang] = float(last_result.get("cultural_score", 0.0))
            expected_rois[lang] = float(last_result.get("expected_roi", 0.0))
            validations_by_lang[lang] = last_result.get("validation", {})

            # Fire-and-forget persistence (could also be parallelized or background task)
            record_campaign(
                city=city_key,
                business_type=business_key,
                cultural_score=cultural_scores[lang],
                expected_roi=expected_rois[lang],
            )

            # Record in Neo4j Graph for attribution
            asyncio.create_task(
                record_campaign_node(
                    campaign_id=f"{city_key}_{request.festival}_{business_key}_{lang}",
                    campaign_data={
                        "name": f"{request.festival} Campaign ({lang})",
                        "city": city_key,
                        "festival": request.festival,
                        "business": business_key,
                        "language": lang,
                        "expected_roi": expected_rois[lang],
                    },
                )
            )

            try:
                await save_campaign_run(
                    payload={
                        "city": city_key,
                        "festival": request.festival,
                        "business_type": business_key,
                        "budget": request.budget,
                        "language": lang,
                    },
                    result=last_result,
                )
            except Exception:
                logger.exception("Failed to persist campaign run")

        # Select best result for overview
        best_language = (
            max(cultural_scores, key=cultural_scores.get)
            if cultural_scores
            else languages[0]
        )
        best_score = cultural_scores.get(best_language, 0.0)
        best_roi = expected_rois.get(best_language, 0.0)
        best_validation = validations_by_lang.get(best_language, {})
        checks = (
            best_validation.get("checks", {})
            if isinstance(best_validation, dict)
            else {}
        )

        # Trigger notifications (email + whatsapp + webhooks) after successful generation
        try:
            email_service = get_email_service()
            whatsapp_service = get_whatsapp_service()
            webhook_service = get_webhook_service()

            # Send email notification (fire-and-forget)
            asyncio.create_task(
                email_service.send_campaign_generated(
                    to_email="user@example.com",
                    user_name="User",
                    campaign_data={
                        "city": city_key,
                        "festival": request.festival,
                        "business_type": business_key,
                        "expected_roi": best_roi,
                        "cultural_score": best_score,
                    },
                )
            )

            # Send WhatsApp notification (fire-and-forget)
            asyncio.create_task(
                whatsapp_service.send_template_message(
                    to_phone="+919876543210",  # Demo phone
                    template_name="campaign_ready",
                    language_code=best_language[:2],
                    components=[
                        {"type": "body", "parameters": [{"type": "text", "text": request.festival}]}
                    ]
                )
            )

            # Trigger webhooks (fire-and-forget)
            asyncio.create_task(
                webhook_service.notify_campaign_created(
                    webhook_urls=[],
                    campaign_data={
                        "city": city_key,
                        "festival": request.festival,
                        "business_type": business_key,
                        "expected_roi": best_roi,
                        "cultural_score": best_score,
                        "templates": templates_by_channel,
                    },
                )
            )
        except Exception as e:
            logger.error(f"Notification error: {e}")

        if not results:
            raise HTTPException(
                status_code=500, detail="Failed to generate campaign for any language"
            )

        # Use the LAST result's metadata for the plan structure (simplified)
        final_reference = results[-1]

        # Index campaign for semantic search (fire-and-forget)
        try:
            search_service = get_search_service()
            asyncio.create_task(
                search_service.index_campaign({
                    "id": f"{city_key}_{request.festival}_{business_key}_{best_language}",
                    "city": city_key,
                    "festival": request.festival,
                    "business_type": business_key,
                    "language": best_language,
                    "content": {
                        "whatsapp": templates_by_channel.get("whatsapp", {}),
                        "sms": templates_by_channel.get("sms", {}),
                    },
                    "strategy": {
                        "target_audience": final_reference.get("target_audience", ""),
                        "key_messaging": final_reference.get("key_messaging", ""),
                    },
                    "cultural_score": best_score,
                    "expected_roi": best_roi,
                })
            )
        except Exception as e:
            logger.error(f"Failed to index campaign for search: {e}")

        return {
            "campaign_plan": {
                "timeline": final_reference.get("timeline", {}),
                "budget_allocation": final_reference.get("budget_allocation", {}),
            },
            "templates": {
                "whatsapp": templates_by_channel.get("whatsapp", {}),
                "sms": templates_by_channel.get("sms", {}),
            },
            "cultural_validation": {
                "score": best_score,
                "checks_passed": [key for key, passed in checks.items() if passed],
                "warnings": best_validation.get("warnings", [])
                if isinstance(best_validation, dict)
                else [],
                "details": best_validation,
            },
            "expected_roi": {
                "predicted": best_roi,
                "confidence": 0.0,
                "basis": "LangGraph workflow output",
            },
        }

    except HTTPException:
        raise
    except Exception:
        logger.exception("Campaign generation failed")
        raise HTTPException(status_code=500, detail="Campaign generation failed.")


@router.post("/generate/stream")
async def generate_campaign_stream(request: CampaignGenerationRequest):
    """Stream campaign generation results as Server-Sent Events (SSE)
    Best for React/Next.js frontends to show progress in real-time.
    """
    try:
        city_key = validate_city(request.city)
        validate_festival(request.festival)
        business_key = validate_business_type(request.business_type)
        languages = validate_languages(request.languages)

        async def event_generator():
            async def _gen(lang: str):
                try:
                    res = await generate_campaign_with_langgraph(
                        city=city_key,
                        festival=request.festival,
                        business_type=business_key,
                        budget=request.budget,
                        language=lang,
                        tone=request.tone,
                    )

                    # Record metrics for analytics (in-memory/Redis)
                    try:
                        record_campaign(
                            city=city_key,
                            business_type=business_key,
                            cultural_score=float(res.get("cultural_score", 0.0)),
                            expected_roi=float(res.get("expected_roi", 0.0)),
                        )
                    except Exception as e:
                        logger.error(f"Failed to record analytics for {lang}: {e}")

                    # Fix: Save to history (await properly to ensure persistence)
                    try:
                        await save_campaign_run(
                            payload={
                                "city": city_key,
                                "festival": request.festival,
                                "business_type": business_key,
                                "budget": request.budget,
                                "language": lang,
                            },
                            result=res,
                        )
                    except Exception as e:
                        logger.error(f"Failed to save history for {lang}: {e}")

                    # Index for semantic search (fire-and-forget)
                    try:
                        search_service = get_search_service()
                        await search_service.index_campaign({
                            "id": f"{city_key}_{request.festival}_{business_key}_{lang}",
                            "city": city_key,
                            "festival": request.festival,
                            "business_type": business_key,
                            "language": lang,
                            "content": {
                                "headlines": res.get("headlines", []),
                                "ad_copy": res.get("ad_copy", ""),
                                "call_to_action": res.get("call_to_action", ""),
                                "cultural_elements": res.get("cultural_elements", []),
                            },
                            "strategy": {
                                "target_audience": res.get("target_audience", ""),
                                "key_messaging": res.get("key_messaging", ""),
                            },
                            "cultural_score": res.get("cultural_score", 0.0),
                            "expected_roi": res.get("expected_roi", 0.0),
                        })
                    except Exception as e:
                        logger.error(f"Failed to index campaign for search in stream: {e}")

                    return {"language": lang, "status": "success", "data": res}
                except Exception as e:
                    logger.error(f"Stream generation failed for {lang}: {e}")
                    return {"language": lang, "status": "error", "error": str(e)}

            # Create tasks
            tasks = []
            async with asyncio.TaskGroup() as tg:
                for lang in languages:
                    tasks.append(tg.create_task(_gen(lang)))

                # As tasks complete, yield them
                for finished_task in asyncio.as_completed(tasks):
                    result = await finished_task
                    yield f"data: {json.dumps(result)}\n\n"

            yield "event: done\ndata: {}\n\n"

        return StreamingResponse(event_generator(), media_type="text/event-stream")

    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Stream generation init failed")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/validate-cultural")
async def validate_cultural_safety(request: CulturalValidationRequest):
    """Validate cultural appropriateness of campaign text.

    3-Tier Validation: Technical → Cultural → Compliance
    """
    city_key = validate_city(request.city)
    validate_festival(request.festival)
    validate_languages([request.language])

    cities = load_cities()
    city_obj = cities.get(city_key, {}) if isinstance(cities, dict) else {}
    cultural = city_obj.get("cultural_context") if isinstance(city_obj, dict) else {}
    if not isinstance(cultural, dict):
        cultural = {}

    comms = (
        cultural.get("communication_style", {})
        if isinstance(cultural.get("communication_style", {}), dict)
        else {}
    )
    pricing = (
        cultural.get("pricing_psychology", {})
        if isinstance(cultural.get("pricing_psychology", {}), dict)
        else {}
    )
    colors = (
        cultural.get("color_preferences", {})
        if isinstance(cultural.get("color_preferences", {}), dict)
        else {}
    )

    cultural_context = {
        "tone": comms.get("tone", ""),
        "formality": comms.get("formality", ""),
        "key_phrases": comms.get("key_phrases", []),
        "avoid": comms.get("avoid", []),
        "pricing_preferred_endings": pricing.get("preferred_endings", []),
        "pricing_avoid": pricing.get("avoid", []),
        "color_auspicious": colors.get("auspicious", []),
        "color_avoid": colors.get("avoid", []),
        "timing_preferences": cultural.get("timing_preferences", {}),
    }

    evaluation = evaluate_cultural_safety(
        text=request.text,
        cultural_context=cultural_context,
    )

    return {
        "score": evaluation.get("score", 0.0),
        "passed": evaluation.get("passed", False),
        "violations": evaluation.get("warnings", []),
        "suggestions": [],
        "checks": evaluation.get("checks", {}),
    }


@router.get("/templates/{city}/{festival}")
async def get_templates(city: str, festival: str, language: str = "hindi"):
    """Get pre-built campaign templates for a city-festival combination."""
    from backend.services.config_loader import load_cities, load_festivals
    from config.settings import BUSINESS_CONFIG

    city_key = validate_city(city)
    festival_key = validate_festival(festival)

    cities = load_cities()
    festivals = load_festivals()

    # Load city and festival data for template generation context
    city_data = cities.get(city_key, {})
    festival_data = festivals.get(festival_key, {})

    # Use festival date if available
    festival_date = festival_data.get("date", "") if festival_data else ""
    city_region = city_data.get("region", "") if city_data else ""

    # Generate templates based on config
    templates = []
    for biz_type, biz_data in list(BUSINESS_CONFIG.items())[:3]:
        peak_festivals = biz_data.get("peak_festivals", [])
        # Check if current festival is a peak festival for this business
        is_peak = festival_key in peak_festivals
        template = {
            "id": f"{festival_key}_{city_key}_{biz_type}",
            "business_type": biz_type,
            "language": language,
            "whatsapp_template": (
                f"🎉 {festival_key.replace('_', ' ').title()} special offer for "
                f"{city_key.title()}! Best deals on {biz_type}. Visit us today!"
            ),
            "sms_template": (
                f"{festival_key.title()} offer! {biz_type.title()} deals in "
                f"{city_key.title()}. Limited time!"
            ),
            "key_emotions": biz_data.get("key_emotions", []),
            "peak_festivals": peak_festivals,
            "is_peak_festival": is_peak,
            "festival_date": festival_date,
            "city_region": city_region,
        }
        templates.append(template)

    return {
        "city": city_key,
        "festival": festival_key,
        "language": language,
        "templates": templates,
        "total": len(templates),
    }
