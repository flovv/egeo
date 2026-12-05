"""Tests for Cold-Start Trust signals, Gate-1 BM25 readiness, Schema.org JSON-LD, CLI, and MCP."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from egeo.cli import app
from egeo.core.evaluator import evaluate_async
from egeo.core.readiness import audit_agent_readiness, build_schema_org_jsonld
from egeo.integrations.llm import MockLLMClient
from egeo.io.loaders import build_demo_dataset, export_demo_dataset
from egeo.mcp_server import audit_agent_readiness as mcp_audit_readiness

runner = CliRunner()


def test_schema_org_jsonld_includes_offer_returns_shipping_reviews_and_specs() -> None:
    bundle = build_demo_dataset()
    enriched = bundle.target.model_copy(
        update={
            "rating": 4.8,
            "review_count": 142,
            "shipping_days": 2,
            "return_window_days": 60,
            "url": "https://example.com/solingen-pro",
        }
    )
    ld = build_schema_org_jsonld(enriched)
    assert ld["@context"] == "https://schema.org"
    assert ld["@type"] == "Product"
    assert ld["sku"] == enriched.id
    offer = ld["offers"]
    assert isinstance(offer, dict)
    assert offer["availability"] == "https://schema.org/InStock"
    assert offer["hasMerchantReturnPolicy"]["merchantReturnDays"] == 60
    assert offer["shippingDetails"]["deliveryTime"]["transitTime"]["maxValue"] == 2
    assert ld["aggregateRating"]["ratingValue"] == 4.8
    assert ld["aggregateRating"]["reviewCount"] == 142
    assert isinstance(ld["additionalProperty"], list)
    assert len(ld["additionalProperty"]) >= len(enriched.specs)


def test_agent_readiness_audit_cold_start_vs_launch_ready() -> None:
    bundle = build_demo_dataset()

    # Cold-start bare listing (no specs, no returns/shipping, out of stock)
    weak = bundle.target.model_copy(
        update={
            "specs": {},
            "exclusions": [],
            "in_stock": False,
            "review_count": 0,
        }
    )
    weak_report = audit_agent_readiness(
        weak, queries=bundle.queries, competitors=bundle.competitors, top_k=3
    )
    assert weak_report.agent_readiness_score < 50.0
    assert len(weak_report.missing_query_terms) > 0

    # Agent-first launch-ready listing (full specs, exclusions, 60-day returns, 2-day shipping, earned mention)
    strong = bundle.target.model_copy(
        update={
            "shipping_days": 2,
            "return_window_days": 60,
            "review_count": 0,
            "third_party_mentions": ["Tested by r/BuyItForLife community"],
        }
    )
    strong_report = audit_agent_readiness(
        strong, queries=bundle.queries, competitors=bundle.competitors, top_k=3
    )
    assert strong_report.agent_readiness_score >= 90.0
    assert strong_report.recall_at_k is not None
    assert weak_report.recall_at_k is not None
    assert strong_report.recall_at_k >= 0.7
    assert strong_report.recall_at_k > weak_report.recall_at_k


@pytest.mark.asyncio
async def test_cold_start_trust_and_out_of_stock_affect_reranking() -> None:
    bundle = build_demo_dataset()
    client = MockLLMClient()

    in_stock_strong = bundle.target.model_copy(
        update={
            "in_stock": True,
            "rating": 4.7,
            "review_count": 320,
            "return_window_days": 60,
            "third_party_mentions": ["Wirecutter Runner-Up"],
        }
    )
    out_of_stock = in_stock_strong.model_copy(update={"in_stock": False})

    report = await evaluate_async(
        target_before=out_of_stock,
        target_after=in_stock_strong,
        candidate_sets=bundle.to_candidate_sets()[:4],
        engines=["openai/gpt-5"],
        llm_client=client,
        permutations=1,
        run_fact_guard=False,
    )
    assert report.mean_rank_delta > 0.0


def test_cli_readiness_and_mcp_tool(tmp_path: Path) -> None:
    demo_dir = export_demo_dataset(tmp_path / "demo")
    jsonld_out = tmp_path / "schema.json"
    rep_out = tmp_path / "readiness.json"

    res = runner.invoke(
        app,
        [
            "readiness",
            "--product",
            str(demo_dir / "product.json"),
            "--queries",
            str(demo_dir / "queries.json"),
            "--competitors",
            str(demo_dir / "competitors.json"),
            "--export-jsonld",
            str(jsonld_out),
            "--out",
            str(rep_out),
        ],
    )
    assert res.exit_code == 0, res.output
    assert jsonld_out.exists()
    assert rep_out.exists()
    assert json.loads(jsonld_out.read_text(encoding="utf-8"))["@type"] == "Product"

    # MCP tool check
    bundle = build_demo_dataset()
    mcp_res = mcp_audit_readiness(
        product=bundle.target.model_dump(mode="json"),
        queries=[q.model_dump(mode="json") for q in bundle.queries[:4]],
        competitors=[c.model_dump(mode="json") for c in bundle.competitors],
    )
    assert mcp_res["agent_readiness_score"] > 0
    assert mcp_res["json_ld"]["@type"] == "Product"
