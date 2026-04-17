"""Secret management integration with Doppler."""

import os
from typing import Optional, Dict
from datetime import datetime, timedelta, timezone
import httpx
import logging

logger = logging.getLogger(__name__)


class SecretsManager:
    """Centralized secrets management using Doppler."""
    
    def __init__(self):
        self.doppler_token = os.getenv("DOPPLER_TOKEN")
        self.project = os.getenv("DOPPLER_PROJECT", "bharatmarket-ai")
        self.config = os.getenv("DOPPLER_CONFIG", "prd")
        self._secrets_cache: Dict[str, str] = {}
        self._cache_loaded_at: Optional[datetime] = None
        self._cache_ttl_seconds: int = int(os.getenv("SECRETS_CACHE_TTL_SECONDS", "300"))
    
    async def fetch_secrets(self) -> Dict[str, str]:
        """Fetch secrets from Doppler."""
        # Serve from fresh cache when available.
        if self._is_cache_fresh():
            return self._secrets_cache

        if not self.doppler_token:
            # Fallback to environment variables for local dev
            env_secrets = self._load_from_env()
            self._secrets_cache = env_secrets
            self._cache_loaded_at = datetime.now(timezone.utc)
            return self._secrets_cache
        
        url = "https://api.doppler.com/v3/configs/config/secrets/download"
        
        async with httpx.AsyncClient() as client:
            response = await client.get(
                url,
                headers={"Authorization": f"Bearer {self.doppler_token}"},
                params={
                    "project": self.project,
                    "config": self.config,
                    "format": "json"
                }
            )
            response.raise_for_status()
            
            data = response.json()
            self._secrets_cache = {k: v["raw"] for k, v in data.items()}
            self._cache_loaded_at = datetime.now(timezone.utc)
            return self._secrets_cache
    
    def get_secret(self, key: str) -> Optional[str]:
        """Get secret by key."""
        # Check cache first
        if self._is_cache_fresh() and key in self._secrets_cache:
            return self._secrets_cache[key]
        
        # Fallback to environment (for local dev)
        return os.getenv(key)
    
    def _load_from_env(self) -> Dict[str, str]:
        """Load secrets from environment variables."""
        required_secrets = [
            "DATABASE_URL",
            "REDIS_URL",
            "GOOGLE_API_KEY",
            "CLERK_SECRET_KEY",
            "NEO4J_PASSWORD",
        ]
        return {k: os.getenv(k) for k in required_secrets if os.getenv(k)}

    def _is_cache_fresh(self) -> bool:
        if not self._secrets_cache or self._cache_loaded_at is None:
            return False
        return datetime.now(timezone.utc) - self._cache_loaded_at < timedelta(
            seconds=self._cache_ttl_seconds
        )


# Global instance
secrets_manager = SecretsManager()
