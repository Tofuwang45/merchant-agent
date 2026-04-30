"""Validation + JSON serialization regressions for commerce models."""

from __future__ import annotations

import json
from decimal import Decimal

import pytest
from pydantic import ValidationError

from merchant_agent.commerce.models.common import AgentSource, Money
from merchant_agent.commerce.models.product import CanonicalProduct, Variant
from merchant_agent.commerce.models.request import NormalizedOfferRequest


def _make_variant(**overrides: object) -> Variant:
    base: dict[str, object] = {
        "id": "var-1",
        "sku": "SKU-1",
        "title": "Default",
        "price": Money(amount=Decimal("10.0000"), currency="USD"),
        "available_for_sale": True,
    }
    base.update(overrides)
    return Variant.model_validate(base)


def test_money_amount_serializes_to_string() -> None:
    """Regression-locks the IEEE 754 fix: amount is a JSON string, not a number."""
    money = Money(amount=Decimal("19.99"), currency="USD")
    payload = json.loads(money.model_dump_json())

    assert payload == {"amount": "19.9900", "currency": "USD"}
    assert isinstance(payload["amount"], str)


def test_money_currency_uppercased_and_validated() -> None:
    money = Money(amount=Decimal("1"), currency="usd")
    assert money.currency == "USD"

    with pytest.raises(ValidationError):
        Money(amount=Decimal("1"), currency="ZZZ")


def test_normalized_offer_request_requires_one_identifier() -> None:
    with pytest.raises(ValidationError) as exc:
        NormalizedOfferRequest(
            source=AgentSource.GPT,
            merchant_id="acme",
            currency="USD",
        )
    assert "At least one of" in str(exc.value)


def test_normalized_offer_request_accepts_string_source_via_json() -> None:
    """Strict mode requires AgentSource in Python construction, but JSON
    payloads (the only real ingestion path) coerce the string enum value."""
    req = NormalizedOfferRequest.model_validate_json(
        '{"source":"gpt","merchant_id":"acme","currency":"USD",'
        '"product_handle":"acme-merino-tee"}'
    )
    assert req.source == AgentSource.GPT


def test_canonical_product_default_variant_must_exist() -> None:
    with pytest.raises(ValidationError):
        CanonicalProduct(
            id="p1",
            handle="p1",
            title="Test",
            variants=[_make_variant()],
            default_variant_id="missing-id",
            available_for_sale=True,
            min_price=Money(amount=Decimal("10"), currency="USD"),
            max_price=Money(amount=Decimal("10"), currency="USD"),
            updated_at="2026-04-20T12:00:00Z",  # type: ignore[arg-type]
        )


def test_canonical_product_min_le_max_price() -> None:
    with pytest.raises(ValidationError):
        CanonicalProduct(
            id="p1",
            handle="p1",
            title="Test",
            variants=[_make_variant()],
            default_variant_id="var-1",
            available_for_sale=True,
            min_price=Money(amount=Decimal("20"), currency="USD"),
            max_price=Money(amount=Decimal("10"), currency="USD"),
            updated_at="2026-04-20T12:00:00Z",  # type: ignore[arg-type]
        )
