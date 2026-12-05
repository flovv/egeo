"""FastMCP server (`egeo-mcp`) exposing E-GEO simulation, optimization, and auditing tools."""

from __future__ import annotations

import json
from typing import Any

from mcp.server.fastmcp import FastMCP

from egeo.contracts.models import CandidateSet, ConstraintQuery, ProductListing
from egeo.contracts.results import EvaluationReport
from egeo.core.evaluator import evaluate_async
from egeo.core.fact_guard import audit_factuality_async
from egeo.core.optimizer import optimize_async
from egeo.integrations.llm import create_llm_client
from egeo.io.report import render_html_report

mcp = FastMCP(
    "egeo",
    instructions=(
        "Local-first Generative Engine Optimization (GEO) simulator, reflective meta-optimizer, "
        "and strict Fact-Guard for e-commerce product listings."
    ),
)

_DEFAULT_ENGINES = [
    "openai/gpt-5",
    "anthropic/claude-sonnet-4.5",
    "google/gemini-3-flash-preview",
]


def _build_candidate_sets(
    target: ProductListing,
    competitors: list[dict[str, Any]],
    queries: list[dict[str, Any]],
) -> list[CandidateSet]:
    comp_models = [ProductListing.model_validate(c) for c in competitors]
    query_models = [ConstraintQuery.model_validate(q) for q in queries]
    pool = [target, *comp_models]
    return [
        CandidateSet(query=q, target_product_id=target.id, candidates=pool)
        for q in query_models
    ]


@mcp.tool()
async def simulate_rerank(
    target_before: dict[str, Any],
    target_after: dict[str, Any],
    competitors: list[dict[str, Any]],
    queries: list[dict[str, Any]],
    engines: list[str] | None = None,
    provider: str = "auto",
    permutations: int = 1,
    strict_factuality: bool = True,
) -> dict[str, Any]:
    """Simulate multi-LLM RAG re-ranking before vs. after a GEO listing rewrite.

    Returns mean rank improvement (`original_rank - rewritten_rank`), 95% bootstrap CI,
    Top-3 share lift, adversarial questionable-content flag rate, and Fact-Guard audit.
    """
    orig = ProductListing.model_validate(target_before)
    rew = ProductListing.model_validate(target_after)
    candidate_sets = _build_candidate_sets(orig, competitors, queries)

    client = create_llm_client(provider=provider)
    try:
        report = await evaluate_async(
            target_before=orig,
            target_after=rew,
            candidate_sets=candidate_sets,
            engines=engines or _DEFAULT_ENGINES,
            llm_client=client,
            permutations=permutations,
            run_fact_guard=True,
            strict_factuality=strict_factuality,
        )
        return report.model_dump(mode="json")
    finally:
        await client.aclose()


@mcp.tool()
async def optimize_listing(
    target_product: dict[str, Any],
    competitors: list[dict[str, Any]],
    queries: list[dict[str, Any]],
    engines: list[str] | None = None,
    rewriter_model: str | None = None,
    provider: str = "auto",
    max_iter: int = 2,
    strict_factuality: bool = True,
) -> dict[str, Any]:
    """Run the query-blind reflective meta-optimizer with strict Fact-Guard gating.

    Splits queries into train/validation, rewrites the listing without seeing queries,
    verifies zero hallucinated specs, and returns the winning listing plus validation metrics.
    """
    orig = ProductListing.model_validate(target_product)
    candidate_sets = _build_candidate_sets(orig, competitors, queries)

    client = create_llm_client(provider=provider)
    try:
        trace = await optimize_async(
            target=orig,
            candidate_sets=candidate_sets,
            engines=engines or _DEFAULT_ENGINES,
            llm_client=client,
            rewriter_model=rewriter_model,
            max_iter=max_iter,
            strict_factuality=strict_factuality,
        )
        return trace.model_dump(mode="json")
    finally:
        await client.aclose()


@mcp.tool()
async def audit_factuality(
    original_product: dict[str, Any],
    rewritten_text: str,
    provider: str = "auto",
    strict: bool = True,
    deterministic_only: bool = False,
) -> dict[str, Any]:
    """Audit a rewritten product description against ground-truth product specs.

    Combines a zero-cost deterministic numeric/compliance guard with an atomic claim
    entailment check so no unsupported attributes or warranties slip into production feeds.
    """
    orig = ProductListing.model_validate(original_product)
    if deterministic_only:
        audit = await audit_factuality_async(
            original=orig,
            rewritten=rewritten_text,
            llm_client=None,
            strict=strict,
        )
        return audit.model_dump(mode="json")

    client = create_llm_client(provider=provider)
    try:
        audit = await audit_factuality_async(
            original=orig,
            rewritten=rewritten_text,
            llm_client=client,
            strict=strict,
        )
        return audit.model_dump(mode="json")
    finally:
        await client.aclose()


@mcp.tool()
def generate_pitch_report(
    evaluation_report_json: str,
    output_path: str = "./pitch_report.html",
) -> dict[str, Any]:
    """Generate a self-contained standalone HTML pitch report from an EvaluationReport JSON."""
    data = json.loads(evaluation_report_json)
    report = EvaluationReport.model_validate(data)
    render_html_report(report, output_path=output_path)
    return {
        "status": "ok",
        "output_path": output_path,
        "mean_rank_delta": report.mean_rank_delta,
        "top3_rate_after": report.top3_rate_after,
    }


@mcp.tool()
async def pretest_specs(
    variants: list[dict[str, Any]],
    personas: list[dict[str, Any]],
    competitors: list[dict[str, Any]],
    engines: list[str] | None = None,
    queries_per_persona: int = 6,
    provider: str = "auto",
    permutations: int = 1,
    output_html_path: str | None = None,
) -> dict[str, Any]:
    """Pre-test multiple product spec variants against multiple consumer personas.

    Returns a Persona x Spec-Variant ranking matrix (`PretestMatrixReport`) and optionally
    writes a standalone HTML heatmap report when `output_html_path` is provided.
    """
    from egeo.contracts.models import ConsumerPersona, SpecVariant
    from egeo.core.pretest import pretest_matrix_async
    from egeo.io.report import render_pretest_html_report

    v_models = [SpecVariant.model_validate(v) for v in variants]
    p_models = [ConsumerPersona.model_validate(p) for p in personas]
    c_models = [ProductListing.model_validate(c) for c in competitors]

    client = create_llm_client(provider=provider)
    try:
        report = await pretest_matrix_async(
            variants=v_models,
            personas=p_models,
            competitors=c_models,
            engines=engines or _DEFAULT_ENGINES,
            llm_client=client,
            queries_per_persona=queries_per_persona,
            permutations=permutations,
        )
        if output_html_path:
            render_pretest_html_report(report, output_path=output_html_path)
        return report.model_dump(mode="json")
    finally:
        await client.aclose()


@mcp.tool()
def audit_agent_readiness(
    product: dict[str, Any],
    queries: list[dict[str, Any]] | None = None,
    competitors: list[dict[str, Any]] | None = None,
    top_k: int = 10,
) -> dict[str, Any]:
    """Audit Gate-1 BM25 retrieval recall, Cold-Start Trust signals, and Schema.org JSON-LD readiness."""
    from egeo.core.readiness import audit_agent_readiness as _audit_readiness

    prod = ProductListing.model_validate(product)
    q_models = [ConstraintQuery.model_validate(q) for q in queries] if queries else None
    c_models = [ProductListing.model_validate(c) for c in competitors] if competitors else None
    report = _audit_readiness(prod, queries=q_models, competitors=c_models, top_k=top_k)
    return report.model_dump(mode="json")


def main() -> None:
    """CLI entrypoint for `egeo-mcp`."""
    mcp.run()


if __name__ == "__main__":
    main()
