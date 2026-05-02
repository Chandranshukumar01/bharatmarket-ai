import re
from fastapi import APIRouter, HTTPException
from .models import SDKDownloadRequest, SDKInfo
from backend.domain.common.sdk_generator_templates import SDK_TEMPLATES

router = APIRouter(tags=["developer-sdk"])


@router.post("/sdk", response_model=SDKInfo)
async def generate_sdk(request: SDKDownloadRequest):
    """
    Generate a custom SDK for your preferred programming language.

    Available languages:
    - **python**: Full-featured async/sync client
    - **javascript**: Browser and Node.js compatible
    - **php**: Composer-ready package
    - **go**: Production-ready Go client
    """
    language = request.language.lower()

    if language not in SDK_TEMPLATES:
        raise HTTPException(
            status_code=400,
            detail=f"Language '{request.language}' not supported. Available: {list(SDK_TEMPLATES.keys())}",
        )

    code = SDK_TEMPLATES[language]

    # Embed API key if provided (for copy-paste convenience)
    if request.api_key:
        # Prevent client-side code injection by allowing only alphanumeric and basic chars
        sanitized_key = re.sub(r"[^a-zA-Z0-9_\-]", "", request.api_key)
        if sanitized_key:
            code = code.replace("your_api_key_here", sanitized_key)
            code = code.replace("your_key", sanitized_key)
            code = code.replace("your_api_key", sanitized_key)

    installation_commands = {
        "python": "pip install bharatmarket-ai",
        "javascript": "npm install @bharatmarket/ai",
        "php": "composer require bharatmarket/ai",
        "go": "go get github.com/bharatmarket/ai-go",
    }

    examples = [
        {
            "title": "Generate Campaign",
            "description": "Create a culturally-aware marketing campaign",
        },
        {
            "title": "Get Forecast",
            "description": "AI-powered sales forecasting",
        },
        {
            "title": "Validate Content",
            "description": "Check content for cultural appropriateness",
        },
    ]

    return SDKInfo(
        language=language,
        version=request.version,
        code=code,
        installation=installation_commands.get(language, f"Install {language} SDK"),
        documentation_url=f"https://docs.bharatmarket.ai/sdks/{language}",
        examples=examples,
    )
