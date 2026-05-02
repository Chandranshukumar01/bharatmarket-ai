"""GlitchTip error tracking configuration for BharatMarket AI.

GlitchTip is a free, open-source alternative to Sentry.
It's Sentry SDK compatible - just change the DSN URL.

Setup:
1. Deploy GlitchTip using docker-compose on Render or self-host
2. Create a project in GlitchTip UI
3. Copy the DSN (looks like: https://public@glitchtip.yourdomain.com/1)
4. Set GLITCHTIP_DSN environment variable
"""

import os
from typing import Optional


class GlitchTipConfig:
    """GlitchTip configuration helper."""

    @staticmethod
    def get_dsn() -> Optional[str]:
        """Get GlitchTip DSN from environment."""
        return os.getenv("GLITCHTIP_DSN") or os.getenv("SENTRY_DSN")

    @staticmethod
    def is_configured() -> bool:
        """Check if GlitchTip/Sentry DSN is configured."""
        return bool(GlitchTipConfig.get_dsn())

    @staticmethod
    def get_sdk_config() -> dict:
        """Get SDK configuration for Sentry/GlitchTip compatibility."""
        dsn = GlitchTipConfig.get_dsn()
        if not dsn:
            return {}

        return {
            "dsn": dsn,
            "traces_sample_rate": float(
                os.getenv("GLITCHTIP_TRACES_SAMPLE_RATE", "0.1")
            ),
            "profiles_sample_rate": float(
                os.getenv("GLITCHTIP_PROFILES_SAMPLE_RATE", "0.1")
            ),
            "environment": os.getenv("APP_ENV", "development"),
            "release": os.getenv("VERSION", "0.1.0"),
        }


def init_glitchtip():
    """Initialize GlitchTip/Sentry error tracking if configured."""
    import sentry_sdk
    from sentry_sdk.integrations.fastapi import FastApiIntegration
    from sentry_sdk.integrations.starlette import StarletteIntegration

    config = GlitchTipConfig.get_sdk_config()
    if not config:
        return None

    sentry_sdk.init(
        dsn=config["dsn"],
        integrations=[
            StarletteIntegration(transaction_style="endpoint"),
            FastApiIntegration(transaction_style="endpoint"),
        ],
        traces_sample_rate=config["traces_sample_rate"],
        profiles_sample_rate=config["profiles_sample_rate"],
        environment=config["environment"],
        release=config["release"],
    )

    return sentry_sdk


# Backward compatibility alias
init_error_tracking = init_glitchtip
