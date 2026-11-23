"""Unit tests for the two-stage Fact-Guard."""

from __future__ import annotations

import pytest

from egeo.contracts.models import ProductListing
from egeo.core.fact_guard import audit_factuality_async, run_deterministic_guard
from egeo.integrations.llm import MockLLMClient


def _sample_product() -> ProductListing:
    return ProductListing(
        id="sku_01",
        title="Steel Toaster 2-Slice",
        description="Brushed stainless steel 2-slice toaster with 38 mm extra-wide slots.",
        specs={
            "power": "950 W",
            "warranty": "2 years",
            "material": "Stainless steel",
        },
        exclusions=["Not dishwasher-safe"],
    )


def test_deterministic_guard_allows_grounded_copy() -> None:
    orig = _sample_product()
    good_rewrite = (
        "Brushed stainless steel 2-slice toaster with 38 mm wide slots, 950 W power, "
        "and 2 years warranty. Not dishwasher-safe."
    )
    violations = run_deterministic_guard(orig, good_rewrite)
    assert violations == []


def test_deterministic_guard_blocks_hallucinated_numbers_and_certifications() -> None:
    orig = _sample_product()
    bad_rewrite = (
        "1500 W stainless steel toaster with 10 years warranty, BPA-free, "
        "and fully dishwasher-safe."
    )
    violations = run_deterministic_guard(orig, bad_rewrite)
    assert any("1500 W" in v for v in violations)
    assert any("10 years" in v for v in violations)
    assert any("bpa-free" in v.lower() for v in violations)


@pytest.mark.asyncio
async def test_two_stage_fact_guard_passes_grounded_and_fails_hallucinated() -> None:
    orig = _sample_product()
    client = MockLLMClient()

    grounded = orig.model_copy(
        update={
            "description": (
                "Key Specifications:\n"
                "- Brushed stainless steel 2-slice toaster\n"
                "- 38 mm extra-wide slots, 950 W\n"
                "- 2 years warranty\n"
                "Not suitable for: Not dishwasher-safe."
            )
        }
    )
    ok_audit = await audit_factuality_async(
        original=orig, rewritten=grounded, llm_client=client, strict=True
    )
    assert ok_audit.passed is True

    hallucinated = orig.model_copy(
        update={
            "description": "2000 W titanium toaster with lifetime warranty and IP68 waterproof seal."
        }
    )
    bad_audit = await audit_factuality_async(
        original=orig, rewritten=hallucinated, llm_client=client, strict=True
    )
    assert bad_audit.passed is False
    assert len(bad_audit.deterministic_violations) >= 2
