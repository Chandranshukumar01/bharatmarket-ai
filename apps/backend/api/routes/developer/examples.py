from typing import Optional
from fastapi import APIRouter, Query
from .models import CodeExample

router = APIRouter(tags=["developer-examples"])


@router.get("/examples")
async def get_code_examples(
    language: Optional[str] = Query(None, description="Filter by language"),
    use_case: Optional[str] = Query(
        None, description="Filter by use case (campaign, forecast, validation)"
    ),
):
    """
    Get ready-to-use code examples for common use cases.

    Examples are production-ready and copy-paste friendly.
    """
    examples = [
        CodeExample(
            title="Quick Campaign Generation",
            description="Generate your first campaign in 3 lines",
            language="python",
            code="""from bharatmarket import BharatMarketClient

client = BharatMarketClient(api_key="{YOUR_API_KEY}")
campaign = client.generate_campaign(
    city="Mumbai",
    business_type="jewelry",
    budget=25000
)
print(campaign["templates"]["whatsapp"]["en"])
""",
            output_preview="🎉 Special Diwali Offer! Get 20% off on all jewelry...",
        ),
        CodeExample(
            title="Batch Campaign Generation",
            description="Generate campaigns for multiple cities",
            language="python",
            code="""from bharatmarket import BharatMarketClient
import asyncio

client = BharatMarketClient(api_key="{YOUR_API_KEY}")

cities = ["Mumbai", "Delhi", "Bangalore", "Chennai"]
tasks = [
    client.generate_campaign(
        city=city,
        business_type="fashion",
        budget=50000,
        festival="Diwali"
    )
    for city in cities
]

campaigns = await asyncio.gather(*tasks)
for city, campaign in zip(cities, campaigns):
    print(f"{city}: ROI {campaign['expected_roi']['predicted']}x")
""",
            output_preview="Mumbai: ROI 2.8x\nDelhi: ROI 3.1x\nBangalore: ROI 2.5x\nChennai: ROI 2.9x",
        ),
        CodeExample(
            title="Sales Forecasting",
            description="Get AI-powered sales predictions",
            language="javascript",
            code="""const { BharatMarketClient } = require('@bharatmarket/ai');

const client = BharatMarketClient({ apiKey: '{YOUR_API_KEY}' });

async function getForecast() {
  const forecast = await client.getForecast({
    city: 'Mumbai',
    metric: 'sales',
    days: 30,
    festival: 'Diwali'
  });

  console.log('Expected uplift:', forecast.expected_uplift_percent + '%');
  console.log('Confidence:', forecast.confidence);
}

getForecast();
""",
            output_preview="Expected uplift: 35%\nConfidence: 0.88",
        ),
        CodeExample(
            title="Cultural Validation",
            description="Validate content before publishing",
            language="php",
            code="""<?php
require_once 'vendor/autoload.php';

use BharatMarket\\Client;

$client = new Client(['api_key' => '{YOUR_API_KEY}']);

$result = $client->validateCultural(
    'Mumbai',
    'Diwali',
    'Celebrate with fireworks and sweets!'
);

if ($result['is_appropriate']) {
    echo "✅ Content is culturally appropriate\\n";
    echo "Score: " . $result['score'];
} else {
    echo "⚠️ Issues found: " . implode(', ', $result['issues']);
}
""",
            output_preview="✅ Content is culturally appropriate\nScore: 0.94",
        ),
    ]

    # Filter by language if specified
    if language:
        language_map = {
            "python": "python",
            "javascript": "javascript",
            "js": "javascript",
            "php": "php",
        }
        target_lang = language_map.get(language.lower(), language.lower())
        examples = [e for e in examples if e.language == target_lang]

    # Filter by use case if specified
    if use_case:
        use_case_map = {
            "campaign": ["Campaign", "Batch Campaign"],
            "forecast": ["Forecast", "Prediction"],
            "validation": ["Validation", "Validate"],
        }
        keywords = use_case_map.get(use_case.lower(), [use_case])
        examples = [
            e
            for e in examples
            if any(
                kw.lower() in e.title.lower() or kw.lower() in e.description.lower()
                for kw in keywords
            )
        ]

    return {
        "examples": examples,
        "total": len(examples),
        "filters_applied": {"language": language, "use_case": use_case},
    }
