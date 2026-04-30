"""POST /commerce/v1/offer.

Resolves an agent-issued offer request against the merchant cache, applying
the strict identifier precedence ``variant_id > sku > product_handle`` and
recording the resolution path in ``applied_rules`` for observability.
"""

from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends

from merchant_agent.commerce.api.deps import get_cache
from merchant_agent.commerce.cache.base import CacheClient
from merchant_agent.commerce.models.common import Money
from merchant_agent.commerce.models.product import CanonicalProduct, Variant
from merchant_agent.commerce.models.request import NormalizedOfferRequest
from merchant_agent.commerce.models.response import (
    AgentPricing,
    AgentResponse,
    AgentResponseProduct,
    AgentResponseVariant,
)

router = APIRouter(prefix="/commerce/v1", tags=["commerce"])


async def _resolve_product(
    req: NormalizedOfferRequest,
    cache: CacheClient,
) -> tuple[CanonicalProduct | None, str | None]:
    """Strict precedence: variant_id > sku > product_handle.

    Returns the resolved product and the identifier that resolved it.
    """

    if req.variant_id:
        product = await cache.get_product_by_variant_id(
            req.merchant_id, req.variant_id
        )
        if product is not None:
            return product, "variant_id"

    if req.sku:
        product = await cache.get_product_by_sku(req.merchant_id, req.sku)
        if product is not None:
            return product, "sku"

    if req.product_handle:
        product = await cache.get_product_by_handle(
            req.merchant_id, req.product_handle
        )
        if product is not None:
            return product, "product_handle"

    return None, None


@router.post("/offer", response_model=AgentResponse)
async def create_offer(
    req: NormalizedOfferRequest,
    cache: CacheClient = Depends(get_cache),
) -> AgentResponse:
    t0 = time.perf_counter()

    product, resolved_via = await _resolve_product(req, cache)

    elapsed_ms = int((time.perf_counter() - t0) * 1000)

    if product is None or not product.available_for_sale:
        return AgentResponse(
            request_id=req.request_id,
            status="unavailable",
            merchant_id=req.merchant_id,
            latency_ms=elapsed_ms,
            error_code="PRODUCT_NOT_FOUND",
            error_message="No matching available product in cache",
        )

    audit: list[str] = [f"resolved_via:{resolved_via}"]

    # Variant selection follows the same precedence. Only trust the agent's
    # variant_id when *that* is what resolved the product. Otherwise (sku or
    # handle paths with a stray variant_id) the variant_id is treated as
    # potentially hallucinated and dropped to the product's default.
    selected_id: str | None = None
    if resolved_via == "variant_id":
        selected_id = req.variant_id
    elif req.sku:
        sku_match: Variant | None = next(
            (v for v in product.variants if v.sku == req.sku), None
        )
        if sku_match is not None:
            selected_id = sku_match.id

    if selected_id is None:
        selected_id = product.default_variant_id
        if req.variant_id and resolved_via != "variant_id":
            audit.append("variant_hallucination_dropped")

    variant: Variant | None = next(
        (v for v in product.variants if v.id == selected_id), None
    )
    if variant is None or not variant.available_for_sale:
        return AgentResponse(
            request_id=req.request_id,
            status="unavailable",
            merchant_id=req.merchant_id,
            latency_ms=elapsed_ms,
            applied_rules=audit,
            error_code="VARIANT_UNAVAILABLE",
        )

    zero = Money(amount=Decimal("0"), currency=variant.price.currency)
    subtotal = Money(
        amount=variant.price.amount * Decimal(req.quantity),
        currency=variant.price.currency,
    )

    return AgentResponse(
        request_id=req.request_id,
        status="ok",
        merchant_id=req.merchant_id,
        product=AgentResponseProduct(
            id=product.id,
            handle=product.handle,
            title=product.title,
            image_url=product.image_url,
        ),
        selected_variant=AgentResponseVariant(
            id=variant.id,
            sku=variant.sku,
            title=variant.title,
            price=variant.price,
        ),
        pricing=AgentPricing(
            subtotal=subtotal,
            discount=zero,
            shipping=zero,
            tax=zero,
            total=subtotal,
        ),
        applied_rules=audit,
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
        latency_ms=elapsed_ms,
    )
