"""Persona x Product-Spec concept pre-testing matrix engine."""

from __future__ import annotations

from collections import defaultdict

import numpy as np

from egeo.contracts.models import (
    CandidateSet,
    ConstraintQuery,
    ConsumerPersona,
    ProductListing,
    SpecVariant,
)
from egeo.contracts.results import PersonaVariantCell, PretestMatrixReport
from egeo.core.evaluator import evaluate_candidate_sets_async
from egeo.core.query_gen import generate_constraint_queries_async
from egeo.integrations.llm import LLMClient


async def pretest_matrix_async(
    *,
    variants: list[SpecVariant],
    personas: list[ConsumerPersona],
    competitors: list[ProductListing],
    engines: list[str],
    llm_client: LLMClient,
    baseline_variant_id: str | None = None,
    queries_per_persona: int = 8,
    query_gen_model: str | None = None,
    language: str = "en",
    permutations: int = 1,
    max_concurrency: int = 8,
    include_specs: bool = True,
) -> PretestMatrixReport:
    """Evaluate M candidate product-spec variants across K consumer personas.

    For each persona without pre-authored `queries`, synthesizes `queries_per_persona`
    realistic constraint queries seeded by `persona.description`. Then evaluates every
    `SpecVariant` against the shared `competitors` pool using paired deterministic
    shuffling and computes a Persona x Variant ranking matrix.
    """
    if not variants:
        raise ValueError("At least one SpecVariant is required.")
    if not personas:
        raise ValueError("At least one ConsumerPersona is required.")
    if not competitors:
        raise ValueError("At least one competitor ProductListing is required.")

    base_id = baseline_variant_id or variants[0].id
    variant_ids = [v.id for v in variants]
    if base_id not in variant_ids:
        raise ValueError(f"baseline_variant_id '{base_id}' not found in variants: {variant_ids}")

    # 1. Populate queries for any persona that does not already carry queries
    hydrated_personas: list[ConsumerPersona] = []
    qgen_model = query_gen_model or engines[0]
    seed_product = variants[0].listing

    for persona in personas:
        if persona.queries:
            tagged = [
                q.model_copy(update={"category": persona.id})
                for q in persona.queries
            ]
        else:
            raw_qs = await generate_constraint_queries_async(
                product=seed_product,
                n_queries=queries_per_persona,
                llm_client=llm_client,
                model=qgen_model,
                language=language,
                customer_context=f"Persona: {persona.name}\nProfile & Priorities: {persona.description}",
            )
            tagged = [
                ConstraintQuery(
                    id=f"{persona.id}_{idx:02d}",
                    text=q.text,
                    category=persona.id,
                    hard_constraints=q.hard_constraints,
                    soft_preferences=q.soft_preferences,
                )
                for idx, q in enumerate(raw_qs, start=1)
            ]
        hydrated_personas.append(persona.model_copy(update={"queries": tagged}))

    all_queries = [q for p in hydrated_personas for q in p.queries]
    query_to_persona = {q.id: p.id for p in hydrated_personas for q in p.queries}

    # 2. Evaluate each SpecVariant against the shared competitor pool
    target_slot_id = "__pretest_target__"
    raw_ranks: dict[tuple[str, str], list[int]] = defaultdict(list)
    raw_flags: dict[tuple[str, str], list[bool]] = defaultdict(list)

    for variant in variants:
        target_copy = variant.listing.model_copy(update={"id": target_slot_id})
        pool = [target_copy, *competitors]
        candidate_sets = [
            CandidateSet(query=q, target_product_id=target_slot_id, candidates=pool)
            for q in all_queries
        ]
        results = await evaluate_candidate_sets_async(
            llm_client=llm_client,
            candidate_sets=candidate_sets,
            engines=engines,
            permutations=permutations,
            max_concurrency=max_concurrency,
            include_specs=include_specs,
        )
        for r in results:
            pid = query_to_persona[r.query_id]
            raw_ranks[(pid, variant.id)].append(r.target_rank)
            raw_flags[(pid, variant.id)].append(target_slot_id in r.questionable_ids)

    # 3. Compute baseline means per persona for delta calculation
    baseline_mean_by_persona: dict[str, float] = {}
    for p in hydrated_personas:
        ranks = raw_ranks[(p.id, base_id)]
        baseline_mean_by_persona[p.id] = float(np.mean(ranks)) if ranks else 0.0

    # 4. Assemble PersonaVariantCell matrix and winners
    cells: list[PersonaVariantCell] = []
    winner_by_persona: dict[str, str] = {}

    for p in hydrated_personas:
        best_vid = variants[0].id
        best_rank = float("inf")
        for v in variants:
            ranks = raw_ranks[(p.id, v.id)]
            flags = raw_flags[(p.id, v.id)]
            mean_rk = float(np.mean(ranks)) if ranks else 0.0
            delta = baseline_mean_by_persona[p.id] - mean_rk
            top1 = float(np.mean([rk == 1 for rk in ranks])) if ranks else 0.0
            top3 = float(np.mean([rk <= 3 for rk in ranks])) if ranks else 0.0
            flag_r = float(np.mean(flags)) if flags else 0.0

            cells.append(
                PersonaVariantCell(
                    persona_id=p.id,
                    variant_id=v.id,
                    n_queries=len(p.queries),
                    mean_rank=round(mean_rk, 4),
                    rank_delta_vs_baseline=round(delta, 4),
                    top1_rate=round(top1, 4),
                    top3_rate=round(top3, 4),
                    flag_rate=round(flag_r, 4),
                )
            )
            if mean_rk < best_rank:
                best_rank = mean_rk
                best_vid = v.id
        winner_by_persona[p.id] = best_vid

    variant_overall_mean_rank: dict[str, float] = {}
    variant_overall_top3_rate: dict[str, float] = {}
    for v in variants:
        all_v_ranks = [rk for p in hydrated_personas for rk in raw_ranks[(p.id, v.id)]]
        variant_overall_mean_rank[v.id] = (
            round(float(np.mean(all_v_ranks)), 4) if all_v_ranks else 0.0
        )
        variant_overall_top3_rate[v.id] = (
            round(float(np.mean([rk <= 3 for rk in all_v_ranks])), 4) if all_v_ranks else 0.0
        )

    overall_winner_id = min(variant_overall_mean_rank, key=lambda vid: variant_overall_mean_rank[vid])

    return PretestMatrixReport(
        baseline_variant_id=base_id,
        variants=variants,
        personas=hydrated_personas,
        engines=engines,
        n_competitors=len(competitors),
        n_permutations=permutations,
        cells=cells,
        overall_winner_id=overall_winner_id,
        winner_by_persona=winner_by_persona,
        variant_overall_mean_rank=variant_overall_mean_rank,
        variant_overall_top3_rate=variant_overall_top3_rate,
        total_cost_usd=round(llm_client.cost_tracker.total_cost_usd, 6),
    )
