"""Unit tests for statistical metrics and report aggregation."""

from __future__ import annotations

from egeo.core.metrics import paired_bootstrap_ci, wilcoxon_p_value


def test_paired_bootstrap_ci_positive_deltas() -> None:
    deltas = [2.0, 3.0, 2.5, 1.5, 3.0, 2.0, 2.5, 3.5]
    low, high = paired_bootstrap_ci(deltas, n_resamples=500, seed=42)
    assert low > 1.5
    assert high <= 3.5
    assert low < high


def test_paired_bootstrap_ci_constant_and_empty() -> None:
    assert paired_bootstrap_ci([]) == (0.0, 0.0)
    assert paired_bootstrap_ci([1.5, 1.5, 1.5]) == (1.5, 1.5)


def test_wilcoxon_p_value_significant_vs_small() -> None:
    assert wilcoxon_p_value([1.0, 2.0]) is None
    p_val = wilcoxon_p_value([2.0, 3.0, 2.5, 1.5, 3.0, 2.0, 2.5, 3.5])
    assert p_val is not None
    assert p_val < 0.05
