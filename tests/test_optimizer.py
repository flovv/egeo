"""Tests for the query-blind reflective meta-optimizer."""

from __future__ import annotations

import pytest

from egeo.core.optimizer import optimize_async
from egeo.integrations.llm import MockLLMClient
from egeo.io.loaders import build_demo_dataset


@pytest.mark.asyncio
async def test_reflective_meta_optimizer_improves_held_out_val_rank() -> None:
    bundle = build_demo_dataset()
    client = MockLLMClient()

    trace = await optimize_async(
        target=bundle.target,
        candidate_sets=bundle.to_candidate_sets(),
        engines=["openai/gpt-5", "google/gemini-3-flash-preview"],
        llm_client=client,
        max_iter=2,
        permutations=1,
        train_ratio=0.6,
        strict_factuality=True,
    )

    assert len(trace.iterations) == 2
    assert any(it.accepted for it in trace.iterations)
    assert trace.val_report.mean_rank_delta > 0.0
    assert trace.val_report.questionable_flag_rate_after == 0.0
    assert trace.val_report.factuality is not None
    assert trace.val_report.factuality.passed is True
