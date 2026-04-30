"""AgentResponse tree -- canonical reply shape for /commerce/v1/offer."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, HttpUrl

from merchant_agent.commerce.models.common import STRICT_CONFIG, Money

ResponseStatus = Literal["ok", "unavailable", "error"]
PROTOCOL_VERSION: Literal["1.0"] = "1.0"


class AgentResponseVariant(BaseModel):
    model_config = STRICT_CONFIG

    id: str
    sku: str | None = None
    title: str
    price: Money


class AgentResponseProduct(BaseModel):
    model_config = STRICT_CONFIG

    id: str
    handle: str
    title: str
    image_url: HttpUrl | None = None


class AgentPricing(BaseModel):
    model_config = STRICT_CONFIG

    subtotal: Money
    discount: Money
    shipping: Money
    tax: Money
    total: Money


class AgentResponse(BaseModel):
    model_config = STRICT_CONFIG

    protocol_version: Literal["1.0"] = PROTOCOL_VERSION
    request_id: UUID
    status: ResponseStatus
    merchant_id: str

    product: AgentResponseProduct | None = None
    selected_variant: AgentResponseVariant | None = None
    pricing: AgentPricing | None = None

    checkout_url: HttpUrl | None = None
    cart_id: str | None = None
    applied_rules: list[str] = Field(default_factory=list)

    expires_at: datetime | None = None
    latency_ms: int = Field(ge=0)
    error_code: str | None = None
    error_message: str | None = None
