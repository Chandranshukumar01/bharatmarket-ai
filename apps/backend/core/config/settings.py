# BharatMarket AI - Configuration Settings

from pydantic_settings import BaseSettings
from pydantic import Field, field_validator, SecretStr
from typing import List
from functools import lru_cache


class Settings(BaseSettings):
    """Application configuration loaded from environment variables."""

    # ============================================
    # Application Settings
    # ============================================
    app_name: str = "BharatMarket AI"
    app_env: str = "development"
    debug: bool = False
    log_level: str = "INFO"
    version: str = "0.1.0"

    @property
    def app_version(self) -> str:
        """Alias for version attribute."""
        return self.version

    # ============================================
    # Monitoring & Error Tracking
    # ============================================
    sentry_dsn: str = Field(default="", env="SENTRY_DSN")

    # ============================================
    # API Keys
    # ============================================
    google_api_key: str = Field(default="", env="GOOGLE_API_KEY")
    google_model: str = Field(default="gemini-2.5-flash-lite", env="GOOGLE_MODEL")
    openai_api_key: str = Field(default="", env="OPENAI_API_KEY")
    timegpt_api_key: str = Field(default="", env="TIMEGPT_API_KEY")
    timegpt_model: str = Field(default="timegpt-1", env="TIMEGPT_MODEL")
    langfuse_public_key: str = Field(default="", env="LANGFUSE_PUBLIC_KEY")
    langfuse_secret_key: str = Field(default="", env="LANGFUSE_SECRET_KEY")
    langfuse_host: str = Field(
        default="https://cloud.langfuse.com", env="LANGFUSE_HOST"
    )

    # Email Service (Resend)
    resend_api_key: str = Field(default="", env="RESEND_API_KEY")
    resend_signing_secret: str = Field(default="", env="RESEND_SIGNING_SECRET")

    # Webhook Service
    webhook_secret: str = Field(default="", env="WEBHOOK_SECRET")

    # WhatsApp Service
    whatsapp_api_key: str = Field(default="", env="WHATSAPP_API_KEY")
    whatsapp_phone_number_id: str = Field(default="", env="WHATSAPP_PHONE_NUMBER_ID")

    # ============================================
    # Database Configuration
    # ============================================
    database_url: str = Field(
        default="sqlite:///./data/bharatmarket.db", env="DATABASE_URL"
    )
    redis_url: str = Field(default="redis://localhost:6379/0", env="REDIS_URL")
    chroma_persist_directory: str = Field(
        default="./data/embeddings/chromadb", env="CHROMA_PERSIST_DIRECTORY"
    )
    chroma_collection_name: str = Field(
        default="bharatmarket_campaigns", env="CHROMA_COLLECTION_NAME"
    )

    neo4j_uri: str = Field(default="bolt://localhost:7687", env="NEO4J_URI")
    neo4j_user: str = Field(default="neo4j", env="NEO4J_USER")
    neo4j_password: str = Field(default="", env="NEO4J_PASSWORD")
    neo4j_vector_index: str = Field(
        default="festival_embeddings", env="NEO4J_VECTOR_INDEX"
    )
    neo4j_vector_dimensions: int = Field(default=768, env="NEO4J_VECTOR_DIMENSIONS")
    neo4j_vector_similarity: str = Field(
        default="cosine", env="NEO4J_VECTOR_SIMILARITY"
    )

    # ============================================
    # Supabase Settings (Added for Zero Cost Stack)
    # ============================================
    supabase_url: str = Field(default="", env="SUPABASE_URL")
    supabase_key: str = Field(default="", env="SUPABASE_KEY")
    supabase_service_key: str = Field(default="", env="SUPABASE_SERVICE_KEY")

    clerk_publishable_key: str = Field(default="", env="CLERK_PUBLISHABLE_KEY")
    clerk_secret_key: str = Field(default="", env="CLERK_SECRET_KEY")
    clerk_frontend_api: str = Field(default="", env="CLERK_FRONTEND_API")

    # ============================================
    # Target Scope (Confirmed)
    # ============================================
    target_cities: List[str] = ["jaipur", "lucknow", "surat", "mumbai"]
    target_languages: List[str] = ["hindi", "gujarati", "tamil", "english"]
    target_business_types: List[str] = [
        "jewelry",
        "textiles",
        "electronics",
        "retail",
        "food",
        "fashion",
        "decor",
    ]

    # ============================================
    # Model Configuration
    # ============================================
    llm_model: str = "gemini-1.5-flash"
    llm_temperature: float = 0.4  # Reduced for consistent cultural outputs
    llm_max_tokens: int = 2048
    indicbert_model: str = "ai4bharat/indic-bert"
    langgraph_checkpointer: str = Field(default="memory", env="LANGGRAPH_CHECKPOINTER")
    langgraph_postgres_url: str = Field(default="", env="LANGGRAPH_POSTGRES_URL")

    # ============================================
    # Feature Flags
    # ============================================
    enable_cultural_safety_check: bool = True
    enable_confidence_scoring: bool = True
    enable_observability: bool = True

    # ============================================
    # Environment-Specific Feature Flags
    # ============================================
    enable_timegpt: bool = Field(default=True, env="ENABLE_TIMEGPT")
    enable_vector_search: bool = Field(default=True, env="ENABLE_VECTOR_SEARCH")
    enable_email_notifications: bool = Field(
        default=True, env="ENABLE_EMAIL_NOTIFICATIONS"
    )
    enable_webhooks: bool = Field(default=False, env="ENABLE_WEBHOOKS")
    enable_pdf_export: bool = Field(default=True, env="ENABLE_PDF_EXPORT")
    enable_ab_testing: bool = Field(default=True, env="ENABLE_AB_TESTING")
    enable_self_healing: bool = Field(default=False, env="ENABLE_SELF_HEALING")
    test_mode: bool = Field(default=False, env="TEST_MODE")
    demo_mode: bool = Field(default=False, env="DEMO_MODE")

    # ============================================
    # TimeGPT Configuration (Free Tier: 1000 calls/month)
    # ============================================
    timegpt_rate_limit_calls: int = Field(default=1000, env="TIMEGPT_RATE_LIMIT_CALLS")
    timegpt_cache_ttl_hours: int = Field(default=24, env="TIMEGPT_CACHE_TTL_HOURS")
    timegpt_fallback_enabled: bool = Field(default=True, env="TIMEGPT_FALLBACK_ENABLED")

    # ============================================
    # Vector Search Configuration (Gemini Embeddings)
    # ============================================
    gemini_embedding_model: str = Field(
        default="models/text-embedding-004", env="GEMINI_EMBEDDING_MODEL"
    )
    vector_search_max_results: int = Field(default=10, env="VECTOR_SEARCH_MAX_RESULTS")
    embedding_batch_size: int = Field(default=100, env="EMBEDDING_BATCH_SIZE")
    vector_search_hybrid_weight: float = Field(
        default=0.7, env="VECTOR_SEARCH_HYBRID_WEIGHT"
    )

    # ============================================
    # JWT & Session Security
    # ============================================
    jwt_secret_key: str = Field(default="", env="JWT_SECRET_KEY")
    jwt_algorithm: str = Field(default="HS256", env="JWT_ALGORITHM")
    jwt_access_token_expire_minutes: int = Field(
        default=15, env="JWT_ACCESS_TOKEN_EXPIRE_MINUTES"
    )
    jwt_refresh_token_expire_days: int = Field(
        default=7, env="JWT_REFRESH_TOKEN_EXPIRE_DAYS"
    )

    # ============================================
    # Security & Rate Limiting
    # ============================================
    api_key: str = Field(default="", env="API_KEY")
    admin_api_key: str = Field(default="", env="ADMIN_API_KEY")
    rate_limit_requests: int = Field(default=100, env="RATE_LIMIT_REQUESTS")
    rate_limit_window: int = Field(default=60, env="RATE_LIMIT_WINDOW")

    max_request_body_bytes: int = Field(default=1048576, env="MAX_REQUEST_BODY_BYTES")

    # Bearer token for Prometheus /metrics endpoint authentication
    # Token is used to secure metrics endpoint - Prometheus adds Bearer prefix automatically
    metrics_secret_token: SecretStr = Field(
        default="",
        env="METRICS_SECRET_TOKEN",
        description="Bearer token for Prometheus /metrics endpoint authentication",
    )

    # ============================================
    # CORS
    # ============================================
    cors_origins: List[str] = Field(
        default_factory=lambda: [
            "http://localhost:3000",
            "https://localhost:3000",
            "https://bharatmarket-l0tbuanfw-chandranshu-kumars-projects.vercel.app",
        ],
        env="CORS_ORIGINS",
    )
    cors_origin_regex: str = Field(
        # Keep regex narrowly scoped; explicit hosted origins belong in cors_origins.
        default=r"^https?://localhost:\d+$",
        env="CORS_ORIGIN_REGEX",
    )
    cors_allow_methods: List[str] = Field(
        default_factory=lambda: ["GET", "POST", "PUT", "DELETE", "OPTIONS", "PATCH"],
        env="CORS_ALLOW_METHODS",
    )
    cors_allow_headers: List[str] = Field(
        default_factory=lambda: [
            "Content-Type",
            "Authorization",
            "Accept",
            "Origin",
            "X-Requested-With",
            "X-API-Key",
        ],
        env="CORS_ALLOW_HEADERS",
    )
    cors_allow_credentials: bool = Field(default=True, env="CORS_ALLOW_CREDENTIALS")

    @field_validator(
        "test_mode",
        "demo_mode",
        "enable_timegpt",
        "enable_vector_search",
        mode="before",
    )
    @classmethod
    def strip_boolean_spaces(cls, v):
        """Strip trailing spaces from string booleans to prevent pydantic parser errors."""
        if isinstance(v, str):
            return v.strip()
        return v

    @field_validator(
        "rate_limit_requests",
        "rate_limit_window",
        "max_request_body_bytes",
        "neo4j_vector_dimensions",
        mode="before",
    )
    @classmethod
    def validate_positive_int(cls, v):
        if v is None:
            raise ValueError("Value is required and must be greater than zero")
        try:
            val = int(v)
            if val <= 0:
                raise ValueError("Value must be greater than zero")
            return val
        except (ValueError, TypeError):
            raise ValueError("Invalid positive integer configuration value")

    @field_validator("google_api_key", mode="after")
    @classmethod
    def validate_google_api_key(cls, v):
        """Validate that Google API key is set in production."""
        import os

        env = os.getenv("APP_ENV", "development")
        if env == "production" and (
            not v or v == "your-key-here" or v == "YOUR_KEY_HERE"
        ):
            raise ValueError("GOOGLE_API_KEY is required in production environment")
        return v

    @field_validator("jwt_secret_key", "clerk_secret_key", mode="after")
    @classmethod
    def validate_security_keys(cls, v, info):
        """Validate that essential security keys are set in production."""
        import os

        env = os.getenv("APP_ENV", "development")
        if env == "production" and (not v or len(v) < 16):
            raise ValueError(
                f"{info.field_name} is missing or too short (min 16 chars) in production environment"
            )
        return v

    @field_validator("metrics_secret_token", mode="after")
    @classmethod
    def validate_metrics_token(cls, v, info):
        """Validate that metrics token is set in production."""
        import os

        env = os.getenv("APP_ENV", "development")
        # Extract string value if it's a SecretStr
        val = v.get_secret_value() if hasattr(v, "get_secret_value") else str(v)

        if env == "production" and not val:
            raise ValueError(
                "METRICS_SECRET_TOKEN is required in production environment"
            )
        return v

    @field_validator("database_url", mode="after")
    @classmethod
    def validate_database_url(cls, v):
        """Validate that database URL is properly configured."""
        import os

        env = os.getenv("APP_ENV", "development")
        if env == "production":
            if not v or v == "sqlite:///./data/bharatmarket.db":
                raise ValueError(
                    "DATABASE_URL must be set to a PostgreSQL URL in production (SQLite not suitable for production)"
                )
            if not v.startswith(("postgres", "postgresql")):
                raise ValueError(
                    "DATABASE_URL must be a PostgreSQL connection string in production"
                )
        return v

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"  # Allow extra env vars not defined in Settings

    @property
    def environment(self) -> str:
        """Return current environment for observability tools."""
        return self.app_env

    @property
    def is_production(self) -> bool:
        """Return True if environment is production or staging.

        Security Note: DEBUG flag is intentionally ignored in production.
        Setting DEBUG=True in production will NOT enable debug endpoints.
        This prevents accidental exposure via misconfiguration.
        """
        return self.app_env in ("production", "staging")


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


# City configurations with regional context
CITY_CONFIG = {
    "jaipur": {
        "state": "Rajasthan",
        "region": "North India",
        "tier": 2,
        "primary_language": "hindi",
        "secondary_languages": ["english", "marwari"],
        "key_festivals": ["diwali", "teej", "gangaur", "holi"],
        "key_sectors": ["jewelry", "textiles", "handicrafts", "tourism"],
        "cultural_notes": {
            "color_preferences": ["pink", "orange", "gold"],
            "pricing_psychology": "odd_endings_preferred",  # ₹999, ₹1499
            "communication_style": "warm_traditional",
        },
    },
    "lucknow": {
        "state": "Uttar Pradesh",
        "region": "Central India",
        "tier": 2,
        "primary_language": "hindi",
        "secondary_languages": ["english", "urdu"],
        "key_festivals": ["diwali", "eid", "holi", "navratri"],
        "key_sectors": ["textiles", "chikan_embroidery", "food", "electronics"],
        "cultural_notes": {
            "color_preferences": ["white", "pastel", "gold"],
            "pricing_psychology": "round_numbers_preferred",  # ₹1000, ₹1500
            "communication_style": "refined_nawabi",
        },
    },
    "surat": {
        "state": "Gujarat",
        "region": "West India",
        "tier": 2,
        "primary_language": "gujarati",
        "secondary_languages": ["hindi", "english"],
        "key_festivals": ["navratri", "diwali", "uttarayan", "janmashtami"],
        "key_sectors": ["textiles", "diamonds", "jewelry", "manufacturing"],
        "cultural_notes": {
            "color_preferences": ["bright", "festive", "red", "green"],
            "pricing_psychology": "auspicious_endings",  # ₹1011, ₹1051
            "communication_style": "business_friendly_warm",
        },
    },
    "mumbai": {
        "state": "Maharashtra",
        "region": "West India",
        "tier": 1,
        "primary_language": "marathi",
        "secondary_languages": ["hindi", "english", "gujarati"],
        "key_festivals": ["ganesh_chaturthi", "diwali", "navratri"],
        "key_sectors": ["finance", "entertainment", "IT", "textiles"],
        "cultural_notes": {
            "color_preferences": ["orange", "red", "green"],
            "pricing_psychology": "premium_endings",  # ₹999, ₹9999
            "communication_style": "fast_paced_energetic",
        },
    },
}


# Business type configurations
BUSINESS_CONFIG = {
    "jewelry": {
        "avg_ticket_size": "high",
        "purchase_frequency": "low",
        "festival_sensitivity": "very_high",
        "peak_festivals": ["diwali", "akshaya_tritiya", "dhanteras", "karwa_chauth"],
        "marketing_channels": ["whatsapp", "local_newspaper", "instagram"],
        "key_emotions": ["tradition", "investment", "gifting", "celebration"],
    },
    "textiles": {
        "avg_ticket_size": "medium",
        "purchase_frequency": "medium",
        "festival_sensitivity": "high",
        "peak_festivals": ["diwali", "eid", "navratri", "durga_puja", "pongal"],
        "marketing_channels": ["whatsapp", "sms", "facebook", "local_newspaper"],
        "key_emotions": ["fashion", "tradition", "family", "celebration"],
    },
    "electronics": {
        "avg_ticket_size": "high",
        "purchase_frequency": "low",
        "festival_sensitivity": "high",
        "peak_festivals": ["diwali", "new_year", "independence_day", "republic_day"],
        "marketing_channels": ["whatsapp", "sms", "google_ads", "youtube"],
        "key_emotions": ["upgrade", "gifting", "deals", "aspiration"],
    },
    "retail": {
        "avg_ticket_size": "medium",
        "purchase_frequency": "high",
        "festival_sensitivity": "high",
        "peak_festivals": ["diwali", "holi", "eid", "navratri", "new_year"],
        "marketing_channels": ["whatsapp", "sms", "instagram", "facebook"],
        "key_emotions": ["value", "convenience", "family", "savings"],
    },
    "food": {
        "avg_ticket_size": "low",
        "purchase_frequency": "high",
        "festival_sensitivity": "high",
        "peak_festivals": ["diwali", "eid", "navratri", "pongal", "onam"],
        "marketing_channels": ["whatsapp", "instagram", "google_ads", "sms"],
        "key_emotions": ["taste", "sharing", "celebration", "freshness"],
    },
    "fashion": {
        "avg_ticket_size": "medium",
        "purchase_frequency": "medium",
        "festival_sensitivity": "high",
        "peak_festivals": ["diwali", "eid", "navratri", "wedding_season"],
        "marketing_channels": ["instagram", "whatsapp", "facebook", "youtube"],
        "key_emotions": ["style", "confidence", "identity", "trend"],
    },
    "decor": {
        "avg_ticket_size": "medium",
        "purchase_frequency": "low",
        "festival_sensitivity": "very_high",
        "peak_festivals": ["diwali", "navratri", "wedding_season", "new_year"],
        "marketing_channels": ["instagram", "whatsapp", "pinterest", "facebook"],
        "key_emotions": ["beauty", "warmth", "tradition", "occasion"],
    },
}


# Language configurations
LANGUAGE_CONFIG = {
    "hindi": {
        "code": "hi",
        "script": "Devanagari",
        "coverage": ["jaipur", "lucknow"],
        "indicbert_support": True,
        "marketing_tone": {
            "formal": "आप (aap)",
            "casual": "तुम (tum)",
            "recommended": "आप (respectful)",
        },
    },
    "gujarati": {
        "code": "gu",
        "script": "Gujarati",
        "coverage": ["surat"],
        "indicbert_support": True,
        "marketing_tone": {
            "formal": "તમે (tame)",
            "casual": "તું (tu)",
            "recommended": "તમે (business-friendly)",
        },
    },
    "tamil": {
        "code": "ta",
        "script": "Tamil",
        "coverage": ["mumbai"],
        "indicbert_support": True,
        "marketing_tone": {
            "formal": "நீங்கள் (neengal)",
            "casual": "நீ (nee)",
            "recommended": "நீங்கள் (respectful)",
        },
    },
}
