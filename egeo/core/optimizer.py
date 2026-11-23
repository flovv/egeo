"""GEPA-inspired query-blind reflective prompt meta-optimizer with Fact-Guard gating."""

from __future__ import annotations

from egeo.contracts.models import CandidateSet, ProductListing
from egeo.contracts.results import (
    OptimizationIteration,
    OptimizationTrace,
    SingleRerankResult,
)
from egeo.core.evaluator import evaluate_candidate_sets_async
from egeo.core.fact_guard import audit_factuality_async
from egeo.core.metrics import build_evaluation_report
from egeo.core.prompts import META_OPTIMIZER_SYSTEM_PROMPT, UNIVERSAL_GEO_PLAYBOOK_PROMPT
from egeo.integrations.llm import LLMClient, extract_json_object


def _split_train_val(
    candidate_sets: list[CandidateSet],
    train_ratio: float = 0.6,
) -> tuple[list[CandidateSet], list[CandidateSet]]:
    """Deterministic split into train and held-out validation queries."""
    n = len(candidate_sets)
    if n <= 2:
        return candidate_sets, candidate_sets
    split_idx = max(1, min(n - 1, int(round(n * train_ratio))))
    return candidate_sets[:split_idx], candidate_sets[split_idx:]


async def _rewrite_listing(
    *,
    llm_client: LLMClient,
    rewriter_model: str,
    strategy_prompt: str,
    target: ProductListing,
    repair_feedback: str | None = None,
) -> ProductListing:
    """Query-blind rewrite: rewriter sees ONLY the strategy prompt and target product specs."""
    user_prompt = (
        "SOURCE PRODUCT LISTING (GROUND TRUTH):\n"
        f"{target.render_for_reranker(include_specs=True)}"
    )
    if repair_feedback:
        user_prompt += (
            "\n\nFACTUALITY REPAIR REQUIRED:\n"
            f"Your previous draft failed factuality checks:\n{repair_feedback}\n"
            "Fix every violation strictly using only verified facts from the SOURCE PRODUCT LISTING."
        )

    resp = await llm_client.complete(
        model=rewriter_model,
        system_prompt=strategy_prompt,
        user_prompt=user_prompt,
        temperature=0.2,
        json_mode=True,
    )
    parsed = extract_json_object(resp.content)
    new_title = str(parsed.get("title", target.title)).strip() or target.title
    new_desc = str(parsed.get("description", target.description)).strip() or target.description
    return target.model_copy(update={"title": new_title, "description": new_desc})


async def _reflect_and_mutate_prompt(
    *,
    llm_client: LLMClient,
    meta_model: str,
    current_prompt: str,
    train_report_summary: str,
    failure_traces: list[str],
) -> str:
    """Reflect on train-split ranking losses to propose an improved general strategy prompt."""
    traces_block = "\n".join(f"- {t}" for t in failure_traces) or "- No major ranking losses."
    user_prompt = (
        f"CURRENT STRATEGY PROMPT:\n{current_prompt}\n\n"
        f"PERFORMANCE SUMMARY:\n{train_report_summary}\n\n"
        f"SAMPLE LOSS DIAGNOSTICS (where competitors outranked target):\n{traces_block}\n\n"
        "Propose an improved, general, query-blind rewriting strategy prompt."
    )
    resp = await llm_client.complete(
        model=meta_model,
        system_prompt=META_OPTIMIZER_SYSTEM_PROMPT,
        user_prompt=user_prompt,
        temperature=0.3,
        json_mode=True,
    )
    try:
        parsed = extract_json_object(resp.content)
        improved = str(parsed.get("improved_strategy_prompt", "")).strip()
        return improved if len(improved) > 40 else current_prompt
    except Exception:  # noqa: BLE001
        return current_prompt


async def optimize_async(
    *,
    target: ProductListing,
    candidate_sets: list[CandidateSet],
    engines: list[str],
    llm_client: LLMClient,
    rewriter_model: str | None = None,
    meta_model: str | None = None,
    fact_judge_model: str | None = None,
    max_iter: int = 3,
    permutations: int = 1,
    train_ratio: float = 0.6,
    strict_factuality: bool = True,
    max_flag_rate: float = 0.05,
    max_repair_attempts: int = 2,
    max_concurrency: int = 8,
    initial_strategy_prompt: str = UNIVERSAL_GEO_PLAYBOOK_PROMPT,
) -> OptimizationTrace:
    """Run the query-blind reflective prompt meta-optimizer with Fact-Guard gating.

    1. Splits queries into Train and held-out Val sets.
    2. Computes cached baseline rankings once for Train and Val.
    3. For each iteration `1..max_iter`:
       - Rewrites `target` strictly without seeing any queries.
       - Audits factuality (with up to `max_repair_attempts` repair cycles).
       - Evaluates on Train to gather loss diagnostics and on Val to gate promotion.
       - Reflects on Train diagnostics to mutate the strategy prompt for the next round.
    """
    rw_model = rewriter_model or engines[0]
    m_model = meta_model or rw_model
    f_model = fact_judge_model or engines[0]

    train_sets, val_sets = _split_train_val(candidate_sets, train_ratio=train_ratio)
    train_before_sets = [cs.with_replaced_target(target) for cs in train_sets]
    val_before_sets = [cs.with_replaced_target(target) for cs in val_sets]

    # Compute baseline once (cached across iterations)
    train_baseline: list[SingleRerankResult] = await evaluate_candidate_sets_async(
        llm_client=llm_client,
        candidate_sets=train_before_sets,
        engines=engines,
        permutations=permutations,
        max_concurrency=max_concurrency,
    )
    if train_sets is val_sets:
        val_baseline = train_baseline
    else:
        val_baseline = await evaluate_candidate_sets_async(
            llm_client=llm_client,
            candidate_sets=val_before_sets,
            engines=engines,
            permutations=permutations,
            max_concurrency=max_concurrency,
        )

    best_listing = target
    best_strategy = initial_strategy_prompt
    best_val_delta = float("-inf")
    best_val_results: list[SingleRerankResult] = val_baseline
    best_factuality = await audit_factuality_async(
        original=target,
        rewritten=target,
        llm_client=None,
        strict=strict_factuality,
    )

    current_strategy = initial_strategy_prompt
    iterations: list[OptimizationIteration] = []

    for idx in range(1, max(1, max_iter) + 1):
        # Step 1 & 2: Query-blind rewrite + Fact-Guard repair loop
        repair_feedback: str | None = None
        candidate_listing = target
        audit = best_factuality

        for _attempt in range(max_repair_attempts + 1):
            candidate_listing = await _rewrite_listing(
                llm_client=llm_client,
                rewriter_model=rw_model,
                strategy_prompt=current_strategy,
                target=target,
                repair_feedback=repair_feedback,
            )
            audit = await audit_factuality_async(
                original=target,
                rewritten=candidate_listing,
                llm_client=llm_client,
                judge_model=f_model,
                strict=strict_factuality,
            )
            if audit.passed:
                break
            issues = list(audit.deterministic_violations)
            issues.extend(
                f"{c.verdict.upper()}: {c.claim} ({c.evidence or ''})"
                for c in audit.claims
                if c.verdict != "entailed"
            )
            repair_feedback = "\n".join(f"- {msg}" for msg in issues)

        if not audit.passed:
            iterations.append(
                OptimizationIteration(
                    iteration=idx,
                    strategy_prompt=current_strategy,
                    candidate_listing=candidate_listing,
                    factuality=audit,
                    accepted=False,
                    rejection_reason=f"Fact-Guard failed: {audit.summary}",
                )
            )
            continue

        # Step 3: Evaluate on Train split
        train_after_sets = [cs.with_replaced_target(candidate_listing) for cs in train_sets]
        train_after = await evaluate_candidate_sets_async(
            llm_client=llm_client,
            candidate_sets=train_after_sets,
            engines=engines,
            permutations=permutations,
            max_concurrency=max_concurrency,
        )
        train_report = build_evaluation_report(
            target_before=target,
            target_after=candidate_listing,
            candidate_sets=train_sets,
            engines=engines,
            n_permutations=permutations,
            before_results=train_baseline,
            after_results=train_after,
            factuality=audit,
        )

        # Step 4: Evaluate on held-out Val split
        if train_sets is val_sets:
            val_after = train_after
            val_report_iter = train_report
        else:
            val_after_sets = [cs.with_replaced_target(candidate_listing) for cs in val_sets]
            val_after = await evaluate_candidate_sets_async(
                llm_client=llm_client,
                candidate_sets=val_after_sets,
                engines=engines,
                permutations=permutations,
                max_concurrency=max_concurrency,
            )
            val_report_iter = build_evaluation_report(
                target_before=target,
                target_after=candidate_listing,
                candidate_sets=val_sets,
                engines=engines,
                n_permutations=permutations,
                before_results=val_baseline,
                after_results=val_after,
                factuality=audit,
            )

        accepted = False
        rejection_reason: str | None = None
        if val_report_iter.questionable_flag_rate_after > max_flag_rate:
            rejection_reason = (
                f"Flag rate {val_report_iter.questionable_flag_rate_after:.2%} "
                f"exceeded limit {max_flag_rate:.2%}."
            )
        elif val_report_iter.mean_rank_delta > best_val_delta:
            accepted = True
            best_val_delta = val_report_iter.mean_rank_delta
            best_listing = candidate_listing
            best_strategy = current_strategy
            best_val_results = val_after
            best_factuality = audit
        else:
            rejection_reason = (
                f"Val rank delta {val_report_iter.mean_rank_delta:+.3f} did not beat "
                f"champion {best_val_delta:+.3f}."
            )

        iterations.append(
            OptimizationIteration(
                iteration=idx,
                strategy_prompt=current_strategy,
                candidate_listing=candidate_listing,
                factuality=audit,
                accepted=accepted,
                rejection_reason=rejection_reason,
                train_rank_delta=train_report.mean_rank_delta,
                val_rank_delta=val_report_iter.mean_rank_delta,
                val_flag_rate=val_report_iter.questionable_flag_rate_after,
            )
        )

        # Step 5: Reflective prompt mutation for next iteration
        if idx < max_iter:
            worst_queries = sorted(
                train_report.per_query,
                key=lambda q: q.mean_rank_after,
                reverse=True,
            )[:3]
            failure_traces = [
                f"Query '{q.query_id}' (rank after={q.mean_rank_after:.2f}, "
                f"delta={q.rank_delta:+.2f}, top_competitor={q.top_competitor_after}): "
                f"{q.rationale_after or 'Competitor matched buyer constraints more clearly.'}"
                for q in worst_queries
            ]
            summary_lines = [
                f"Train mean rank delta: {train_report.mean_rank_delta:+.3f}",
                f"Train top-3 rate: {train_report.top3_rate_before:.1%} -> "
                f"{train_report.top3_rate_after:.1%}",
            ]
            for eng, em in train_report.per_engine.items():
                summary_lines.append(
                    f"  - {eng}: delta={em.mean_rank_delta:+.3f}, "
                    f"flag_rate={em.questionable_flag_rate_after:.1%}"
                )
            current_strategy = await _reflect_and_mutate_prompt(
                llm_client=llm_client,
                meta_model=m_model,
                current_prompt=best_strategy,
                train_report_summary="\n".join(summary_lines),
                failure_traces=failure_traces,
            )

    final_val_report = build_evaluation_report(
        target_before=target,
        target_after=best_listing,
        candidate_sets=val_sets,
        engines=engines,
        n_permutations=permutations,
        before_results=val_baseline,
        after_results=best_val_results,
        factuality=best_factuality,
        total_cost_usd=llm_client.cost_tracker.total_cost_usd,
    )

    return OptimizationTrace(
        target_before=target,
        best_listing=best_listing,
        best_strategy_prompt=best_strategy,
        val_report=final_val_report,
        iterations=iterations,
        total_cost_usd=round(llm_client.cost_tracker.total_cost_usd, 6),
    )
