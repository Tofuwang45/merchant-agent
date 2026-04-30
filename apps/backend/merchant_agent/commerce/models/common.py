"""Shared primitives for commerce models.

Money is stored as Decimal in Python and serialised to a JSON *string* so
downstream consumers (Node gateway, Cloudflare workers, AI agents) cannot
re-introduce IEEE 754 rounding via ``JSON.parse``.
"""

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
    # Note: model-level ``strict=True`` is intentionally NOT set. FastAPI feeds
    # us already-parsed dicts via ``model_validate(...)``, and global strict
    # mode would reject every JSON enum value (e.g. ``"source": "gpt"``) at
    # the door. We instead lock down the IEEE-sensitive fields individually
    # (see ``Money.amount`` below).
    extra="forbid",
    frozen=False,
    populate_by_name=True,
    str_strip_whitespace=True,
)

_QUANT = Decimal("0.0001")


class AgentSource(str, Enum):
    """Origin of the agentic request, resolved upstream from UA + ?src=."""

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

    The amount is held as Decimal so server-side arithmetic stays exact, and
    is emitted to JSON as a string (e.g. ``"19.9900"``) so Node.js / Workers
    cannot round-trip it through a float. Gateways MUST parse the string into
    a Decimal library (``decimal.js`` in the api-gateway) before any math.
    """

    model_config = STRICT_CONFIG

    # ``strict=True`` here rejects raw JSON floats: a payload like
    # ``{"amount": 19.99}`` would otherwise coerce into
    # ``Decimal('19.98999999...')`` and re-introduce the IEEE rounding the
    # string-serializer below is designed to prevent. Wire payloads MUST
    # send the amount as a string ("19.9900").
    amount: Decimal = Field(
        ge=Decimal("0"), max_digits=14, decimal_places=4, strict=True
    )
    currency: CurrencyCode

    @field_serializer("amount", when_used="json")
    def _serialize_amount(self, v: Decimal) -> str:
        return format(v.quantize(_QUANT, rounding=ROUND_HALF_EVEN), "f")

    @field_validator("currency")
    @classmethod
    def _iso_4217(cls, v: str) -> str:
        import pycountry

        if pycountry.currencies.get(alpha_3=v) is None:
            raise ValueError(f"Unknown ISO 4217 currency: {v}")
        return v
