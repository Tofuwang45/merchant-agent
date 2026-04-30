---
name: Agentic Commerce Adapter
overview: Scaffold an Agentic E-Commerce Universal Merchant Adapter as a new `commerce-adapter/` subdirectory inside the existing `idss-backend` repo, then deliver Phase 1 (Pydantic V2 schemas + FastAPI normalizer with mock-cache DI) end-to-end with a full mock-data harness so all later phases can run offline.
todos:
  - id: phase1-scaffold
    content: Scaffold commerce-adapter/ monorepo (pnpm workspace, root package.json, .env.example, docker-compose.yml, .gitignore additions)
    status: pending
  - id: phase1-pyproject
    content: Create apps/normalizer/pyproject.toml with FastAPI + Pydantic V2 + pycountry + zen-engine + redis + dev tools and strict mypy/ruff config
    status: pending
  - id: phase1-models
    content: "Implement Pydantic V2 models: common.py (Money with Decimal-as-string JSON serializer, enums, ISO codes), request.py (NormalizedOfferRequest + Attribution + precedence docstring), product.py (CanonicalProduct, Variant), response.py (AgentResponse + sub-models)"
    status: pending
  - id: phase1-cache
    content: Implement CacheClient Protocol with get_product_by_variant_id / _sku / _handle (base.py) and MockCacheClient (memory.py); leave redis_client.py stub for Phase 4
    status: pending
  - id: phase1-api
    content: Wire FastAPI app factory (main.py + lifespan), settings.py with MOCK_MODE flag, api/deps.py and api/routes.py POST /v1/offer with strict variant_id > sku > product_handle precedence and audit trail
    status: pending
  - id: phase1-mocks
    content: "Author mock fixtures: tests/fixtures/products.json (3 products w/ sold-out variant), offers.json (6 requests incl. precedence + hallucinated variant_id cases), dmn/ai-discount.json (Phase 4 DMN seed)"
    status: pending
  - id: phase1-tests
    content: Write tests/conftest.py (loads fixtures, overrides get_cache), test_models.py (validators + Decimal-as-string JSON regression), test_routes.py (httpx ASGI client, asserts latency_ms < 50 and precedence audit trail)
    status: pending
  - id: phase1-readme
    content: Write apps/normalizer/README.md with run instructions (uvicorn + MOCK_MODE) and pytest commands
    status: pending
  - id: phase2-proxy
    content: "Phase 2 (PRIMARY): Shopify App Proxy ingress in api-gateway -- proxy/hmac.ts (HMAC-SHA256 + crypto.timingSafeEqual + 60s replay window), proxy/signals.ts (?src= + AI UA regex + X-Forwarded-For), routes/proxy.ts mounted at /proxy/agent/*, proxy-mock.ts::signProxyRequest() test helper, application/liquid fail-open response"
    status: pending
  - id: phase2-gateway
    content: "Phase 2 (PRIMARY): Node Fastify api-gateway core -- Shopify Storefront 2025-07 cartCreate, Admin 2025-07 draftOrderCreate, HMAC webhook ingest, ioredis-mock + shopify-mock, decimal.js wrapper for string-amount Money values (NO rules engine here)"
    status: pending
  - id: phase3-worker-optional
    content: "Phase 3 (OPTIONAL / Enterprise BYOC): Cloudflare Worker with passThroughOnException + manual fallback for upstream 5xx and AbortSignal.timeout, AI UA + ?src=gpt detection, vitest-pool-workers tests (200/503/timeout/exception). Decoupled -- can ship after GA."
    status: pending
  - id: phase4-rules
    content: "Phase 4: in-process zen-engine Python binding evaluating dmn/ai-discount.json inside FastAPI (no Node hop), RedisJsonCacheClient implementation, end-to-end mock-mode test running App Proxy -> gateway -> normalizer asserting AI shipping waiver applied"
    status: pending
isProject: false
---

# Agentic E-Commerce Universal Merchant Adapter

## 1. Architecture Acknowledgement

Multi-tier, fail-open critical path with a sub-50ms internal budget (excluding the external Shopify GraphQL hop):

```mermaid
flowchart LR
  AI[AI Agent / GPT] --> SHOPDNS["merchant.myshopify.com<br/>/apps/agent/*"]
  SHOPDNS --> APPPROXY["Shopify App Proxy<br/>HMAC-signed; UA, XFF, query preserved"]
  APPPROXY --> GW["Node Fastify Gateway<br/>HMAC verify + AI signal extract<br/>RedisJSON L2 + PubSub"]
  GW --> NORM["Python FastAPI Normalizer<br/>Pydantic V2 + zen-engine (in-process DMN)"]
  NORM --> GW
  GW --> SHOP["Shopify Storefront 2025-07<br/>cartCreate"]
  GW --> ADMIN["Shopify Admin 2025-07<br/>draftOrderCreate, webhooks"]
  GW --> AI

  ENT[Enterprise BYOC merchant] -. optional .-> CFW["Cloudflare Worker<br/>passThroughOnException + 5xx fallback"]
  CFW -.-> GW
  CFW -.->|"non-AI or upstream 5xx"| ORIGIN[Merchant HTML Storefront]
```



- **Primary ingress: Shopify App Proxy.** 1-click install, zero DNS work for the merchant. The Cloudflare Worker is OPTIONAL and only deployed for BYOC enterprise merchants (Section 1.3).
- Latency budget (App Proxy track): Gateway HMAC verify + AI signal + Cache + Normalize + Rules < 50 ms internal. The merchant -> Shopify -> our-origin proxy hop (~30-80 ms) is OUTSIDE this budget and unavoidable on this track; we measure both separately.
- Fail-open: Gateway wraps every handler in a try/catch returning either an empty `application/liquid` fragment (so Liquid still renders the storefront) or a 302 to the origin product page; Worker (when present) uses `passThroughOnException` for JS-level crashes AND explicitly inspects `response.status >= 500` / `AbortSignal.timeout()` to re-fetch the merchant origin URL.
- Strict typing: Pydantic V2 with `model_config = ConfigDict(strict=True, extra="forbid")` and `tsconfig` `"strict": true, "noUncheckedIndexedAccess": true` everywhere.
- Mock-first: every external dependency (Redis, Shopify Storefront/Admin 2025-07, Zen Engine DMN file, App Proxy HMAC payloads) has an in-process mock used by tests and `MOCK_MODE=1` local runs.

## 1.1 Design Corrections Applied (Reviewer Feedback)

- **Decimal JSON safety**: `Money.amount` serializes to a JSON **string** via `field_serializer(when_used="json")`. The Decimal stays a Decimal in Python arithmetic; downstream JSON parsers (Node.js, Workers, agents) cannot re-introduce IEEE 754 rounding because they receive a string and must opt into a Decimal library (`decimal.js` in the gateway) to do math. Test asserts `json.loads(model.model_dump_json())["price"]["amount"]` is a `str`.
- **Worker fail-open**: `passThroughOnException()` only fires on unhandled JS exceptions inside the Worker isolate; it does NOT activate when our gateway returns 500/504. The Worker therefore wraps `fetch()` in `try/catch` AND checks `if (resp.status >= 500) { return fetch(originUrl, originInit); }` before returning to the agent.
- **Rules engine: in-process Python**: Use the official `[zen-engine](https://pypi.org/project/zen-engine/)` PyPI binding directly inside FastAPI. No Node-side rules code, no local HTTP hop. The Node gateway only orchestrates cache + Shopify; the DMN file lives next to the service that executes it (`apps/normalizer/dmn/ai-discount.json`).
- **Identifier precedence**: `variant_id > sku > product_handle`. Enforced in [routes.py](commerce-adapter/apps/normalizer/src/normalizer/api/routes.py) via sequential cache lookups; if an agent sends a hallucinated `variant_id` that misses but a valid `product_handle` resolves a product, we fall back and use that product's `default_variant_id` (the hallucinated id is discarded with an `applied_rules=["resolved_via:product_handle","variant_hallucination_dropped"]` audit trail).

## 1.2 App Proxy: The Primary Ingress

The Shopify App Proxy is the **default deployment path** for every merchant. It is a 1-click install (the merchant approves the app's `app_proxy` configuration in their Shopify admin) with no DNS or nameserver changes. The merchant's storefront URL stays the same; Shopify routes any path under `/apps/agent/*` to our origin.

### 1.2.1 What survives the proxy (the AI fingerprint is intact)

When `https://merchant.myshopify.com/apps/agent/offer?src=gpt&handle=acme-merino-tee` is hit, Shopify forwards the request to our configured app URL (`https://api.commerce-adapter.example.com/proxy/agent/offer?...`) with the **original HTTP signal preserved**:

- `User-Agent` header stays the AI's UA: e.g. `Mozilla/5.0 (compatible; GPTBot/1.0; ...)`. Shopify does NOT replace it with a Shopify UA.
- `X-Forwarded-For` contains the original client IP (the OpenAI/Anthropic egress IP).
- `X-Forwarded-Host` = `merchant.myshopify.com` (so we know which storefront).
- All query parameters (`?src=gpt&...`) pass through unmodified.
- Request body is untouched.

### 1.2.2 What Shopify adds

Shopify appends a small set of trusted query params we MUST verify:

- `shop=<merchant>.myshopify.com`
- `logged_in_customer_id=<int>` (or empty string)
- `path_prefix=/apps/agent`
- `timestamp=<unix seconds>`
- `signature=<hex HMAC-SHA256>` of the sorted, concatenated query string (excluding `signature` itself), keyed with the App Proxy shared secret (the Shopify app's API secret).

Reference: [Shopify App Proxy docs](https://shopify.dev/docs/apps/build/online-store/display-dynamic-data#calculate-a-digital-signature).

### 1.2.3 What the gateway must do

1. **Verify HMAC** in `[apps/api-gateway/src/proxy/hmac.ts](commerce-adapter/apps/api-gateway/src/proxy/hmac.ts)`:
  - Sort query params alphabetically by key, concat as `key=value` (no `&`), HMAC-SHA256 with the shared secret, hex-encode.
  - Compare against `signature` using `crypto.timingSafeEqual`.
  - Reject if `timestamp` is older than 60 s (replay window).
  - On reject: return 401 with empty `application/liquid` body (storefront still renders).
2. **Extract AI signal** in `[apps/api-gateway/src/proxy/signals.ts](commerce-adapter/apps/api-gateway/src/proxy/signals.ts)`:
  - Combine explicit `?src=` query (highest precedence) with a UA regex: `/(GPTBot|ChatGPT-User|PerplexityBot|ClaudeBot|Google-Extended|Applebot-Extended|Bytespider|CCBot)/i`.
  - Result -> `AgentSource` enum value passed downstream.
  - Capture `X-Forwarded-For[0]` for rate limiting and audit.
3. **Forward** to the Python normalizer with the canonical `NormalizedOfferRequest` JSON body.
4. **Respond** with either `Content-Type: application/json` (default; agents and JSON consumers) or `Content-Type: application/liquid` (when the request originated from a browser-rendered theme block - lets the response render through Liquid).

### 1.2.4 Mock-data harness for the proxy

`[apps/api-gateway/src/mocks/proxy-mock.ts](commerce-adapter/apps/api-gateway/src/mocks/proxy-mock.ts)` builds canned App-Proxy-style requests:

- Helper `signProxyRequest({shop, path, query, secret})` returns a fully-signed query string for use in tests.
- Fixture `tests/fixtures/proxy-requests.json` with 5 cases: valid GPTBot, valid `?src=gpt`, expired timestamp, tampered signature, valid non-AI human UA. All run offline.

## 1.3 Distribution Strategy: App Proxy First, Edge as Enterprise BYOC

- **Default track (95%+ of merchants)**: 1-click Shopify App install -> App Proxy mounted at `/apps/agent/` -> our gateway. Zero DNS work, zero nameserver change, zero third-party dependency for the merchant beyond approving Shopify scopes.
- **Enterprise / BYOC (Bring Your Own Cloudflare) track**: For merchants who already manage their own Cloudflare zone (or any edge provider) and want sub-5 ms ingress, the optional `[apps/edge-worker/](commerce-adapter/apps/edge-worker/)` Worker can be deployed to their zone with routes pointed at our gateway. **This is not a hard dependency** for any other merchant.
- **Why Edge cannot be the primary**: Shopify already terminates merchant DNS at Shopify-managed Cloudflare. Asking a typical merchant to add their own Cloudflare account and rewire nameservers is a non-starter (high churn, high support burden, real outage risk). The Edge Worker therefore exists as an opt-in capability, not the default.
- **Implication for the build**: Phase 2 (gateway + App Proxy) is now the **critical path**. Phase 3 (Edge Worker) is decoupled, optional, and can ship later without blocking the core product.

## 2. Monorepo Directory Layout

Created as a new top-level subdirectory of the existing repo. Nothing in `agent/`, `api/`, `idss/`, `mcp-server/`, etc. is touched.

```text
idss-backend/
  commerce-adapter/                       <-- NEW monorepo root
    README.md
    .env.example
    .gitignore                            # extends parent; node_modules, .wrangler, target/
    docker-compose.yml                    # Redis Stack (RedisJSON), normalizer, gateway
    pnpm-workspace.yaml                   # apps/*, packages/*
    package.json                          # root scripts: build, test, dev, mock
    apps/
      api-gateway/                        # Phase 2 (PRIMARY) - Node Fastify, App Proxy ingress, NO rules engine
        src/
          index.ts
          server.ts                       # Fastify + rate limit + fail-open hook
          proxy/                          # *** Shopify App Proxy: the default ingress path ***
            hmac.ts                       # HMAC-SHA256 signature verification + 60s replay window
            signals.ts                    # AI detection: ?src= + UA regex + X-Forwarded-For
            response.ts                   # application/json vs application/liquid response helpers
          routes/
            proxy.ts                      # GET/POST /proxy/agent/* mounted to App Proxy traffic
            offer.ts                      # internal POST /v1/offer (calls normalizer + Shopify)
            webhook.ts                    # Shopify webhooks (HMAC-verified) -> Redis PubSub
          shopify/
            client.ts                     # 2025-07 Storefront + Admin clients
            queries.ts                    # productByHandle.gql
            mutations.ts                  # cartCreate.gql, draftOrderCreate.gql
          cache/
            redis.ts                      # ioredis + RedisJSON helpers
          money/
            decimal.ts                    # decimal.js wrapper; parses string amounts from normalizer
          mocks/
            shopify-mock.ts               # canned GraphQL responses
            redis-mock.ts                 # ioredis-mock + JSON.* shim
            proxy-mock.ts                 # signProxyRequest() helper for tests
        test/
          proxy.test.ts                   # HMAC verify, replay window, AI signal extraction
          offer.test.ts                   # mocked Shopify cartCreate happy path + 5xx fail-open
          webhook.test.ts
        tsconfig.json
        vitest.config.ts
        package.json
      edge-worker/                        # Phase 3 (OPTIONAL - Enterprise BYOC only) - Cloudflare Worker (TS)
        src/
          index.ts                        # fetch handler + passThroughOnException + manual 5xx fallback
          router.ts                       # AI UA + ?src=gpt detection
          types.ts
        test/
          worker.test.ts                  # @cloudflare/vitest-pool-workers (200/503/timeout/exception)
        wrangler.toml
        tsconfig.json
        package.json
      normalizer/                         # Phase 1 - Python FastAPI (THIS PHASE) + in-process Zen rules
        pyproject.toml
        README.md
        src/
          normalizer/
            __init__.py
            main.py                       # FastAPI app factory + lifespan
            settings.py                   # pydantic-settings, MOCK_MODE flag
            api/
              __init__.py
              routes.py                   # POST /v1/offer
              deps.py                     # get_cache(), get_rules()
            models/
              __init__.py
              common.py                   # Money (Decimal->str JSON), AgentSource, enums
              request.py                  # NormalizedOfferRequest
              product.py                  # CanonicalProduct, Variant
              response.py                 # AgentResponse + sub-models
            cache/
              __init__.py
              base.py                     # CacheClient Protocol
              memory.py                   # MockCacheClient (default in tests)
              redis_client.py             # RedisJSON impl (Phase 4 wiring)
            rules/
              __init__.py
              zen.py                      # in-process zen-engine wrapper (Phase 4)
        dmn/
          ai-discount.json                # canonical DMN executed by zen.py
        tests/
          conftest.py                     # injects MockCacheClient via app.dependency_overrides
          fixtures/
            products.json                 # 3 canonical products (mock data)
            offers.json                   # 5 normalized requests
          test_models.py                  # validation + Decimal-string serialization
          test_routes.py                  # httpx.AsyncClient against app
    packages/
      protocol/                           # shared TS types mirroring Pydantic
        src/index.ts                      # Money.amount typed as `string` (Decimal-safe)
        package.json
        tsconfig.json
    scripts/
      seed-mock-cache.ts                  # loads fixtures into RedisJSON
      gen-ts-from-pydantic.py             # optional: datamodel-code-generator
```

## 3. Phase 1 Implementation - Python Pydantic V2 Models + FastAPI

All code below is new and goes under [commerce-adapter/apps/normalizer/](commerce-adapter/apps/normalizer/). Pydantic version aligns with the repo's existing pin (`pydantic==2.12.5`).

### 3.1 `[pyproject.toml](commerce-adapter/apps/normalizer/pyproject.toml)`

```toml
[project]
name = "commerce-adapter-normalizer"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = [
  "fastapi>=0.115,<1.0",
  "pydantic>=2.10,<3.0",
  "pydantic-settings>=2.5,<3.0",
  "pycountry>=24.6.1",
  "uvicorn[standard]>=0.30",
  # In-process DMN rules (no Node hop; preserves the 50ms budget).
  # Exact version pinned at scaffold time after `pip index versions zen-engine`.
  "zen-engine>=0.30",
  "redis[hiredis]>=5.0",  # Phase 4 RedisJSON client
]

[project.optional-dependencies]
dev = [
  "pytest>=8.0",
  "pytest-asyncio>=0.23",
  "httpx>=0.27",
  "anyio>=4.4",
  "ruff>=0.6",
  "mypy>=1.11",
]

[tool.ruff]
line-length = 100
target-version = "py311"

[tool.mypy]
strict = true
plugins = ["pydantic.mypy"]
```

### 3.2 `[src/normalizer/models/common.py](commerce-adapter/apps/normalizer/src/normalizer/models/common.py)`

```python
from __future__ import annotations

from decimal import ROUND_HALF_EVEN, Decimal
from enum import Enum
from typing import Annotated

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_serializer,
    field_validator,
)

STRICT_CONFIG = ConfigDict(
    strict=True,
    extra="forbid",
    frozen=False,
    populate_by_name=True,
    str_strip_whitespace=True,
)

_QUANT = Decimal("0.0001")


class AgentSource(str, Enum):
    GPT = "gpt"
    PERPLEXITY = "perplexity"
    CLAUDE = "claude"
    GEMINI = "gemini"
    COPILOT = "copilot"
    GENERIC_AI = "generic_ai"
    HUMAN = "human"


CurrencyCode = Annotated[
    str,
    StringConstraints(strip_whitespace=True, to_upper=True, min_length=3, max_length=3),
]
CountryCode = Annotated[
    str,
    StringConstraints(strip_whitespace=True, to_upper=True, min_length=2, max_length=2),
]
LanguageCode = Annotated[
    str,
    StringConstraints(strip_whitespace=True, to_lower=True, min_length=2, max_length=8),
]


class Money(BaseModel):
    """Strict monetary value.

    Stored as Decimal in Python so arithmetic is exact. Serialized to a JSON
    *string* (not a float) so downstream Node.js / Cloudflare Workers / AI
    agents cannot re-introduce IEEE 754 rounding errors via JSON.parse(). The
    Node gateway is expected to wrap the parsed string in `decimal.js`
    (`packages/api-gateway/src/money/decimal.ts`) before performing any math.
    """

    model_config = STRICT_CONFIG

    amount: Decimal = Field(ge=Decimal("0"), max_digits=14, decimal_places=4)
    currency: CurrencyCode

    @field_serializer("amount", when_used="json")
    def _serialize_amount(self, v: Decimal) -> str:
        # Quantize to the column's max precision and emit fixed-point notation.
        # `format(_, "f")` avoids scientific notation for very small/large values.
        return format(v.quantize(_QUANT, rounding=ROUND_HALF_EVEN), "f")

    @field_validator("currency")
    @classmethod
    def _iso_4217(cls, v: str) -> str:
        import pycountry

        if pycountry.currencies.get(alpha_3=v) is None:
            raise ValueError(f"Unknown ISO 4217 currency: {v}")
        return v
```

### 3.3 `[src/normalizer/models/request.py](commerce-adapter/apps/normalizer/src/normalizer/models/request.py)`

```python
from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated
from uuid import UUID, uuid4

from pydantic import BaseModel, Field, HttpUrl, StringConstraints, model_validator

from .common import (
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
        strip_whitespace=True, min_length=3, max_length=255, pattern=r"^[a-z0-9.\-_]+$"
    ),
]


class Attribution(BaseModel):
    model_config = STRICT_CONFIG

    utm_source: str | None = None
    utm_medium: str | None = None
    utm_campaign: str | None = None
    referrer: HttpUrl | None = None
    agent_session_id: str | None = None


class NormalizedOfferRequest(BaseModel):
    model_config = STRICT_CONFIG

    request_id: UUID = Field(default_factory=uuid4)
    received_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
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
        """At least one identifier must be present.

        Resolution precedence (enforced in routes.py):
            variant_id > sku > product_handle

        Rationale: AI agents frequently stitch together mismatched data -- e.g.
        a valid product_handle paired with a hallucinated variant_id. The most-
        specific identifier is tried first; only if it misses in the cache do
        we drop down. If a hallucinated variant_id misses but a lower-precedence
        identifier resolves a real product, the variant_id is discarded and the
        product's `default_variant_id` is used (an audit entry is added to
        AgentResponse.applied_rules so the resolution path is observable).
        """
        if not (self.product_handle or self.sku or self.variant_id):
            raise ValueError(
                "At least one of product_handle, sku, or variant_id is required"
            )
        return self
```

### 3.4 `[src/normalizer/models/product.py](commerce-adapter/apps/normalizer/src/normalizer/models/product.py)`

```python
from __future__ import annotations

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, Field, HttpUrl, StringConstraints, model_validator

from .common import STRICT_CONFIG, Money

VariantId = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=128)
]


class Variant(BaseModel):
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
```

### 3.5 `[src/normalizer/models/response.py](commerce-adapter/apps/normalizer/src/normalizer/models/response.py)`

```python
from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, HttpUrl

from .common import STRICT_CONFIG, Money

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
```

### 3.6 `[src/normalizer/cache/base.py](commerce-adapter/apps/normalizer/src/normalizer/cache/base.py)` and `[memory.py](commerce-adapter/apps/normalizer/src/normalizer/cache/memory.py)`

```python
# base.py
from __future__ import annotations

from typing import Protocol

from ..models.product import CanonicalProduct


class CacheClient(Protocol):
    # Lookups are ordered to match the documented identifier precedence:
    # variant_id > sku > product_handle.
    async def get_product_by_variant_id(
        self, merchant_id: str, variant_id: str
    ) -> CanonicalProduct | None: ...

    async def get_product_by_sku(
        self, merchant_id: str, sku: str
    ) -> CanonicalProduct | None: ...

    async def get_product_by_handle(
        self, merchant_id: str, handle: str
    ) -> CanonicalProduct | None: ...

    async def put_product(self, merchant_id: str, product: CanonicalProduct) -> None: ...
```

```python
# memory.py - default in MOCK_MODE and tests
from __future__ import annotations

from ..models.product import CanonicalProduct
from .base import CacheClient


class MockCacheClient(CacheClient):
    def __init__(self) -> None:
        self._by_handle: dict[tuple[str, str], CanonicalProduct] = {}
        self._by_sku: dict[tuple[str, str], CanonicalProduct] = {}
        self._by_variant: dict[tuple[str, str], CanonicalProduct] = {}

    async def get_product_by_variant_id(self, merchant_id, variant_id):
        return self._by_variant.get((merchant_id, variant_id))

    async def get_product_by_sku(self, merchant_id, sku):
        return self._by_sku.get((merchant_id, sku))

    async def get_product_by_handle(self, merchant_id, handle):
        return self._by_handle.get((merchant_id, handle))

    async def put_product(self, merchant_id, product):
        self._by_handle[(merchant_id, product.handle)] = product
        for v in product.variants:
            self._by_variant[(merchant_id, v.id)] = product
            if v.sku:
                self._by_sku[(merchant_id, v.sku)] = product
```

### 3.7 `[src/normalizer/api/deps.py](commerce-adapter/apps/normalizer/src/normalizer/api/deps.py)` and `[routes.py](commerce-adapter/apps/normalizer/src/normalizer/api/routes.py)`

```python
# deps.py
from __future__ import annotations

from fastapi import Request

from ..cache.base import CacheClient


def get_cache(request: Request) -> CacheClient:
    return request.app.state.cache  # type: ignore[no-any-return]
```

```python
# routes.py
from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends

from ..cache.base import CacheClient
from ..models.common import Money
from ..models.product import CanonicalProduct, Variant
from ..models.request import NormalizedOfferRequest
from ..models.response import (
    AgentPricing,
    AgentResponse,
    AgentResponseProduct,
    AgentResponseVariant,
)
from .deps import get_cache

router = APIRouter(prefix="/v1", tags=["offer"])


def _resolve_product(
    req: NormalizedOfferRequest,
    cache: CacheClient,
) -> "tuple[CanonicalProduct | None, str | None]":
    """Strict precedence: variant_id > sku > product_handle. Returns the product
    and the identifier that resolved it ("variant_id" | "sku" | "product_handle").
    NOTE: caller awaits this; signature shown sync for plan brevity."""
    raise NotImplementedError  # implemented inline below


@router.post("/offer", response_model=AgentResponse)
async def create_offer(
    req: NormalizedOfferRequest,
    cache: CacheClient = Depends(get_cache),
) -> AgentResponse:
    t0 = time.perf_counter()

    product: CanonicalProduct | None = None
    resolved_via: str | None = None

    if req.variant_id:
        product = await cache.get_product_by_variant_id(req.merchant_id, req.variant_id)
        if product is not None:
            resolved_via = "variant_id"
    if product is None and req.sku:
        product = await cache.get_product_by_sku(req.merchant_id, req.sku)
        if product is not None:
            resolved_via = "sku"
    if product is None and req.product_handle:
        product = await cache.get_product_by_handle(req.merchant_id, req.product_handle)
        if product is not None:
            resolved_via = "product_handle"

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
    # variant_id if THAT is what resolved the product. Otherwise (sku/handle
    # path with a variant_id present) the variant_id is treated as potentially
    # hallucinated and dropped to the product's default.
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
            id=variant.id, sku=variant.sku, title=variant.title, price=variant.price
        ),
        pricing=AgentPricing(
            subtotal=subtotal, discount=zero, shipping=zero, tax=zero, total=subtotal
        ),
        applied_rules=audit,
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
        latency_ms=elapsed_ms,
    )
```

### 3.8 `[src/normalizer/main.py](commerce-adapter/apps/normalizer/src/normalizer/main.py)`

```python
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI

from .api.routes import router as offer_router
from .cache.memory import MockCacheClient
from .settings import Settings


@asynccontextmanager
async def _lifespan(app: FastAPI):
    settings = Settings()
    if settings.mock_mode:
        app.state.cache = MockCacheClient()
    else:
        from .cache.redis_client import RedisJsonCacheClient  # Phase 4

        app.state.cache = await RedisJsonCacheClient.connect(settings.redis_url)
    yield


def create_app() -> FastAPI:
    app = FastAPI(title="Commerce Adapter Normalizer", version="0.1.0", lifespan=_lifespan)
    app.include_router(offer_router)
    return app


app = create_app()
```

### 3.9 Mock Data + Tests

- `[tests/fixtures/products.json](commerce-adapter/apps/normalizer/tests/fixtures/products.json)`: 3 canonical products (`acme-merino-tee`, `acme-leather-wallet`, `acme-cold-brew`) each with 2 variants in USD; one variant intentionally sold out to exercise unavailable paths.
- `[tests/fixtures/offers.json](commerce-adapter/apps/normalizer/tests/fixtures/offers.json)`: 6 requests covering (a) handle-only happy path, (b) sku-only, (c) variant_id-only, (d) handle + hallucinated variant_id (precedence drop test), (e) sold-out variant, (f) unknown handle.
- `[tests/conftest.py](commerce-adapter/apps/normalizer/tests/conftest.py)` loads fixtures into a `MockCacheClient`, builds the FastAPI app, and overrides `get_cache` so every test runs offline.
- `[tests/test_models.py](commerce-adapter/apps/normalizer/tests/test_models.py)` asserts:
  - identifier-required validator
  - currency uppercasing + ISO 4217 rejection
  - default-variant referential integrity, `min_price <= max_price`
  - **Decimal-as-string JSON contract**: `json.loads(Money(amount=Decimal("19.99"), currency="USD").model_dump_json())["amount"]` is the string `"19.9900"` (not a number). Regression-locks the IEEE 754 fix.
- `[tests/test_routes.py](commerce-adapter/apps/normalizer/tests/test_routes.py)` uses `httpx.AsyncClient(transport=ASGITransport(app=app))` to hit `POST /v1/offer` against fixtures and asserts:
  - `latency_ms < 50` on the mock path
  - **identifier precedence**: a request with `product_handle="acme-merino-tee"` + `variant_id="hallucinated-xyz"` resolves the real product and returns `applied_rules` containing `"resolved_via:product_handle"` and `"variant_hallucination_dropped"`.

## 4. Phases 2-4 (Outline Only - Not Built in This Phase)

- **Phase 2 (PRIMARY / CRITICAL PATH)** - `[apps/api-gateway](commerce-adapter/apps/api-gateway)`: Fastify server with the **Shopify App Proxy as the default ingress**. Modules:
  - `[proxy/hmac.ts](commerce-adapter/apps/api-gateway/src/proxy/hmac.ts)`: HMAC-SHA256 over the alphabetically-sorted query string (excluding `signature`), `crypto.timingSafeEqual` comparison, 60 s `timestamp` replay window. Reject -> 401 with empty `application/liquid` body so the storefront still renders.
  - `[proxy/signals.ts](commerce-adapter/apps/api-gateway/src/proxy/signals.ts)`: AI source resolution from `?src=` (highest precedence) plus UA regex `/(GPTBot|ChatGPT-User|PerplexityBot|ClaudeBot|Google-Extended|Applebot-Extended|Bytespider|CCBot)/i`; first hop of `X-Forwarded-For` captured for rate limiting and audit.
  - `[routes/proxy.ts](commerce-adapter/apps/api-gateway/src/routes/proxy.ts)`: mounted at `/proxy/agent/*`, builds the `NormalizedOfferRequest` and calls the internal `/v1/offer` route.
  - `[shopify/](commerce-adapter/apps/api-gateway/src/shopify)`: `productByHandle.gql`, `cartCreate.gql` (Storefront 2025-07), `draftOrderCreate.gql` (Admin 2025-07).
  - `[routes/webhook.ts](commerce-adapter/apps/api-gateway/src/routes/webhook.ts)`: HMAC-verified Shopify webhook ingest -> Redis PubSub for cache invalidation.
  - Fail-open `onError` hook returns `application/liquid` empty fragment (or 302 to origin product page).
  - **Money values arrive as strings from the normalizer; wrapped in `decimal.js` before any arithmetic.**
  - **The gateway does NOT touch the rules engine.**
  - Mock harness: `proxy-mock.ts::signProxyRequest()` for HMAC test fixtures, `shopify-mock.ts` for canned GraphQL, `ioredis-mock` for Redis - everything runs offline.
- **Phase 3 (OPTIONAL - Enterprise BYOC track only)** - `[apps/edge-worker](commerce-adapter/apps/edge-worker)`: TypeScript Cloudflare Worker installed only by merchants who already manage their own Cloudflare zone and want sub-5 ms ingress. Routes when `url.searchParams.get('src') === 'gpt'` or UA matches `/(GPTBot|ChatGPT-User|PerplexityBot|ClaudeBot|Google-Extended|Applebot-Extended|Bytespider|CCBot)/i`. **Decoupled from the App Proxy track and shipping it can slip without blocking GA.** **Two-layer fail-open**:
  1. `ctx.passThroughOnException()` for unhandled JS exceptions inside the isolate.
  2. Manual handling for upstream HTTP failures - `passThroughOnException` does NOT fire on a 500/504 from our gateway. Pseudocode:
    ```ts
     try {
       const resp = await fetch(gatewayUrl, { ...init, signal: AbortSignal.timeout(150) });
       if (resp.status >= 500) {
         return fetch(request.url, request);  // serve merchant origin HTML
       }
       return resp;
     } catch (_err) {
       return fetch(request.url, request);
     }
    ```
     Tested with `@cloudflare/vitest-pool-workers` covering: (a) gateway 200, (b) gateway 503, (c) `AbortError` timeout, (d) thrown exception inside the Worker.
- **Phase 4** - **In-process rules in Python.** `[apps/normalizer/dmn/ai-discount.json](commerce-adapter/apps/normalizer/dmn/ai-discount.json)` is the canonical DMN ("if source in {gpt,perplexity} then shipping=0 + discount_pct=5"). Loaded once at FastAPI startup and evaluated synchronously inside the request via the official `[zen-engine](https://pypi.org/project/zen-engine/)` PyPI binding (Rust under the hood, sub-millisecond eval, no network hop). `[apps/normalizer/src/normalizer/rules/zen.py](commerce-adapter/apps/normalizer/src/normalizer/rules/zen.py)` exposes `ZenRulesEngine.evaluate(request, product) -> RuleOutcome`; injected into the route via `Depends(get_rules)`. `RedisJsonCacheClient` (`redis[hiredis]` + `JSON.GET`) replaces `MockCacheClient` when `MOCK_MODE=0`. End-to-end test runs the full **App Proxy -> gateway -> normalizer** pipeline (signed mock proxy request via `signProxyRequest()` + mock cache + real DMN) and asserts `applied_rules` includes `"ai_shipping_waiver"` for `source=gpt`.

## 5. Non-Functional Guardrails

- **Latency (internal)**: pytest measures `latency_ms` on the mock path; CI fails if p95 > 10 ms in-process. The full Phase 2 path (gateway HMAC + signal extract + cache + normalize + rules) is held to a < 50 ms internal budget.
- **Latency (external)**: the merchant -> Shopify -> our-origin App Proxy hop adds ~30-80 ms and is **outside** the internal 50 ms budget. The gateway records both numbers separately (`x-internal-latency-ms` response header + `latency_ms` payload field) so we can tune each independently.
- **Fail-open**:
  - Normalizer: `main.py` registers a global exception handler returning `AgentResponse(status="error", ...)` with no checkout URL.
  - Gateway: any thrown error returns `application/liquid` empty fragment (the Shopify storefront keeps rendering normally) or 302 to the origin product page; never a 5xx the merchant's customer would see raw.
  - Worker (when present): `passThroughOnException` + manual 5xx/timeout fallback to `fetch(request.url, request)`.
- **Strict types**: mypy `strict = true` in `pyproject.toml`; `tsconfig.json` `"strict": true` in every TS package; no `any` permitted (ESLint `@typescript-eslint/no-explicit-any: error`).
- **Mock mode**: `MOCK_MODE=1` (default in `.env.example`) wires `MockCacheClient`, `shopify-mock.ts`, `proxy-mock.ts`, and the bundled DMN file so the entire stack (App Proxy ingress included) runs with `pnpm dev` + `uvicorn` and zero external services.

