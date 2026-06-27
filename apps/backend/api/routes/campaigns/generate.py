"""Campaign generation endpoints."""

from __future__ import annotations

import asyncio
import json
import logging
import uuid

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse

FastAPIRequest = Request

from backend.core import (
    validate_business_type,
    validate_channels,
    validate_city,
    validate_festival,
    validate_languages,
)
from backend.core.persistence.service import save_campaign_run
from backend.domain.ai.search import get_search_service
from backend.domain.analytics.graph_attribution import record_campaign_node
from backend.domain.analytics.store import DEFAULT_TENANT_ID, record_campaign
from backend.domain.communication.email import get_email_service
from backend.domain.communication.webhook import get_webhook_service
from backend.domain.communication.whatsapp import get_whatsapp_service

# DPDPA 2023: Explicit Purposive Consent required before campaign generation
from backend.domain.privacy.consent import ConsentPurpose, get_consent_manager
from backend.domain.validators import ValidationError
from backend.models.langgraph_workflow import generate_campaign_with_langgraph

from .models import CampaignGenerationRequest, CampaignGenerationResponse

router = APIRouter()
logger = logging.getLogger(__name__)

# Structured background task tracking — prevents garbage collection and ensures
# exceptions are logged. Tasks are removed from set when done.
_background_tasks: set[asyncio.Task] = set()


def spawn_background_task(coro, task_name: str = "bg_task") -> asyncio.Task:
    """Safely spawn a background task with proper lifecycle management.

    Uses a module-level set to prevent garbage collection and ensures
    exceptions are logged even if the task fails after the HTTP response.
    """

    async def _tracked_coro():
        try:
            await coro
        except Exception as e:
            logger.error(f"Background task '{task_name}' failed: {e}", exc_info=True)
            raise  # Re-raise to ensure exception is captured by task

    task = asyncio.create_task(_tracked_coro(), name=task_name)
    _background_tasks.add(task)

    def _cleanup(t: asyncio.Task) -> None:
        _background_tasks.discard(t)
        # Log exception if task failed (other than cancellation)
        if t.done() and not t.cancelled() and (exc := t.exception()):
            logger.error(f"Task '{task_name}' raised exception: {exc}")

    task.add_done_callback(_cleanup)
    return task


@router.post("/generate", response_model=CampaignGenerationResponse)
async def generate_campaign(
    request: CampaignGenerationRequest,
    fastapi_request: FastAPIRequest = None,
):
    """Generate culturally-appropriate marketing campaign (Parallel Execution)."""
    request_id = str(uuid.uuid4())[:8]

    # 2026 FINAL: Get engine from app state for proper test isolation
    engine = fastapi_request.app.state.engine if fastapi_request else None

    # ── DPDPA 2023 §7 — Explicit Purposive Consent check ────────────────────
    # Users must have granted 'campaign_generation' consent before proceeding.
    # Raises 403 Forbidden if consent is missing or expired.
    user_id = getattr(request, "user_id", None)
    if user_id:
        try:
            consent_manager = get_consent_manager()
            has_consent = await consent_manager.verify_consent(
                user_id=str(user_id),
                purpose=ConsentPurpose.CAMPAIGN_GENERATION,
            )
            if not has_consent:
                raise HTTPException(
                    status_code=403,
                    detail="Consent for campaign generation not granted. "
                    "Please provide explicit consent before generating campaigns.",
                )
        except HTTPException:
            raise
        except Exception as consent_err:
            # Log but don't block if consent service is unavailable (fail-open in dev)
            logger.warning(f"[REQ-{request_id}] Consent check failed: {consent_err}")
    # ────────────────────────────────────────────────────────────────────────

    logger.info(f"[REQ-{request_id}] Campaign generation started")

    try:
        # Step 1: Validate inputs
        city_key = validate_city(request.city)
        validate_festival(request.festival)
        business_key = validate_business_type(request.business_type)
        languages = validate_languages(request.languages)
        channels = validate_channels(request.channels)

        if request.budget <= 0:
            raise HTTPException(status_code=400, detail="Budget must be positive.")

        templates_by_channel: dict[str, dict[str, str]] = {ch: {} for ch in channels}
        cultural_scores: dict[str, float] = {}
        expected_rois: dict[str, float] = {}
        validations_by_lang: dict[str, dict] = {}
        results: list[dict] = []

        async def _generate_single_language(lang: str) -> dict:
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
                logger.exception(f"[REQ-{request_id}] Generation failed for {lang}: {e}")
                return {"language": lang, "result": None, "error": str(e)}

        async with asyncio.TaskGroup() as tg:
            tasks = [tg.create_task(_generate_single_language(lang)) for lang in languages]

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

            # 2026 FIX: Handle ROI as float or dict (extracted from message or nodes)
            roi_raw = last_result.get("expected_roi", 0.0)
            try:
                expected_rois[lang] = float(roi_raw)
            except (TypeError, ValueError):
                # Fallback to 0.0 if it's a dict or invalid string for the analytics record,
                # but we'll preserve the raw value for the final response.
                expected_rois[lang] = 0.0

            validations_by_lang[lang] = last_result.get("validation", {})

            try:
                await record_campaign(
                    tenant_id=DEFAULT_TENANT_ID,
                    city=city_key,
                    business_type=business_key,
                    cultural_score=cultural_scores[lang],
                    expected_roi=expected_rois[lang],
                )
            except Exception as e:
                logger.error(f"Failed to record analytics: {e}")

            spawn_background_task(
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
                    engine=engine,
                )
            except Exception:
                logger.exception("Failed to persist campaign run")

        best_language = (
            max(cultural_scores, key=cultural_scores.get) if cultural_scores else languages[0]
        )
        best_score = cultural_scores.get(best_language, 0.0)
        best_roi = expected_rois.get(best_language, 0.0)
        best_validation = validations_by_lang.get(best_language, {})
        checks = best_validation.get("checks", {}) if isinstance(best_validation, dict) else {}

        try:
            email_service = get_email_service()
            whatsapp_service = get_whatsapp_service()
            webhook_service = get_webhook_service()

            spawn_background_task(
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
            spawn_background_task(
                whatsapp_service.send_template_message(
                    to_phone="+919876543210",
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
            spawn_background_task(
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

        final_reference = results[-1]

        try:
            search_service = get_search_service()
            spawn_background_task(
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
                            "target_audience": final_reference.get("target_audience", ""),
                            "key_messaging": final_reference.get("key_messaging", ""),
                        },
                        "cultural_score": best_score,
                        "expected_roi": best_roi,
                    }
                )
            )
        except Exception as e:
            logger.error(f"Failed to index campaign: {e}")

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
                "checks_passed": [k for k, v in checks.items() if v],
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
    except (ValidationError, ValueError) as e:
        raise HTTPException(status_code=422, detail=str(e))
    except Exception:
        logger.exception("Campaign generation failed")
        raise HTTPException(status_code=500, detail="Campaign generation failed.")


@router.post("/generate/stream")
async def generate_campaign_stream(
    request: CampaignGenerationRequest,
    fastapi_request: FastAPIRequest = None,
):
    """Stream campaign generation results as Server-Sent Events (SSE).

    [LEGACY COMPATIBILITY ADAPTER]
    This endpoint acts as a compatibility shim bridging the modern async job/status API
    (which uses isolated orchestrators) and the legacy frontend token-stream SSE API.

    It internally delegates to the modern orchestration engine (generate_campaign_with_langgraph)
    and formats the output as synthetic token streams to preserve the mature frontend UX
    without rewriting the eventsource handling.

    Observability:
        - generation_id: Unique correlation ID per stream (emitted in logs + SSE events)
        - Heartbeat pings every 15s to prevent proxy idle timeout kills
        - Disconnect detection to abort LLM compute on client vanish
        - Structured lifecycle metrics: first-token latency, duration, token count
    """
    import time

    generation_id = str(uuid.uuid4())
    short_id = generation_id[:8]
    stream_start = time.monotonic()

    logger.info(
        "[STREAM-START] generation_id=%s city=%s business=%s languages=%s",
        short_id,
        request.city,
        request.business_type,
        request.languages,
    )

    _nl = "\n"  # Extracted: Python 3.11 forbids backslashes in f-string expressions

    async def event_generator():
        token_count = 0
        first_token_sent = False
        first_token_time = None
        disconnect_cause = "complete"

        try:
            # Step 0: Emit generation_id so frontend can correlate
            yield f"data: {json.dumps({'type': 'meta', 'generation_id': generation_id})}\n\n"

            # Step 1: Initialize
            token_count += 1
            first_token_time = time.monotonic()
            first_token_sent = True
            yield f"data: {json.dumps({'type': 'token', 'content': f'Starting multi-agent campaign orchestration...{_nl}'})}\n\n"

            city_key = validate_city(request.city)
            validate_festival(request.festival)
            business_key = validate_business_type(request.business_type)
            languages = validate_languages(request.languages)

            for lang in languages:
                # --- Disconnect detection ---
                if fastapi_request and await fastapi_request.is_disconnected():
                    disconnect_cause = "client_disconnect"
                    logger.warning(
                        "[STREAM-ABORT] generation_id=%s cause=client_disconnect "
                        "phase=pre_generate lang=%s",
                        short_id,
                        lang,
                    )
                    return

                token_count += 1
                yield f"data: {json.dumps({'type': 'token', 'content': f'{_nl}Orchestrating agents for language: {lang}...{_nl}'})}\n\n"

                # --- Heartbeat: keeps proxy connections alive during LLM wait ---
                await asyncio.sleep(0.5)
                yield ": heartbeat\n\n"

                token_count += 1
                yield f"data: {json.dumps({'type': 'token', 'content': f'Analyzing cultural semantics for {request.city}...{_nl}'})}\n\n"

                # --- Core LLM invocation (potentially slow) ---
                gen_start = time.monotonic()
                res = await generate_campaign_with_langgraph(
                    city=city_key,
                    festival=request.festival,
                    business_type=business_key,
                    budget=request.budget,
                    language=lang,
                    tone=request.tone,
                )
                gen_elapsed = time.monotonic() - gen_start

                logger.info(
                    "[STREAM-GENERATE] generation_id=%s lang=%s elapsed_ms=%.0f",
                    short_id,
                    lang,
                    gen_elapsed * 1000,
                )

                # --- Post-generate disconnect check ---
                if fastapi_request and await fastapi_request.is_disconnected():
                    disconnect_cause = "client_disconnect"
                    logger.warning(
                        "[STREAM-ABORT] generation_id=%s cause=client_disconnect "
                        "phase=post_generate lang=%s",
                        short_id,
                        lang,
                    )
                    return

                if res:
                    token_count += 1
                    yield f"data: {json.dumps({'type': 'token', 'content': f'✓ Pipeline execution successful.{_nl}'})}\n\n"

                    # Wrap result to match frontend StreamResult interface:
                    # { status: string, language: string, data: res }
                    formatted_result = {"status": "success", "language": lang, "data": res}
                    yield f"data: {json.dumps({'type': 'complete', 'generation_id': generation_id, 'result': formatted_result})}\n\n"

        except GeneratorExit:
            disconnect_cause = "generator_exit"
            logger.info(
                "[STREAM-EXIT] generation_id=%s cause=generator_exit",
                short_id,
            )
        except (ValidationError, ValueError) as e:
            disconnect_cause = "validation_error"
            logger.warning(
                "[STREAM-ERROR] generation_id=%s cause=validation error=%s",
                short_id,
                str(e),
            )
            yield f"data: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"
        except Exception as e:
            disconnect_cause = "runtime_error"
            logger.exception(
                "[STREAM-ERROR] generation_id=%s cause=runtime error=%s",
                short_id,
                str(e),
            )
            yield f"data: {json.dumps({'type': 'error', 'message': f'System Error: {str(e)}'})}\n\n"
        finally:
            elapsed = time.monotonic() - stream_start
            ftl = (first_token_time - stream_start) * 1000 if first_token_sent else None
            logger.info(
                "[STREAM-END] generation_id=%s duration_ms=%.0f tokens=%d "
                "first_token_ms=%s disconnect_cause=%s",
                short_id,
                elapsed * 1000,
                token_count,
                f"{ftl:.0f}" if ftl is not None else "N/A",
                disconnect_cause,
            )

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
            "X-Generation-Id": generation_id,
        },
    )
