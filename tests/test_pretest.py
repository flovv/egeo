"""Tests for Persona x Product-Spec pre-testing matrix, HTML heatmap, CLI, and MCP tool."""

from __future__ import annotations

from pathlib import Path

import pytest
from typer.testing import CliRunner

from egeo.cli import app
from egeo.contracts.models import ConsumerPersona
from egeo.core.pretest import pretest_matrix_async
from egeo.integrations.llm import MockLLMClient
from egeo.io.loaders import build_demo_pretest_inputs
from egeo.io.report import render_pretest_html_report
from egeo.mcp_server import pretest_specs

runner = CliRunner()


@pytest.mark.asyncio
async def test_pretest_matrix_identifies_best_spec_variant_and_renders_heatmap(tmp_path: Path) -> None:
    variants, personas, competitors = build_demo_pretest_inputs()
    client = MockLLMClient()

    report = await pretest_matrix_async(
        variants=variants,
        personas=personas,
        competitors=competitors,
        engines=["openai/gpt-5", "google/gemini-3-flash-preview"],
        llm_client=client,
        permutations=1,
    )

    assert len(report.cells) == len(variants) * len(personas)
    assert report.overall_winner_id in {"v_budget_89", "v_pro_bifl_119"}
    assert (
        report.variant_overall_mean_rank[report.overall_winner_id]
        < report.variant_overall_mean_rank["v_baseline_story"]
    )
    assert set(report.winner_by_persona.keys()) == {p.id for p in personas}

    html_path = tmp_path / "heatmap.html"
    html_out = render_pretest_html_report(report, output_path=html_path)
    assert html_path.exists()
    assert "Persona &times; Product-Spec Heatmap" in html_out
    assert "OVERALL WINNER" in html_out


@pytest.mark.asyncio
async def test_pretest_matrix_auto_synthesizes_queries_when_persona_queries_empty() -> None:
    variants, _, competitors = build_demo_pretest_inputs()
    auto_personas = [
        ConsumerPersona(
            id="eco_buyer",
            name="Eco-Conscious Buyer",
            description="Wants durable repairable steel with transparent warranty and zero plastic waste.",
        )
    ]
    client = MockLLMClient()
    report = await pretest_matrix_async(
        variants=variants[:2],
        personas=auto_personas,
        competitors=competitors,
        engines=["openai/gpt-5"],
        llm_client=client,
        queries_per_persona=4,
    )
    assert len(report.personas[0].queries) == 4
    assert len(report.cells) == 2


def test_cli_pretest_demo(tmp_path: Path) -> None:
    out_dir = tmp_path / "pretest_out"
    res = runner.invoke(
        app,
        ["pretest", "--demo", "--provider", "mock", "--out", str(out_dir)],
    )
    assert res.exit_code == 0, res.output
    assert (out_dir / "pretest_report.json").exists()
    assert (out_dir / "pretest_heatmap.html").exists()


@pytest.mark.asyncio
async def test_mcp_pretest_specs_tool(tmp_path: Path) -> None:
    variants, personas, competitors = build_demo_pretest_inputs()
    html_out = tmp_path / "mcp_heatmap.html"
    res = await pretest_specs(
        variants=[v.model_dump(mode="json") for v in variants],
        personas=[p.model_dump(mode="json") for p in personas],
        competitors=[c.model_dump(mode="json") for c in competitors],
        engines=["openai/gpt-5"],
        provider="mock",
        output_html_path=str(html_out),
    )
    assert res["overall_winner_id"] in {"v_budget_89", "v_pro_bifl_119"}
    assert html_out.exists()
