"""End-to-end tests for HTML reporting, CLI commands, and FastMCP server tools."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from egeo.cli import app
from egeo.io.loaders import build_demo_dataset
from egeo.mcp_server import (
    audit_factuality,
    generate_pitch_report,
    optimize_listing,
    simulate_rerank,
)

runner = CliRunner()


def test_cli_full_offline_workflow(tmp_path: Path) -> None:
    demo_dir = tmp_path / "demo"
    out_dir = tmp_path / "results"

    # 1. init-demo
    res_init = runner.invoke(app, ["init-demo", "--out", str(demo_dir)])
    assert res_init.exit_code == 0
    assert (demo_dir / "product.json").exists()

    # 2. optimize with mock provider
    res_opt = runner.invoke(
        app,
        [
            "optimize",
            "--dataset",
            str(demo_dir),
            "--provider",
            "mock",
            "--max-iter",
            "2",
            "--out",
            str(out_dir),
        ],
    )
    assert res_opt.exit_code == 0, res_opt.output
    assert (out_dir / "optimized_product.json").exists()
    assert (out_dir / "report.json").exists()
    html_path = out_dir / "pitch_report.html"
    assert html_path.exists()
    html_text = html_path.read_text(encoding="utf-8")
    assert "Mean Rank Improvement" in html_text
    assert "100% Fact-Verified" in html_text

    # 3. audit-facts CLI exit code 0 on optimized listing
    res_audit = runner.invoke(
        app,
        [
            "audit-facts",
            "--original",
            str(demo_dir / "product.json"),
            "--rewritten",
            str(out_dir / "optimized_product.json"),
            "--provider",
            "mock",
        ],
    )
    assert res_audit.exit_code == 0

    # 4. generate-queries CLI
    q_out = tmp_path / "gen_queries.json"
    res_gen = runner.invoke(
        app,
        [
            "generate-queries",
            "--product",
            str(demo_dir / "product.json"),
            "--n",
            "5",
            "--provider",
            "mock",
            "--out",
            str(q_out),
        ],
    )
    assert res_gen.exit_code == 0
    assert len(json.loads(q_out.read_text(encoding="utf-8"))) == 5


@pytest.mark.asyncio
async def test_mcp_server_tools_end_to_end(tmp_path: Path) -> None:
    bundle = build_demo_dataset()
    target_dict = bundle.target.model_dump(mode="json")
    comps_dict = [c.model_dump(mode="json") for c in bundle.competitors]
    queries_dict = [q.model_dump(mode="json") for q in bundle.queries[:6]]

    # optimize_listing tool
    opt_res = await optimize_listing(
        target_product=target_dict,
        competitors=comps_dict,
        queries=queries_dict,
        engines=["openai/gpt-5"],
        provider="mock",
        max_iter=2,
    )
    assert opt_res["val_report"]["mean_rank_delta"] > 0

    # simulate_rerank tool
    sim_res = await simulate_rerank(
        target_before=target_dict,
        target_after=opt_res["best_listing"],
        competitors=comps_dict,
        queries=queries_dict,
        engines=["openai/gpt-5"],
        provider="mock",
    )
    assert sim_res["mean_rank_delta"] > 0

    # audit_factuality tool
    audit_res = await audit_factuality(
        original_product=target_dict,
        rewritten_text=opt_res["best_listing"]["description"],
        provider="mock",
    )
    assert audit_res["passed"] is True

    # generate_pitch_report tool
    report_html = tmp_path / "mcp_pitch.html"
    rep_res = generate_pitch_report(
        evaluation_report_json=json.dumps(sim_res),
        output_path=str(report_html),
    )
    assert rep_res["status"] == "ok"
    assert report_html.exists()
