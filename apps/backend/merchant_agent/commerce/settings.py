"""Commerce adapter settings.

Kept intentionally narrow so the commerce subpackage can be configured
independently of the rest of the backend. Reads from environment variables
prefixed with ``COMMERCE_`` so it never collides with the existing
backend env surface.
"""

from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class CommerceSettings(BaseSettings):
    """Runtime configuration for the commerce adapter."""

    model_config = SettingsConfigDict(
        env_prefix="COMMERCE_",
        env_file=".env",
        extra="ignore",
        case_sensitive=False,
    )

    mock_mode: bool = True
    redis_url: str | None = None
