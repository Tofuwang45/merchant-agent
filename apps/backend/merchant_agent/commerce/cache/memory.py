"""In-memory mock cache used in MOCK_MODE and tests."""

from __future__ import annotations

from merchant_agent.commerce.cache.base import CacheClient
from merchant_agent.commerce.models.product import CanonicalProduct


class MockCacheClient(CacheClient):
    """Process-local cache. Indexes by (merchant_id, key)."""

    def __init__(self) -> None:
        self._by_handle: dict[tuple[str, str], CanonicalProduct] = {}
        self._by_sku: dict[tuple[str, str], CanonicalProduct] = {}
        self._by_variant: dict[tuple[str, str], CanonicalProduct] = {}

    async def get_product_by_variant_id(
        self, merchant_id: str, variant_id: str
    ) -> CanonicalProduct | None:
        return self._by_variant.get((merchant_id, variant_id))

    async def get_product_by_sku(
        self, merchant_id: str, sku: str
    ) -> CanonicalProduct | None:
        return self._by_sku.get((merchant_id, sku))

    async def get_product_by_handle(
        self, merchant_id: str, handle: str
    ) -> CanonicalProduct | None:
        return self._by_handle.get((merchant_id, handle))

    async def put_product(
        self, merchant_id: str, product: CanonicalProduct
    ) -> None:
        self._by_handle[(merchant_id, product.handle)] = product
        for variant in product.variants:
            self._by_variant[(merchant_id, variant.id)] = product
            if variant.sku:
                self._by_sku[(merchant_id, variant.sku)] = product
