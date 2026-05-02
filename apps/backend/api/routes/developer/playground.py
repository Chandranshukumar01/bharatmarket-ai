from typing import Optional
from fastapi import APIRouter, Query
from .models import PlaygroundSession, APIEndpointInfo

router = APIRouter(tags=["developer-playground"])


@router.get("/playground", response_model=PlaygroundSession)
async def api_playground(
    api_key: Optional[str] = Query(None, description="Optional API key for testing"),
):
    """
    Interactive API playground with try-it-now functionality.

    Test API endpoints directly from the documentation.
    """
    endpoints = [
        APIEndpointInfo(
            path="/api/v1/campaigns/generate",
            method="POST",
            summary="Generate AI campaign",
            description="Create a culturally-appropriate marketing campaign",
            parameters=[
                {
                    "name": "city",
                    "type": "string",
                    "required": True,
                    "example": "Mumbai",
                },
                {
                    "name": "business_type",
                    "type": "string",
                    "required": True,
                    "example": "jewelry",
                },
                {
                    "name": "budget",
                    "type": "number",
                    "required": True,
                    "example": 25000,
                },
                {
                    "name": "festival",
                    "type": "string",
                    "required": False,
                    "example": "Diwali",
                },
            ],
            request_example={
                "city": "Mumbai",
                "business_type": "jewelry",
                "budget": 25000,
                "festival": "Diwali",
                "languages": ["en", "hi"],
                "tone": "festive",
            },
            response_example={
                "campaign_plan": {"timeline": {}, "budget_allocation": {}},
                "templates": {"whatsapp": {}, "sms": {}},
                "cultural_validation": {
                    "score": 0.92,
                    "checks_passed": ["festival_appropriate"],
                },
                "expected_roi": {"predicted": 2.8, "confidence": 0.85},
            },
            try_it_url="/api/v1/campaigns/generate",
        ),
        APIEndpointInfo(
            path="/api/v1/predictions",
            method="POST",
            summary="Get AI forecast",
            description="TimeGPT-powered sales forecasting",
            parameters=[
                {"name": "city", "type": "string", "required": True},
                {
                    "name": "metric",
                    "type": "string",
                    "required": False,
                    "default": "sales",
                },
                {"name": "days", "type": "integer", "required": False, "default": 30},
            ],
            request_example={"city": "Mumbai", "metric": "sales", "days": 30},
            response_example={"forecast": [], "confidence": 0.88, "trend": "upward"},
            try_it_url="/api/v1/predictions",
        ),
        APIEndpointInfo(
            path="/api/v1/campaigns/validate-cultural",
            method="POST",
            summary="Validate cultural fit",
            description="Check content for cultural appropriateness",
            parameters=[
                {"name": "city", "type": "string", "required": True},
                {"name": "festival", "type": "string", "required": True},
                {"name": "content", "type": "string", "required": True},
            ],
            request_example={
                "city": "Mumbai",
                "festival": "Diwali",
                "content": "Celebrate with our festival offers!",
            },
            response_example={
                "is_appropriate": True,
                "score": 0.95,
                "recommendations": [],
            },
            try_it_url="/api/v1/campaigns/validate-cultural",
        ),
        APIEndpointInfo(
            path="/api/v1/health",
            method="GET",
            summary="Health check",
            description="Check API status",
            parameters=[],
            request_example=None,
            response_example={
                "status": "healthy",
                "dependencies": {"postgres": "ok", "redis": "ok"},
            },
            try_it_url="/api/v1/health",
        ),
    ]

    return PlaygroundSession(
        session_id="demo-session",
        api_key=api_key,
        base_url="https://api.bharatmarket.ai",
        endpoints=endpoints,
    )
