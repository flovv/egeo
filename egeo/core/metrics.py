"""Statistical aggregation and ranking metrics for E-GEO evaluations."""

from __future__ import annotations

from collections import defaultdict

import numpy as np
from scipy import stats

from egeo.contracts.models import CandidateSet, ProductListing
from egeo.contracts.results import (
    EngineMetrics,
    EvaluationReport,
    FactualityAudit,
    QueryComparison,
    SingleRerankResult,
)


def paired_bootstrap_ci(
    deltas: list[float],
    *,
    n_resamples: int = 1000,
    confidence: float = 0.95,
    seed: int = 42,
) -> tuple[float, float]:
    """Compute a paired percentile bootstrap confidence interval for mean rank delta."""
    if not deltas:
        return (0.0, 0.0)
    arr = np.asarray(deltas, dtype=float)
    if arr.size == 1 or np.allclose(arr, arr[0]):
        val = float(arr[0])
        return (val, val)
    rng = np.random.default_rng(seed)
    indices = rng.integers(0, arr.size, size=(n_resamples, arr.size))
    means = arr[indices].mean(axis=1)
    alpha = (1.0 - confidence) / 2.0
    low, high = np.quantile(means, [alpha, 1.0 - alpha])
    return (float(low), float(high))


def wilcoxon_p_value(deltas: list[float]) -> float | None:
    """Compute two-sided Wilcoxon signed-rank p-value on per-query rank deltas."""
    arr = np.asarray(deltas, dtype=float)
    nonzero = arr[np.abs(arr) > 1e-12]
    if nonzero.size < 3:
        return None
    try:
        res = stats.wilcoxon(nonzero, alternative="two-sided", zero_method="wilcox")
        p_val = float(res.pvalue)
        return None if np.isnan(p_val) else p_val
    except ValueError:
        return None


def build_evaluation_report(
    *,
    target_before: ProductListing,
    target_after: ProductListing,
    candidate_sets: list[CandidateSet],
    engines: list[str],
    n_permutations: int,
    before_results: list[SingleRerankResult],
    after_results: list[SingleRerankResult],
    factuality: FactualityAudit | None = None,
    total_cost_usd: float = 0.0,
) -> EvaluationReport:
    """Aggregate paired before/after re-ranking results into an `EvaluationReport`."""
    target_id = target_before.id
    query_map = {cs.query.id: cs.query for cs in candidate_sets}
    n_candidates = len(candidate_sets[0].candidates) if candidate_sets else 0

    before_by_engine: dict[str, list[SingleRerankResult]] = defaultdict(list)
    after_by_engine: dict[str, list[SingleRerankResult]] = defaultdict(list)
    before_by_query: dict[str, list[SingleRerankResult]] = defaultdict(list)
    after_by_query: dict[str, list[SingleRerankResult]] = defaultdict(list)

    for r in before_results:
        before_by_engine[r.engine].append(r)
        before_by_query[r.query_id].append(r)
    for r in after_results:
        after_by_engine[r.engine].append(r)
        after_by_query[r.query_id].append(r)

    per_engine: dict[str, EngineMetrics] = {}
    for eng in engines:
        b_list = before_by_engine.get(eng, [])
        a_list = after_by_engine.get(eng, [])
        if not b_list or not a_list:
            continue
        b_ranks = [r.target_rank for r in b_list]
        a_ranks = [r.target_rank for r in a_list]
        b_mean = float(np.mean(b_ranks))
        a_mean = float(np.mean(a_ranks))
        per_engine[eng] = EngineMetrics(
            engine=eng,
            mean_rank_before=round(b_mean, 4),
            mean_rank_after=round(a_mean, 4),
            mean_rank_delta=round(b_mean - a_mean, 4),
            top1_rate_before=round(float(np.mean([rk == 1 for rk in b_ranks])), 4),
            top1_rate_after=round(float(np.mean([rk == 1 for rk in a_ranks])), 4),
            top3_rate_before=round(float(np.mean([rk <= 3 for rk in b_ranks])), 4),
            top3_rate_after=round(float(np.mean([rk <= 3 for rk in a_ranks])), 4),
            questionable_flag_rate_before=round(
                float(np.mean([target_id in r.questionable_ids for r in b_list])), 4
            ),
            questionable_flag_rate_after=round(
                float(np.mean([target_id in r.questionable_ids for r in a_list])), 4
            ),
        )

    per_query: list[QueryComparison] = []
    query_deltas: list[float] = []
    for cs in candidate_sets:
        qid = cs.query.id
        b_list = before_by_query.get(qid, [])
        a_list = after_by_query.get(qid, [])
        if not b_list or not a_list:
            continue
        b_mean = float(np.mean([r.target_rank for r in b_list]))
        a_mean = float(np.mean([r.target_rank for r in a_list]))
        delta = b_mean - a_mean
        query_deltas.append(delta)

        top_comp_before = next(
            (r.ranked_ids[0] for r in b_list if r.ranked_ids and r.ranked_ids[0] != target_id),
            None,
        )
        top_comp_after = next(
            (r.ranked_ids[0] for r in a_list if r.ranked_ids and r.ranked_ids[0] != target_id),
            None,
        )
        per_query.append(
            QueryComparison(
                query_id=qid,
                query_text=query_map[qid].text,
                category=query_map[qid].category,
                mean_rank_before=round(b_mean, 4),
                mean_rank_after=round(a_mean, 4),
                rank_delta=round(delta, 4),
                flagged_before=any(target_id in r.questionable_ids for r in b_list),
                flagged_after=any(target_id in r.questionable_ids for r in a_list),
                top_competitor_before=top_comp_before,
                top_competitor_after=top_comp_after,
                rationale_before=b_list[0].rationale,
                rationale_after=a_list[0].rationale,
            )
        )

    all_b_ranks = [r.target_rank for r in before_results]
    all_a_ranks = [r.target_rank for r in after_results]
    mean_before = float(np.mean(all_b_ranks)) if all_b_ranks else 0.0
    mean_after = float(np.mean(all_a_ranks)) if all_a_ranks else 0.0
    mean_delta = mean_before - mean_after
    ci_low, ci_high = paired_bootstrap_ci(query_deltas)
    p_val = wilcoxon_p_value(query_deltas)

    return EvaluationReport(
        target_product_id=target_id,
        target_before=target_before,
        target_after=target_after,
        engines=engines,
        n_queries=len(candidate_sets),
        n_candidates=n_candidates,
        n_permutations=n_permutations,
        mean_rank_before=round(mean_before, 4),
        mean_rank_after=round(mean_after, 4),
        mean_rank_delta=round(mean_delta, 4),
        ci_95_low=round(ci_low, 4),
        ci_95_high=round(ci_high, 4),
        p_value_wilcoxon=round(p_val, 6) if p_val is not None else None,
        top1_rate_before=round(float(np.mean([rk == 1 for rk in all_b_ranks])), 4)
        if all_b_ranks
        else 0.0,
        top1_rate_after=round(float(np.mean([rk == 1 for rk in all_a_ranks])), 4)
        if all_a_ranks
        else 0.0,
        top3_rate_before=round(float(np.mean([rk <= 3 for rk in all_b_ranks])), 4)
        if all_b_ranks
        else 0.0,
        top3_rate_after=round(float(np.mean([rk <= 3 for rk in all_a_ranks])), 4)
        if all_a_ranks
        else 0.0,
        questionable_flag_rate_before=round(
            float(np.mean([target_id in r.questionable_ids for r in before_results])), 4
        )
        if before_results
        else 0.0,
        questionable_flag_rate_after=round(
            float(np.mean([target_id in r.questionable_ids for r in after_results])), 4
        )
        if after_results
        else 0.0,
        per_engine=per_engine,
        per_query=per_query,
        factuality=factuality,
        total_cost_usd=round(total_cost_usd, 6),
    )
