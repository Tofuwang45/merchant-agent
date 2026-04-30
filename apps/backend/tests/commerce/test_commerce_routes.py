"""End-to-end tests for POST /commerce/v1/offer (mock cache)."""

from __future__ import annotations

from typing import Any

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_handle_only_resolves_default_variant(
    client: AsyncClient, offers: dict[str, dict[str, Any]]
) -> None:
    resp = await client.post("/commerce/v1/offer", json=offers["handle_only"])
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["product"]["handle"] == "acme-merino-tee"
    assert body["selected_variant"]["id"] == "var_acme_merino_tee_s"
    assert body["applied_rules"] == ["resolved_via:product_handle"]
    assert body["latency_ms"] < 50
    # Money serialised as string for IEEE safety.
    assert isinstance(body["selected_variant"]["price"]["amount"], str)
    assert body["selected_variant"]["price"]["amount"] == "49.0000"


@pytest.mark.asyncio
async def test_sku_only_resolves_matching_variant(
    client: AsyncClient, offers: dict[str, dict[str, Any]]
) -> None:
    resp = await client.post("/commerce/v1/offer", json=offers["sku_only"])
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["selected_variant"]["sku"] == "ACME-LW-BLACK"
    assert body["applied_rules"] == ["resolved_via:sku"]


@pytest.mark.asyncio
async def test_variant_id_only_resolves_directly(
    client: AsyncClient, offers: dict[str, dict[str, Any]]
) -> None:
    resp = await client.post("/commerce/v1/offer", json=offers["variant_id_only"])
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["selected_variant"]["id"] == "var_acme_cold_brew_32oz"
    assert body["applied_rules"] == ["resolved_via:variant_id"]


@pytest.mark.asyncio
async def test_hallucinated_variant_id_with_handle_drops_variant(
    client: AsyncClient, offers: dict[str, dict[str, Any]]
) -> None:
    resp = await client.post(
        "/commerce/v1/offer", json=offers["handle_with_hallucinated_variant"]
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["product"]["handle"] == "acme-merino-tee"
    assert body["selected_variant"]["id"] == "var_acme_merino_tee_s"
    assert "resolved_via:product_handle" in body["applied_rules"]
    assert "variant_hallucination_dropped" in body["applied_rules"]


@pytest.mark.asyncio
async def test_soldout_variant_returns_unavailable(
    client: AsyncClient, offers: dict[str, dict[str, Any]]
) -> None:
    resp = await client.post("/commerce/v1/offer", json=offers["soldout_variant"])
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "unavailable"
    assert body["error_code"] == "VARIANT_UNAVAILABLE"
    assert body["selected_variant"] is None
    assert "resolved_via:variant_id" in body["applied_rules"]


@pytest.mark.asyncio
async def test_unknown_handle_returns_unavailable(
    client: AsyncClient, offers: dict[str, dict[str, Any]]
) -> None:
    resp = await client.post("/commerce/v1/offer", json=offers["unknown_handle"])
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "unavailable"
    assert body["error_code"] == "PRODUCT_NOT_FOUND"
    assert body["product"] is None


@pytest.mark.asyncio
async def test_quantity_multiplies_subtotal(
    client: AsyncClient, offers: dict[str, dict[str, Any]]
) -> None:
    payload = dict(offers["variant_id_only"], quantity=3)
    resp = await client.post("/commerce/v1/offer", json=payload)
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    # 32.0000 * 3 -> "96.0000" string.
    assert body["pricing"]["subtotal"]["amount"] == "96.0000"
    assert body["pricing"]["total"]["amount"] == "96.0000"
    assert body["pricing"]["discount"]["amount"] == "0.0000"
