"""Test fixtures for the commerce subpackage.

Builds a self-contained FastAPI app exposing only the commerce router,
populated with a MockCacheClient pre-loaded from
``tests/fixtures/commerce/products.json``. Avoids importing the full
backend ``main`` module so we don't drag in DB / Postgres warmup.
"""

from __future__ import annotations

import os

# The repo-root ``tests/conftest.py`` declares an autouse fixture that imports
# ``merchant_agent.endpoints`` (which transitively imports
# ``merchant_agent.database`` and *raises* if DATABASE_URL is unset). The
# commerce subpackage itself touches no SQL, so we provide a lazy postgres URL
# here -- evaluated at conftest import time, before the autouse fixture body
# executes. ``create_engine`` is lazy and never opens a connection unless used,
# so the offline commerce test path never hits Postgres. (Postgres-specific
# pool kwargs in ``database.py`` make sqlite URLs unusable here.)
os.environ.setdefault(
    "DATABASE_URL",
    "postgresql+psycopg2://commerce-tests:unused@127.0.0.1:5432/none",
)

import json  # noqa: E402
from pathlib import Path  # noqa: E402
from typing import Any  # noqa: E402

import pytest  # noqa: E402
import pytest_asyncio  # noqa: E402
from fastapi import FastAPI  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402

from merchant_agent.commerce import router as commerce_router  # noqa: E402
from merchant_agent.commerce.api.deps import get_cache  # noqa: E402
from merchant_agent.commerce.cache.memory import MockCacheClient  # noqa: E402
from merchant_agent.commerce.models.product import CanonicalProduct  # noqa: E402

MERCHANT_ID = "acme"
FIXTURE_DIR = Path(__file__).parent.parent / "fixtures" / "commerce"


def _load_json(name: str) -> Any:
    return json.loads((FIXTURE_DIR / name).read_text(encoding="utf-8"))


@pytest_asyncio.fixture
async def cache() -> MockCacheClient:
    cache = MockCacheClient()
    raw_products = _load_json("products.json")
    for raw in raw_products:
        # Use the JSON path so strict mode coerces ISO datetimes and
        # string-amounts into Decimal -- mirrors the real wire format the
        # api-gateway will emit.
        product = CanonicalProduct.model_validate_json(json.dumps(raw))
        await cache.put_product(MERCHANT_ID, product)
    return cache


@pytest.fixture
def offers() -> dict[str, dict[str, Any]]:
    return _load_json("offers.json")


@pytest.fixture
def commerce_app(cache: MockCacheClient) -> FastAPI:
    app = FastAPI(title="commerce-test")
    app.include_router(commerce_router)
    app.dependency_overrides[get_cache] = lambda: cache
    return app


@pytest_asyncio.fixture
async def client(commerce_app: FastAPI):
    transport = ASGITransport(app=commerce_app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
