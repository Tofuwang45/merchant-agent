"""NormalizedOfferRequest -- the canonical agent-facing input."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated
from uuid import UUID, uuid4

from pydantic import BaseModel, Field, HttpUrl, StringConstraints, model_validator

from merchant_agent.commerce.models.common import (
    STRICT_CONFIG,
    AgentSource,
    CountryCode,
    CurrencyCode,
    LanguageCode,
)

Handle = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)
]
Sku = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=128)
]
MerchantId = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=3,
        max_length=255,
        pattern=r"^[a-z0-9.\-_]+$",
    ),
]


class Attribution(BaseModel):
    """Marketing attribution + agent session telemetry."""

    model_config = STRICT_CONFIG

    utm_source: str | None = None
    utm_medium: str | None = None
    utm_campaign: str | None = None
    referrer: HttpUrl | None = None
    agent_session_id: str | None = None


class NormalizedOfferRequest(BaseModel):
    """Canonical request body posted to ``POST /commerce/v1/offer``.

    Resolution precedence (enforced in routes.py):
        variant_id > sku > product_handle

    Rationale: AI agents frequently stitch mismatched data -- e.g. a valid
    ``product_handle`` paired with a hallucinated ``variant_id``. The most-
    specific identifier is tried first; only on cache miss do we drop down.
    If the hallucinated identifier misses but a lower-precedence one resolves
    a real product, the offending value is discarded and an audit entry is
    appended to ``AgentResponse.applied_rules``.
    """

    model_config = STRICT_CONFIG

    request_id: UUID = Field(default_factory=uuid4)
    received_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )
    source: AgentSource
    user_agent: str | None = Field(default=None, max_length=512)

    merchant_id: MerchantId
    product_handle: Handle | None = None
    sku: Sku | None = None
    variant_id: str | None = Field(default=None, max_length=128)

    quantity: int = Field(default=1, ge=1, le=999)
    currency: CurrencyCode
    country: CountryCode | None = None
    language: LanguageCode | None = None

    attribution: Attribution = Field(default_factory=Attribution)
    idempotency_key: str | None = Field(default=None, max_length=128)

    @model_validator(mode="after")
    def _require_one_identifier(self) -> "NormalizedOfferRequest":
        if not (self.product_handle or self.sku or self.variant_id):
            raise ValueError(
                "At least one of product_handle, sku, or variant_id is required"
            )
        return self
