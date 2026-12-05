"""Result and reporting Pydantic v2 schemas for egeo."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from egeo.contracts.models import ConsumerPersona, ProductListing, SpecVariant


class SingleRerankResult(BaseModel):
    """Result of a single LLM re-ranking call for one query, engine, and permutation."""

    engine: str
    query_id: str
    permutation_seed: int
    ranked_ids: list[str]
    target_rank: int = Field(..., ge=1)
    questionable_ids: list[str] = Field(default_factory=list)
    rationale: str | None = None


class FactualityClaim(BaseModel):
    """Atomic factual claim checked against the ground-truth listing specs."""

    claim: str
    verdict: Literal["entailed", "unsupported", "contradicted"]
    evidence: str | None = None


class FactualityAudit(BaseModel):
    """Two-stage factuality audit result (deterministic guard + atomic claim check)."""

    passed: bool
    strict: bool = True
    deterministic_violations: list[str] = Field(default_factory=list)
    claims: list[FactualityClaim] = Field(default_factory=list)
    unsupported_count: int = 0
    contradicted_count: int = 0
    summary: str = ""


class EngineMetrics(BaseModel):
    """Aggregated ranking metrics for a single generative engine."""

    engine: str
    mean_rank_before: float
    mean_rank_after: float
    mean_rank_delta: float
    top1_rate_before: float
    top1_rate_after: float
    top3_rate_before: float
    top3_rate_after: float
    questionable_flag_rate_before: float
    questionable_flag_rate_after: float


class QueryComparison(BaseModel):
    """Per-query before/after comparison aggregated across engines and permutations."""

    query_id: str
    query_text: str
    category: str | None = None
    mean_rank_before: float
    mean_rank_after: float
    rank_delta: float
    flagged_before: bool = False
    flagged_after: bool = False
    top_competitor_before: str | None = None
    top_competitor_after: str | None = None
    rationale_before: str | None = None
    rationale_after: str | None = None


class EvaluationReport(BaseModel):
    """Full paired before/after evaluation report across engines and queries."""

    target_product_id: str
    target_before: ProductListing
    target_after: ProductListing
    engines: list[str]
    n_queries: int
    n_candidates: int
    n_permutations: int
    mean_rank_before: float
    mean_rank_after: float
    mean_rank_delta: float
    ci_95_low: float
    ci_95_high: float
    p_value_wilcoxon: float | None = None
    top1_rate_before: float
    top1_rate_after: float
    top3_rate_before: float
    top3_rate_after: float
    questionable_flag_rate_before: float
    questionable_flag_rate_after: float
    per_engine: dict[str, EngineMetrics]
    per_query: list[QueryComparison]
    factuality: FactualityAudit | None = None
    total_cost_usd: float = 0.0


class OptimizationIteration(BaseModel):
    """Telemetry for a single reflective meta-optimization iteration."""

    iteration: int
    strategy_prompt: str
    candidate_listing: ProductListing
    factuality: FactualityAudit
    accepted: bool
    rejection_reason: str | None = None
    train_rank_delta: float | None = None
    val_rank_delta: float | None = None
    val_flag_rate: float | None = None


class OptimizationTrace(BaseModel):
    """Complete output of the reflective meta-optimizer loop."""

    target_before: ProductListing
    best_listing: ProductListing
    best_strategy_prompt: str
    val_report: EvaluationReport
    iterations: list[OptimizationIteration]
    total_cost_usd: float = 0.0


class PersonaVariantCell(BaseModel):
    """Aggregated ranking metrics for one `(ConsumerPersona, SpecVariant)` pair."""

    persona_id: str
    variant_id: str
    n_queries: int
    mean_rank: float
    rank_delta_vs_baseline: float
    top1_rate: float
    top3_rate: float
    flag_rate: float


class PretestMatrixReport(BaseModel):
    """Cross-tabulated Persona x Spec-Variant concept pre-testing report."""

    baseline_variant_id: str
    variants: list[SpecVariant]
    personas: list[ConsumerPersona]
    engines: list[str]
    n_competitors: int
    n_permutations: int
    cells: list[PersonaVariantCell]
    overall_winner_id: str
    winner_by_persona: dict[str, str]
    variant_overall_mean_rank: dict[str, float]
    variant_overall_top3_rate: dict[str, float]
    total_cost_usd: float = 0.0


class ReadinessCheck(BaseModel):
    """Single diagnostic check for agent-first brand readiness (Gate 1 + Schema.org + Trust)."""

    code: str
    status: Literal["pass", "warn", "fail"]
    message: str
    recommendation: str | None = None


class AgentReadinessReport(BaseModel):
    """Gate 1 retrieval recall, Cold-Start Trust audit, and Schema.org JSON-LD readiness report."""

    product_id: str
    agent_readiness_score: float = Field(..., ge=0.0, le=100.0)
    checks: list[ReadinessCheck]
    recall_at_k: float | None = None
    top_k: int = 10
    mean_bm25_rank: float | None = None
    missing_query_terms: list[str] = Field(default_factory=list)
    json_ld: dict[str, object] = Field(default_factory=dict)


