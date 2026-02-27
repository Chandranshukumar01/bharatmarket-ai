"""Developer Experience Portal & SDK Generation.

Provides interactive API playground, auto-generated SDKs,
and developer-friendly documentation.

Day 17: Competitive Moat - Developer ecosystem and platform lock-in.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

router = APIRouter(prefix="/developer", tags=["developer"])


# ============ Pydantic Models ============


class SDKDownloadRequest(BaseModel):
    """Request to generate an SDK."""

    language: str = Field(
        ..., description="Programming language (python, javascript, php, go)"
    )
    version: str = Field(default="latest", description="SDK version")
    api_key: Optional[str] = Field(None, description="API key to embed in SDK")


class SDKInfo(BaseModel):
    """SDK information response."""

    language: str
    version: str
    code: str
    installation: str
    documentation_url: str
    examples: List[Dict[str, str]]


class APIEndpointInfo(BaseModel):
    """API endpoint information."""

    path: str
    method: str
    summary: str
    description: str
    parameters: List[Dict[str, Any]]
    request_example: Optional[Dict[str, Any]]
    response_example: Optional[Dict[str, Any]]
    try_it_url: str


class PlaygroundSession(BaseModel):
    """Interactive playground session."""

    session_id: str
    api_key: Optional[str]
    base_url: str = "https://api.bharatmarket.ai"
    endpoints: List[APIEndpointInfo]


class CodeExample(BaseModel):
    """Code example for a specific use case."""

    title: str
    description: str
    language: str
    code: str
    output_preview: Optional[str]


# ============ SDK Generators ============

SDK_TEMPLATES = {
    "python": '''"""BharatMarket AI Python SDK

Auto-generated SDK for BharatMarket AI API.
"""

import httpx
from typing import Dict, Any, Optional, List

class BharatMarketClient:
    """
    Official Python client for BharatMarket AI API.
    
    Features:
    - Campaign generation with cultural intelligence
    - Festival-based forecasting
    - Multi-language support
    - Real-time analytics
    
    Example:
        client = BharatMarketClient(api_key="your_key")
        campaign = client.generate_campaign(
            city="Mumbai",
            business_type="jewelry",
            budget=25000
        )
    """
    
    def __init__(self, api_key: str, base_url: str = "https://api.bharatmarket.ai"):
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.client = httpx.Client(
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "X-API-Version": "1"
            },
            timeout=30.0
        )
    
    def generate_campaign(
        self,
        city: str,
        business_type: str,
        budget: float,
        festival: Optional[str] = None,
        languages: Optional[List[str]] = None,
        tone: str = "professional"
    ) -> Dict[str, Any]:
        """
        Generate AI-powered marketing campaign.
        
        Args:
            city: Target city (e.g., "Mumbai", "Delhi")
            business_type: Type of business (e.g., "jewelry", "fashion")
            budget: Campaign budget in INR
            festival: Optional festival context
            languages: Languages for campaign (default: ["en"])
            tone: Tone of campaign ("professional", "festive", "casual")
        
        Returns:
            Campaign plan with templates for multiple channels
        """
        payload = {
            "city": city,
            "business_type": business_type,
            "budget": budget,
            "festival": festival,
            "languages": languages or ["en"],
            "tone": tone
        }
        
        response = self.client.post(
            f"{self.base_url}/api/v1/campaigns/generate",
            json=payload
        )
        response.raise_for_status()
        return response.json()
    
    def get_forecast(
        self,
        city: str,
        metric: str = "sales",
        days: int = 30,
        festival: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Get AI-powered sales forecast.
        
        Args:
            city: Target city
            metric: Metric to forecast ("sales", "traffic", "engagement")
            days: Forecast horizon in days
            festival: Optional festival to include in forecast
        
        Returns:
            Forecast with confidence intervals
        """
        payload = {
            "city": city,
            "metric": metric,
            "days": days,
            "festival": festival
        }
        
        response = self.client.post(
            f"{self.base_url}/api/v1/predictions",
            json=payload
        )
        response.raise_for_status()
        return response.json()
    
    def validate_cultural(
        self,
        city: str,
        festival: str,
        content: str
    ) -> Dict[str, Any]:
        """
        Validate content for cultural appropriateness.
        
        Args:
            city: Target city
            festival: Festival context
            content: Content to validate
        
        Returns:
            Validation score and recommendations
        """
        payload = {
            "city": city,
            "festival": festival,
            "content": content
        }
        
        response = self.client.post(
            f"{self.base_url}/api/v1/campaigns/validate-cultural",
            json=payload
        )
        response.raise_for_status()
        return response.json()
    
    def get_analytics(
        self,
        city: Optional[str] = None,
        days: int = 30
    ) -> Dict[str, Any]:
        """
        Get campaign analytics.
        
        Args:
            city: Optional city filter
            days: Analysis period in days
        
        Returns:
            Aggregated analytics
        """
        params = {"days": days}
        if city:
            params["city"] = city
        
        response = self.client.get(
            f"{self.base_url}/api/v1/analytics/dashboard",
            params=params
        )
        response.raise_for_status()
        return response.json()
    
    def get_templates(
        self,
        city: str,
        festival: str
    ) -> Dict[str, Any]:
        """
        Get pre-built campaign templates.
        
        Args:
            city: Target city
            festival: Festival context
        
        Returns:
            Template collection with cultural insights
        """
        response = self.client.get(
            f"{self.base_url}/api/v1/campaigns/templates/{city}/{festival}"
        )
        response.raise_for_status()
        return response.json()


# Usage example
if __name__ == "__main__":
    client = BharatMarketClient(api_key="your_api_key_here")
    
    # Generate campaign
    campaign = client.generate_campaign(
        city="Mumbai",
        business_type="jewelry",
        budget=25000,
        festival="Diwali"
    )
    print(f"Campaign generated: {campaign}")
    
    # Get forecast
    forecast = client.get_forecast(city="Mumbai", days=30)
    print(f"Sales forecast: {forecast}")
''',
    "javascript": """/**
 * BharatMarket AI JavaScript SDK
 * 
 * Official JavaScript/TypeScript client for BharatMarket AI API.
 * Works in Node.js and browsers.
 * 
 * @example
 * const client = new BharatMarketClient({ apiKey: 'your_key' });
 * const campaign = await client.generateCampaign({
 *   city: 'Mumbai',
 *   businessType: 'jewelry',
 *   budget: 25000
 * });
 */

class BharatMarketClient {
  /**
   * Create a new BharatMarket AI client
   * @param {Object} options
   * @param {string} options.apiKey - Your API key
   * @param {string} [options.baseUrl] - API base URL
   */
  constructor({ apiKey, baseUrl = 'https://api.bharatmarket.ai' }) {
    this.apiKey = apiKey;
    this.baseUrl = baseUrl.replace(/\/$/, '');
    this.headers = {
      'Authorization': `Bearer ${apiKey}`,
      'Content-Type': 'application/json',
      'X-API-Version': '1'
    };
  }

  /**
   * Make API request
   * @private
   */
  async _request(endpoint, options = {}) {
    const url = `${this.baseUrl}${endpoint}`;
    const response = await fetch(url, {
      ...options,
      headers: { ...this.headers, ...options.headers }
    });
    
    if (!response.ok) {
      throw new Error(`API error: ${response.status} ${response.statusText}`);
    }
    
    return response.json();
  }

  /**
   * Generate AI-powered marketing campaign
   * @param {Object} params
   * @param {string} params.city - Target city
   * @param {string} params.businessType - Business type
   * @param {number} params.budget - Budget in INR
   * @param {string} [params.festival] - Festival context
   * @param {string[]} [params.languages] - Languages
   * @param {string} [params.tone] - Campaign tone
   * @returns {Promise<Object>} Generated campaign
   */
  async generateCampaign({
    city,
    businessType,
    budget,
    festival,
    languages = ['en'],
    tone = 'professional'
  }) {
    return this._request('/api/v1/campaigns/generate', {
      method: 'POST',
      body: JSON.stringify({
        city,
        business_type: businessType,
        budget,
        festival,
        languages,
        tone
      })
    });
  }

  /**
   * Get sales forecast
   * @param {Object} params
   * @param {string} params.city - Target city
   * @param {string} [params.metric] - Metric to forecast
   * @param {number} [params.days] - Forecast days
   * @returns {Promise<Object>} Forecast data
   */
  async getForecast({ city, metric = 'sales', days = 30, festival }) {
    return this._request('/api/v1/predictions', {
      method: 'POST',
      body: JSON.stringify({ city, metric, days, festival })
    });
  }

  /**
   * Validate content culturally
   * @param {Object} params
   * @param {string} params.city - Target city
   * @param {string} params.festival - Festival context
   * @param {string} params.content - Content to validate
   * @returns {Promise<Object>} Validation result
   */
  async validateCultural({ city, festival, content }) {
    return this._request('/api/v1/campaigns/validate-cultural', {
      method: 'POST',
      body: JSON.stringify({ city, festival, content })
    });
  }

  /**
   * Get campaign templates
   * @param {string} city - Target city
   * @param {string} festival - Festival
   * @returns {Promise<Object>} Templates
   */
  async getTemplates(city, festival) {
    return this._request(`/api/v1/campaigns/templates/${city}/${festival}`);
  }

  /**
   * Get analytics
   * @param {Object} [params]
   * @param {string} [params.city] - City filter
   * @param {number} [params.days] - Days to analyze
   * @returns {Promise<Object>} Analytics data
   */
  async getAnalytics({ city, days = 30 } = {}) {
    const query = new URLSearchParams({ days: String(days) });
    if (city) query.append('city', city);
    return this._request(`/api/v1/analytics/dashboard?${query}`);
  }
}

// Export for both CommonJS and ES modules
if (typeof module !== 'undefined' && module.exports) {
  module.exports = { BharatMarketClient };
}
if (typeof window !== 'undefined') {
  window.BharatMarketClient = BharatMarketClient;
}
""",
    "php": """<?php
/**
 * BharatMarket AI PHP SDK
 * 
 * Official PHP client for BharatMarket AI API.
 * 
 * @example
 * $client = new BharatMarketClient(['api_key' => 'your_key']);
 * $campaign = $client->generateCampaign([
 *   'city' => 'Mumbai',
 *   'business_type' => 'jewelry',
 *   'budget' => 25000
 * ]);
 */

class BharatMarketClient {
    private string $apiKey;
    private string $baseUrl;
    private array $headers;
    
    /**
     * Constructor
     * 
     * @param array $config Configuration array with api_key
     */
    public function __construct(array $config) {
        $this->apiKey = $config['api_key'];
        $this->baseUrl = rtrim($config['base_url'] ?? 'https://api.bharatmarket.ai', '/');
        $this->headers = [
            'Authorization: Bearer ' . $this->apiKey,
            'Content-Type: application/json',
            'X-API-Version: 1'
        ];
    }
    
    /**
     * Make API request
     * 
     * @param string $endpoint API endpoint
     * @param string $method HTTP method
     * @param array $data Request data
     * @return array Response data
     * @throws Exception On API error
     */
    private function request(string $endpoint, string $method = 'GET', array $data = []): array {
        $url = $this->baseUrl . $endpoint;
        $ch = curl_init($url);
        
        curl_setopt($ch, CURLOPT_RETURNTRANSFER, true);
        curl_setopt($ch, CURLOPT_HTTPHEADER, $this->headers);
        
        if ($method === 'POST') {
            curl_setopt($ch, CURLOPT_POST, true);
            curl_setopt($ch, CURLOPT_POSTFIELDS, json_encode($data));
        }
        
        $response = curl_exec($ch);
        $httpCode = curl_getinfo($ch, CURLINFO_HTTP_CODE);
        curl_close($ch);
        
        if ($httpCode !== 200) {
            throw new Exception("API error: HTTP $httpCode");
        }
        
        return json_decode($response, true);
    }
    
    /**
     * Generate AI-powered marketing campaign
     * 
     * @param array $params Campaign parameters
     * @return array Generated campaign
     */
    public function generateCampaign(array $params): array {
        $defaults = [
            'languages' => ['en'],
            'tone' => 'professional',
            'channels' => ['whatsapp', 'sms']
        ];
        $payload = array_merge($defaults, $params);
        
        return $this->request('/api/v1/campaigns/generate', 'POST', $payload);
    }
    
    /**
     * Get sales forecast
     * 
     * @param string $city Target city
     * @param string $metric Metric to forecast
     * @param int $days Forecast days
     * @return array Forecast data
     */
    public function getForecast(string $city, string $metric = 'sales', int $days = 30): array {
        return $this->request('/api/v1/predictions', 'POST', [
            'city' => $city,
            'metric' => $metric,
            'days' => $days
        ]);
    }
    
    /**
     * Validate content culturally
     * 
     * @param string $city Target city
     * @param string $festival Festival context
     * @param string $content Content to validate
     * @return array Validation result
     */
    public function validateCultural(string $city, string $festival, string $content): array {
        return $this->request('/api/v1/campaigns/validate-cultural', 'POST', [
            'city' => $city,
            'festival' => $festival,
            'content' => $content
        ]);
    }
    
    /**
     * Get campaign templates
     * 
     * @param string $city Target city
     * @param string $festival Festival
     * @return array Templates
     */
    public function getTemplates(string $city, string $festival): array {
        return $this->request("/api/v1/campaigns/templates/$city/$festival", 'GET');
    }
}
""",
    "go": """// BharatMarket AI Go SDK
//
// Official Go client for BharatMarket AI API.
//
// Example:
//     client := bharatmarket.NewClient("your_api_key")
//     campaign, err := client.GenerateCampaign(ctx, bharatmarket.GenerateCampaignRequest{
//         City:         "Mumbai",
//         BusinessType: "jewelry",
//         Budget:       25000,
//     })

package bharatmarket

import (
    "bytes"
    "context"
    "encoding/json"
    "fmt"
    "net/http"
    "time"
)

// Client is the main SDK client
type Client struct {
    apiKey  string
    baseURL string
    client  *http.Client
}

// ClientOption configures the client
type ClientOption func(*Client)

// NewClient creates a new BharatMarket AI client
func NewClient(apiKey string, opts ...ClientOption) *Client {
    c := &Client{
        apiKey:  apiKey,
        baseURL: "https://api.bharatmarket.ai",
        client: &http.Client{
            Timeout: 30 * time.Second,
        },
    }
    
    for _, opt := range opts {
        opt(c)
    }
    
    return c
}

// WithBaseURL sets a custom base URL
func WithBaseURL(url string) ClientOption {
    return func(c *Client) {
        c.baseURL = url
    }
}

// WithHTTPClient sets a custom HTTP client
func WithHTTPClient(client *http.Client) ClientOption {
    return func(c *Client) {
        c.client = client
    }
}

func (c *Client) doRequest(ctx context.Context, method, endpoint string, body interface{}) (*http.Response, error) {
    url := c.baseURL + endpoint
    
    var bodyReader *bytes.Reader
    if body != nil {
        jsonBody, err := json.Marshal(body)
        if err != nil {
            return nil, err
        }
        bodyReader = bytes.NewReader(jsonBody)
    } else {
        bodyReader = bytes.NewReader([]byte{})
    }
    
    req, err := http.NewRequestWithContext(ctx, method, url, bodyReader)
    if err != nil {
        return nil, err
    }
    
    req.Header.Set("Authorization", "Bearer "+c.apiKey)
    req.Header.Set("Content-Type", "application/json")
    req.Header.Set("X-API-Version", "1")
    
    return c.client.Do(req)
}

// GenerateCampaignRequest represents a campaign generation request
type GenerateCampaignRequest struct {
    City         string   `json:"city"`
    BusinessType string   `json:"business_type"`
    Budget       float64  `json:"budget"`
    Festival     string   `json:"festival,omitempty"`
    Languages    []string `json:"languages,omitempty"`
    Tone         string   `json:"tone,omitempty"`
    Channels     []string `json:"channels,omitempty"`
}

// CampaignResponse represents a generated campaign
type CampaignResponse struct {
    CampaignPlan struct {
        Timeline        map[string]interface{} `json:"timeline"`
        BudgetAllocation map[string]interface{} `json:"budget_allocation"`
    } `json:"campaign_plan"`
    Templates map[string]interface{} `json:"templates"`
    CulturalValidation struct {
        Score        float64  `json:"score"`
        ChecksPassed []string `json:"checks_passed"`
    } `json:"cultural_validation"`
    ExpectedROI struct {
        Predicted  float64 `json:"predicted"`
        Confidence float64 `json:"confidence"`
    } `json:"expected_roi"`
}

// GenerateCampaign generates an AI-powered marketing campaign
func (c *Client) GenerateCampaign(ctx context.Context, req GenerateCampaignRequest) (*CampaignResponse, error) {
    resp, err := c.doRequest(ctx, "POST", "/api/v1/campaigns/generate", req)
    if err != nil {
        return nil, err
    }
    defer resp.Body.Close()
    
    if resp.StatusCode != http.StatusOK {
        return nil, fmt.Errorf("API error: %s", resp.Status)
    }
    
    var result CampaignResponse
    if err := json.NewDecoder(resp.Body).Decode(&result); err != nil {
        return nil, err
    }
    
    return &result, nil
}
""",
}


# ============ API Endpoints ============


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
        code = code.replace("your_api_key_here", request.api_key)
        code = code.replace("your_key", request.api_key)
        code = code.replace("your_api_key", request.api_key)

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

client = BharatMarketClient(api_key="your_key")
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

client = BharatMarketClient(api_key="your_key")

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

const client = new BharatMarketClient({ apiKey: 'your_key' });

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

$client = new Client(['api_key' => 'your_key']);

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
            if any(kw in e.title or kw in e.description for kw in keywords)
        ]

    return {
        "examples": examples,
        "total": len(examples),
        "filters_applied": {"language": language, "use_case": use_case},
    }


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
