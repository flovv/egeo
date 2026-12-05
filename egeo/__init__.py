"""egeo — Local-first Generative Engine Optimization (GEO) engine & MCP server for e-commerce."""

from __future__ import annotations

import asyncio
from pathlib import Path

from egeo.contracts import (
    AgentReadinessReport,
    CandidateSet,
    ConstraintQuery,
    ConsumerPersona,
    DatasetBundle,
    EngineMetrics,
    EvaluationReport,
    FactualityAudit,
    FactualityClaim,
    OptimizationIteration,
    OptimizationTrace,
    PersonaVariantCell,
    PretestMatrixReport,
    ProductListing,
    QueryComparison,
    ReadinessCheck,
    SingleRerankResult,
    SpecVariant,
)
from egeo.core import (
    UNIVERSAL_GEO_PLAYBOOK_PROMPT,
    audit_agent_readiness,
    audit_factuality_async,
    build_schema_org_jsonld,
    evaluate_async,
    generate_constraint_queries_async,
    optimize_async,
    pretest_matrix_async,
)
from egeo.integrations import (
    BudgetExceededError,
    HttpLLMClient,
    LLMClient,
    MockLLMClient,
    create_llm_client,
)
from egeo.io import (
    build_demo_dataset,
    build_demo_pretest_inputs,
    export_demo_dataset,
    import_catalog_feed,
    import_merchant_tsv,
    import_merchant_xml,
    import_shopify_json,
    load_dataset,
    render_html_report,
    render_pretest_html_report,
)

__version__ = "0.4.0"

DEFAULT_ENGINES: list[str] = [
    "openai/gpt-5",
    "anthropic/claude-sonnet-4.5",
    "google/gemini-3-flash-preview",
]


def evaluate(
    *,
    target_before: ProductListing,
    target_after: ProductListing,
    candidate_sets: list[CandidateSet],
    engines: list[str] | None = None,
    provider: str = "auto",
    api_key: str | None = None,
    base_url: str | None = None,
    permutations: int = 2,
    max_concurrency: int = 8,
    run_fact_guard: bool = True,
    strict_factuality: bool = True,
    cache_path: str | None = ".egeo_cache.db",
    max_cost_usd: float | None = 5.0,
) -> EvaluationReport:
    """Synchronously evaluate paired before vs. after GEO re-ranking lift."""

    async def _run() -> EvaluationReport:
        client = create_llm_client(
            provider=provider,
            api_key=api_key,
            base_url=base_url,
            cache_path=cache_path,
            max_cost_usd=max_cost_usd,
        )
        try:
            return await evaluate_async(
                target_before=target_before,
                target_after=target_after,
                candidate_sets=candidate_sets,
                engines=engines or DEFAULT_ENGINES,
                llm_client=client,
                permutations=permutations,
                max_concurrency=max_concurrency,
                run_fact_guard=run_fact_guard,
                strict_factuality=strict_factuality,
            )
        finally:
            await client.aclose()

    return asyncio.run(_run())


def optimize(
    *,
    target: ProductListing,
    candidate_sets: list[CandidateSet],
    engines: list[str] | None = None,
    rewriter_model: str | None = None,
    meta_model: str | None = None,
    provider: str = "auto",
    api_key: str | None = None,
    base_url: str | None = None,
    max_iter: int = 3,
    permutations: int = 1,
    train_ratio: float = 0.6,
    strict_factuality: bool = True,
    max_flag_rate: float = 0.05,
    cache_path: str | None = ".egeo_cache.db",
    max_cost_usd: float | None = 5.0,
) -> OptimizationTrace:
    """Synchronously run the query-blind reflective meta-optimizer with Fact-Guard gating."""

    async def _run() -> OptimizationTrace:
        client = create_llm_client(
            provider=provider,
            api_key=api_key,
            base_url=base_url,
            cache_path=cache_path,
            max_cost_usd=max_cost_usd,
        )
        try:
            return await optimize_async(
                target=target,
                candidate_sets=candidate_sets,
                engines=engines or DEFAULT_ENGINES,
                llm_client=client,
                rewriter_model=rewriter_model,
                meta_model=meta_model,
                max_iter=max_iter,
                permutations=permutations,
                train_ratio=train_ratio,
                strict_factuality=strict_factuality,
                max_flag_rate=max_flag_rate,
            )
        finally:
            await client.aclose()

    return asyncio.run(_run())


def pretest_matrix(
    *,
    variants: list[SpecVariant],
    personas: list[ConsumerPersona],
    competitors: list[ProductListing],
    engines: list[str] | None = None,
    baseline_variant_id: str | None = None,
    queries_per_persona: int = 8,
    language: str = "en",
    provider: str = "auto",
    api_key: str | None = None,
    base_url: str | None = None,
    permutations: int = 1,
    max_concurrency: int = 8,
    include_specs: bool = True,
    cache_path: str | None = ".egeo_cache.db",
    max_cost_usd: float | None = 5.0,
) -> PretestMatrixReport:
    """Synchronously pre-test M product-spec variants across K consumer personas."""

    async def _run() -> PretestMatrixReport:
        client = create_llm_client(
            provider=provider,
            api_key=api_key,
            base_url=base_url,
            cache_path=cache_path,
            max_cost_usd=max_cost_usd,
        )
        try:
            return await pretest_matrix_async(
                variants=variants,
                personas=personas,
                competitors=competitors,
                engines=engines or DEFAULT_ENGINES,
                llm_client=client,
                baseline_variant_id=baseline_variant_id,
                queries_per_persona=queries_per_persona,
                language=language,
                permutations=permutations,
                max_concurrency=max_concurrency,
                include_specs=include_specs,
            )
        finally:
            await client.aclose()

    return asyncio.run(_run())


def audit_facts(
    *,
    original: ProductListing,
    rewritten: ProductListing | str,
    provider: str = "auto",
    judge_model: str = "openai/gpt-4.1-mini",
    strict: bool = True,
    deterministic_only: bool = False,
    api_key: str | None = None,
    cache_path: str | None = ".egeo_cache.db",
) -> FactualityAudit:
    """Synchronously audit a rewritten listing against ground-truth product specs."""

    async def _run() -> FactualityAudit:
        if deterministic_only:
            return await audit_factuality_async(
                original=original,
                rewritten=rewritten,
                llm_client=None,
                strict=strict,
            )
        client = create_llm_client(
            provider=provider,
            api_key=api_key,
            cache_path=cache_path,
        )
        try:
            return await audit_factuality_async(
                original=original,
                rewritten=rewritten,
                llm_client=client,
                judge_model=judge_model,
                strict=strict,
            )
        finally:
            await client.aclose()

    return asyncio.run(_run())


def generate_queries(
    *,
    product: ProductListing,
    n_queries: int = 20,
    provider: str = "auto",
    model: str = "openai/gpt-5",
    language: str = "en",
    customer_context: str | None = None,
    api_key: str | None = None,
) -> list[ConstraintQuery]:
    """Synchronously synthesize realistic long-form buyer constraint queries."""

    async def _run() -> list[ConstraintQuery]:
        client = create_llm_client(provider=provider, api_key=api_key)
        try:
            return await generate_constraint_queries_async(
                product=product,
                n_queries=n_queries,
                llm_client=client,
                model=model,
                language=language,
                customer_context=customer_context,
            )
        finally:
            await client.aclose()

    return asyncio.run(_run())


def render_report(report: EvaluationReport, output_path: str | Path | None = None) -> str:
    """Render a standalone self-contained HTML pitch report."""
    return render_html_report(report, output_path=output_path)


def render_pretest_report(
    report: PretestMatrixReport,
    output_path: str | Path | None = None,
) -> str:
    """Render a standalone self-contained HTML Persona x Spec-Variant Heatmap report."""
    return render_pretest_html_report(report, output_path=output_path)


def audit_readiness(
    listing: ProductListing,
    *,
    queries: list[ConstraintQuery] | None = None,
    competitors: list[ProductListing] | None = None,
    top_k: int = 10,
) -> AgentReadinessReport:
    """Audit Gate-1 BM25 retrieval recall, Cold-Start Trust signals, and Schema.org readiness."""
    return audit_agent_readiness(listing, queries=queries, competitors=competitors, top_k=top_k)


def export_jsonld(listing: ProductListing) -> dict[str, object]:
    """Generate machine-readable Schema.org Product JSON-LD for agentic discovery."""
    return build_schema_org_jsonld(listing)


__all__ = [
    "AgentReadinessReport",
    "BudgetExceededError",
    "CandidateSet",
    "ConstraintQuery",
    "ConsumerPersona",
    "DEFAULT_ENGINES",
    "DatasetBundle",
    "EngineMetrics",
    "EvaluationReport",
    "FactualityAudit",
    "FactualityClaim",
    "HttpLLMClient",
    "LLMClient",
    "MockLLMClient",
    "OptimizationIteration",
    "OptimizationTrace",
    "PersonaVariantCell",
    "PretestMatrixReport",
    "ProductListing",
    "QueryComparison",
    "ReadinessCheck",
    "SingleRerankResult",
    "SpecVariant",
    "UNIVERSAL_GEO_PLAYBOOK_PROMPT",
    "__version__",
    "audit_agent_readiness",
    "audit_facts",
    "audit_factuality_async",
    "audit_readiness",
    "build_demo_dataset",
    "build_demo_pretest_inputs",
    "build_schema_org_jsonld",
    "evaluate",
    "evaluate_async",
    "export_demo_dataset",
    "export_jsonld",
    "generate_queries",
    "import_catalog_feed",
    "import_merchant_tsv",
    "import_merchant_xml",
    "import_shopify_json",
    "load_dataset",
    "optimize",
    "optimize_async",
    "pretest_matrix",
    "pretest_matrix_async",
    "render_pretest_report",
    "render_report",
]
