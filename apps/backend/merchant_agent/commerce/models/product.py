"""CanonicalProduct + Variant -- merchant-side cache shape."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, Field, HttpUrl, StringConstraints, model_validator

from merchant_agent.commerce.models.common import STRICT_CONFIG, Money

VariantId = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=128)
]


class Variant(BaseModel):
    """A single purchasable SKU/option combination on a product."""

    model_config = STRICT_CONFIG

    id: VariantId
    sku: str | None = Field(default=None, max_length=128)
    title: str = Field(max_length=255)
    price: Money
    compare_at_price: Money | None = None
    available_for_sale: bool
    inventory_quantity: int | None = Field(default=None, ge=0)
    option_values: dict[str, str] = Field(default_factory=dict)
    barcode: str | None = Field(default=None, max_length=64)
    weight_grams: float | None = Field(default=None, ge=0)


class CanonicalProduct(BaseModel):
    """Cache-shaped product document keyed by merchant_id + handle/sku/variant."""

    model_config = STRICT_CONFIG

    id: str = Field(min_length=1, max_length=128)
    handle: str = Field(min_length=1, max_length=255)
    title: str = Field(max_length=512)
    description: str | None = Field(default=None, max_length=10_000)
    vendor: str | None = Field(default=None, max_length=255)
    product_type: str | None = Field(default=None, max_length=255)
    tags: list[str] = Field(default_factory=list, max_length=64)
    image_url: HttpUrl | None = None

    variants: list[Variant] = Field(min_length=1)
    default_variant_id: VariantId
    available_for_sale: bool
    min_price: Money
    max_price: Money
    updated_at: datetime

    @model_validator(mode="after")
    def _check_default_variant(self) -> "CanonicalProduct":
        ids = {v.id for v in self.variants}
        if self.default_variant_id not in ids:
            raise ValueError("default_variant_id must reference an existing variant")
        if self.min_price.currency != self.max_price.currency:
            raise ValueError("min_price and max_price must share a currency")
        if self.min_price.amount > self.max_price.amount:
            raise ValueError("min_price cannot exceed max_price")
        return self
