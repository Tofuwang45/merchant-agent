"""CacheClient Protocol.

Lookups are ordered to match the documented identifier precedence:
``variant_id > sku > product_handle``. The Phase 4 RedisJSON implementation
will satisfy this same Protocol.
"""

from __future__ import annotations

from typing import Protocol

from merchant_agent.commerce.models.product import CanonicalProduct


class CacheClient(Protocol):
    async def get_product_by_variant_id(
        self, merchant_id: str, variant_id: str
    ) -> CanonicalProduct | None: ...

    async def get_product_by_sku(
        self, merchant_id: str, sku: str
    ) -> CanonicalProduct | None: ...

    async def get_product_by_handle(
        self, merchant_id: str, handle: str
    ) -> CanonicalProduct | None: ...

    async def put_product(
        self, merchant_id: str, product: CanonicalProduct
    ) -> None: ...
