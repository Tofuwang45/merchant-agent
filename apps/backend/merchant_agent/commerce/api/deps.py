"""FastAPI dependencies for the commerce router."""

from __future__ import annotations

from fastapi import Request

from merchant_agent.commerce.cache.base import CacheClient
from merchant_agent.commerce.cache.memory import MockCacheClient


def get_cache(request: Request) -> CacheClient:
    """Return the cache attached to the FastAPI app.

    The cache lives on ``app.state.commerce_cache`` so it cannot collide
    with any other ``app.state`` slot used elsewhere in the backend. If the
    slot is missing (e.g. a partial test bootstrap), a fresh
    :class:`MockCacheClient` is created lazily so the route stays responsive
    in MOCK_MODE.
    """

    cache = getattr(request.app.state, "commerce_cache", None)
    if cache is None:
        cache = MockCacheClient()
        request.app.state.commerce_cache = cache
    return cache  # type: ignore[no-any-return]
