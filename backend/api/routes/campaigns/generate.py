"""Campaign generation endpoints."""

from __future__ import annotations

import asyncio
import json
import logging
import time
import uuid
from typing import Dict, List

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from backend.core import (
    validate_business_type,
    validate_channels,
    validate_city,
    validate_festival,
    validate_languages,
)
from backend.models.langgraph_workflow import generate_campaign_with_langgraph
from backend.services.analytics_store import record_campaign, DEFAULT_TENANT_ID
from backend.services.email_service import get_email_service
from backend.services.graph_attribution import record_campaign_node
from backend.services.persistence import save_campaign_run
from backend.services.search_service import get_search_service
from backend.services.webhook_service import get_webhook_service
from backend.services.whatsapp_service import get_whatsapp_service
from .models import CampaignGenerationRequest, CampaignGenerationResponse

router = APIRouter()
logger = logging.getLogger(__name__)


def fire_and_forget(coro) -> None:
    """Schedule a background coroutine with error logging. Prevents silent failures.
    
    2026 FIX: Uses asyncio.create_task directly for fire-and-forget operations.
    """
    async def _wrapper():
        try:
            await coro
        except Exception as e:
            logger.error(f"Background task failed silently: {e}")
    
    asyncio.create_task(_wrapper(), name="fire_and_forget_task")


@router.post("/generate", response_model=CampaignGenerationResponse)
async def generate_campaign(request: CampaignGenerationRequest):
    """Generate culturally-appropriate marketing campaign (Parallel Execution)."""
    request_id = str(uuid.uuid4())[:8]
    
    logger.info(
        f"[REQ-{request_id}] Campaign generation started",
        extra={
            "request_id": request_id,
            "payload": request.model_dump(),
            "endpoint": "/api/v1/campaigns/generate"
        }
    )
    
    try:
        # Step 1: Validate inputs
        validation_start = time.time()
        city_key = validate_city(request.city)
        validate_festival(request.festival)
        business_key = validate_business_type(request.business_type)
        languages = validate_languages(request.languages)
        channels = validate_channels(request.channels)
        
        logger.info(
            f"[REQ-{request_id}] Input validation completed",
            extra={
                "request_id": request_id,
                "city": city_key,
                "festival": request.festival,
                "business_type": business_key,
                "languages": languages,
                "channels": channels,
                "validation_duration_ms": round((time.time() - validation_start) * 1000, 2)
            }
        )

        if request.budget <= 0:
            raise HTTPException(status_code=400, detail="Budget must be positive.")

        templates_by_channel: Dict[str, Dict[str, str]] = {
            channel: {} for channel in channels
        }
        cultural_scores: Dict[str, float] = {}
        expected_rois: Dict[str, float] = {}
        validations_by_lang: Dict[str, dict] = {}
        results: List[Dict] = []

        # Step 2: Parallel Execution using TaskGroup
        
        async def _generate_single_language(lang: str) -> Dict:
            lang_start = time.time()
            try:
                logger.info(
                    f"[REQ-{request_id}] Starting generation for language: {lang}",
                    extra={"request_id": request_id, "language": lang}
                )
                
                res = await generate_campaign_with_langgraph(
                    city=city_key,
                    festival=request.festival,
                    business_type=business_key,
                    budget=request.budget,
                    language=lang,
                    tone=request.tone,
                )
                
                duration = time.time() - lang_start
                logger.info(
                    f"[REQ-{request_id}] Language {lang} generation completed",
                    extra={
                        "request_id": request_id,
                        "language": lang,
                        "duration_seconds": round(duration, 2),
                        "cultural_score": res.get("cultural_score", 0),
                        "has_content": bool(res.get("content") or res.get("message"))
                    }
                )
                return {"language": lang, "result": res}
            except Exception as e:
                duration = time.time() - lang_start
                logger.exception(
                    f"[REQ-{request_id}] Generation failed for {lang} after {duration:.2f}s: {e}",
                    extra={"request_id": request_id, "language": lang, "error": str(e)}
                )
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

            # Fire-and-forget persistence
            try:
                await record_campaign(
                    tenant_id=DEFAULT_TENANT_ID,
                    city=city_key,
                    business_type=business_key,
                    cultural_score=cultural_scores[lang],
                    expected_roi=expected_rois[lang],
                )
            except Exception as e:
                logger.error(f"Failed to record campaign analytics: {e}")

            # Record in Neo4j Graph for attribution
            fire_and_forget(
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
            fire_and_forget(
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
            fire_and_forget(
                whatsapp_service.send_template_message(
                    to_phone="+919876543210",  # Demo phone
                    template_name="campaign_ready",
                    language_code=best_language[:2],
                    components=[
                        {
                            "type": "body",
                            "parameters": [{"type": "text", "text": request.festival}],
                        }
                    ],
                )
            )

            # Trigger webhooks (fire-and-forget)
            fire_and_forget(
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
            fire_and_forget(
                search_service.index_campaign(
                    {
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
                            "target_audience": final_reference.get(
                                "target_audience", ""
                            ),
                            "key_messaging": final_reference.get("key_messaging", ""),
                        },
                        "cultural_score": best_score,
                        "expected_roi": best_roi,
                    }
                )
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
    request_id = str(uuid.uuid4())[:8]
    logger.info(
        f"[REQ-{request_id}] Campaign generation started",
        extra={
            "payload": request.dict(),
            "request_id": request_id,
            "endpoint": "/api/v1/campaigns/generate"
        }
    )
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
                        await record_campaign(
                            tenant_id=DEFAULT_TENANT_ID,
                            city=city_key,
                            business_type=business_key,
                            cultural_score=float(res.get("cultural_score", 0.0)),
                            expected_roi=float(res.get("expected_roi", 0.0)),
                        )
                    except Exception as e:
                        logger.error(f"Failed to record analytics for {lang}: {e}")

                    # Save to history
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

                    # Index for semantic search
                    try:
                        search_service = get_search_service()
                        await search_service.index_campaign(
                            {
                                "id": f"{city_key}_{request.festival}_{business_key}_{lang}",
                                "city": city_key,
                                "festival": request.festival,
                                "business_type": business_key,
                                "language": lang,
                                "content": {
                                    "headlines": res.get("headlines", []),
                                    "ad_copy": res.get("ad_copy", ""),
                                    "call_to_action": res.get("call_to_action", ""),
                                    "cultural_elements": res.get(
                                        "cultural_elements", []
                                    ),
                                },
                                "strategy": {
                                    "target_audience": res.get("target_audience", ""),
                                    "key_messaging": res.get("key_messaging", ""),
                                },
                                "cultural_score": res.get("cultural_score", 0.0),
                                "expected_roi": res.get("expected_roi", 0.0),
                            }
                        )
                    except Exception as e:
                        logger.error(
                            f"Failed to index campaign for search in stream: {e}"
                        )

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
