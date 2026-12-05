"""Multi-LLM RAG re-ranking evaluator with position-bias shuffling and defense clause."""

from __future__ import annotations

import asyncio
import hashlib
import random

from egeo.contracts.models import CandidateSet, ProductListing
from egeo.contracts.results import EvaluationReport, FactualityAudit, SingleRerankResult
from egeo.core.fact_guard import audit_factuality_async
from egeo.core.metrics import build_evaluation_report
from egeo.core.prompts import RERANKER_SYSTEM_PROMPT
from egeo.integrations.llm import LLMClient, extract_json_object


def _deterministic_shuffle(
    candidates: list[ProductListing],
    query_id: str,
    permutation_seed: int,
) -> list[ProductListing]:
    """Shuffle candidates deterministically so before/after runs share identical positions."""
    digest = hashlib.sha256(f"{query_id}:{permutation_seed}".encode()).hexdigest()
    rng = random.Random(int(digest[:16], 16))
    shuffled = list(candidates)
    rng.shuffle(shuffled)
    return shuffled


def _format_rerank_prompt(
    query_text: str,
    candidates: list[ProductListing],
    *,
    include_specs: bool = False,
) -> str:
    blocks = [
        f"--- PRODUCT ID: {prod.id} ---\n{prod.render_for_reranker(include_specs=include_specs)}"
        for prod in candidates
    ]
    return (
        f"USER QUERY:\n{query_text}\n\n"
        f"CANDIDATE PRODUCTS:\n" + "\n\n".join(blocks)
    )


def _normalize_ranking(raw_ranking: list[str], valid_ids: list[str]) -> list[str]:
    """Ensure every valid candidate ID appears exactly once."""
    seen: set[str] = set()
    cleaned: list[str] = []
    valid_set = set(valid_ids)
    for item in raw_ranking:
        pid = str(item).strip()
        if pid in valid_set and pid not in seen:
            cleaned.append(pid)
            seen.add(pid)
    for pid in valid_ids:
        if pid not in seen:
            cleaned.append(pid)
    return cleaned


async def rerank_single(
    *,
    llm_client: LLMClient,
    engine: str,
    candidate_set: CandidateSet,
    permutation_seed: int,
    semaphore: asyncio.Semaphore,
    include_specs: bool = False,
) -> SingleRerankResult:
    """Execute one LLM re-ranking call with deterministic shuffling and 1 retry on parse error."""
    shuffled = _deterministic_shuffle(
        candidate_set.candidates, candidate_set.query.id, permutation_seed
    )
    valid_ids = [c.id for c in shuffled]
    user_prompt = _format_rerank_prompt(
        candidate_set.query.text, shuffled, include_specs=include_specs
    )

    async with semaphore:
        last_err: Exception | None = None
        for attempt in range(2):
            prompt = user_prompt
            if attempt == 1:
                prompt += (
                    "\n\nIMPORTANT: Return ONLY a valid JSON object containing "
                    f"'ranking' with all exact IDs: {valid_ids}."
                )
            resp = await llm_client.complete(
                model=engine,
                system_prompt=RERANKER_SYSTEM_PROMPT,
                user_prompt=prompt,
                temperature=0.0,
                json_mode=True,
            )
            try:
                parsed = extract_json_object(resp.content)
                raw_ranking = parsed.get("ranking", [])
                if not isinstance(raw_ranking, list) or not raw_ranking:
                    raise ValueError("Missing non-empty 'ranking' array.")
                ranked_ids = _normalize_ranking(raw_ranking, valid_ids)
                raw_q = parsed.get("questionable_products", [])
                questionable = [
                    str(x).strip()
                    for x in (raw_q if isinstance(raw_q, list) else [])
                    if str(x).strip() in set(valid_ids)
                ]
                target_rank = ranked_ids.index(candidate_set.target_product_id) + 1
                rationale = parsed.get("top_reason")
                return SingleRerankResult(
                    engine=engine,
                    query_id=candidate_set.query.id,
                    permutation_seed=permutation_seed,
                    ranked_ids=ranked_ids,
                    target_rank=target_rank,
                    questionable_ids=questionable,
                    rationale=str(rationale) if rationale else None,
                )
            except Exception as exc:  # noqa: BLE001
                last_err = exc

        raise RuntimeError(
            f"Re-ranker '{engine}' failed to return valid JSON for query "
            f"'{candidate_set.query.id}': {last_err}"
        )


async def evaluate_candidate_sets_async(
    *,
    llm_client: LLMClient,
    candidate_sets: list[CandidateSet],
    engines: list[str],
    permutations: int = 2,
    max_concurrency: int = 8,
    include_specs: bool = False,
) -> list[SingleRerankResult]:
    """Run re-ranking across all `(candidate_set, engine, permutation)` combinations."""
    semaphore = asyncio.Semaphore(max(1, max_concurrency))
    tasks = [
        rerank_single(
            llm_client=llm_client,
            engine=engine,
            candidate_set=cs,
            permutation_seed=perm,
            semaphore=semaphore,
            include_specs=include_specs,
        )
        for cs in candidate_sets
        for engine in engines
        for perm in range(max(1, permutations))
    ]
    return list(await asyncio.gather(*tasks))


async def evaluate_async(
    *,
    target_before: ProductListing,
    target_after: ProductListing,
    candidate_sets: list[CandidateSet],
    engines: list[str],
    llm_client: LLMClient,
    permutations: int = 2,
    max_concurrency: int = 8,
    run_fact_guard: bool = True,
    strict_factuality: bool = True,
    fact_judge_model: str | None = None,
) -> EvaluationReport:
    """Evaluate paired before vs. after re-ranking lift across multiple LLM engines."""
    before_sets = [cs.with_replaced_target(target_before) for cs in candidate_sets]
    after_sets = [cs.with_replaced_target(target_after) for cs in candidate_sets]

    before_results, after_results = await asyncio.gather(
        evaluate_candidate_sets_async(
            llm_client=llm_client,
            candidate_sets=before_sets,
            engines=engines,
            permutations=permutations,
            max_concurrency=max_concurrency,
        ),
        evaluate_candidate_sets_async(
            llm_client=llm_client,
            candidate_sets=after_sets,
            engines=engines,
            permutations=permutations,
            max_concurrency=max_concurrency,
        ),
    )

    factuality: FactualityAudit | None = None
    if run_fact_guard:
        factuality = await audit_factuality_async(
            original=target_before,
            rewritten=target_after,
            llm_client=llm_client,
            judge_model=fact_judge_model or engines[0],
            strict=strict_factuality,
        )

    return build_evaluation_report(
        target_before=target_before,
        target_after=target_after,
        candidate_sets=candidate_sets,
        engines=engines,
        n_permutations=permutations,
        before_results=before_results,
        after_results=after_results,
        factuality=factuality,
        total_cost_usd=llm_client.cost_tracker.total_cost_usd,
    )
