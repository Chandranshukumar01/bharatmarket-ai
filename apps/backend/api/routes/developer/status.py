from fastapi import APIRouter

router = APIRouter(tags=["developer-status"])


@router.get("/status")
async def developer_status():
    """
    Get developer portal status and quick links.
    """
    return {
        "status": "active",
        "version": "1.0.0",
        "sdks_available": ["python", "javascript", "php", "go"],
        "documentation": {
            "api_reference": "https://docs.bharatmarket.ai/api",
            "sdks": "https://docs.bharatmarket.ai/sdks",
            "examples": "https://docs.bharatmarket.ai/examples",
            "webhooks": "https://docs.bharatmarket.ai/webhooks",
        },
        "support": {
            "email": "dev-support@bharatmarket.ai",
            "slack": "https://bharatmarket-ai.slack.com",
            "github": "https://github.com/bharatmarket-ai",
            "status_page": "https://status.bharatmarket.ai",
        },
        "getting_started": [
            "1. Get your API key from /admin",
            "2. Download SDK: POST /developer/sdk",
            "3. Try examples: GET /developer/examples",
            "4. Test in playground: GET /developer/playground",
        ],
    }
