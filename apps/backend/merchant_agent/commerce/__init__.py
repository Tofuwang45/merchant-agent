"""Agentic commerce adapter.

In-process subpackage that powers the merchant-side offer/checkout path for
AI agent traffic. Distinct from `merchant_agent.catalog_ingestion` (LLM
catalog normalization).

Public surface:
    POST /commerce/v1/offer  -- agent-facing offer resolution.
"""

from merchant_agent.commerce.api.routes import router

__all__ = ["router"]
