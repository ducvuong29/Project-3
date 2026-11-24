"""Statistics: Wilson CI, rule-of-three text, cluster bootstrap. Reused scorers are re-exported."""

from __future__ import annotations

import math
import random
from typing import Any, Sequence

from eval_retrieval import mcnemar, paired_bootstrap, retrieval_metrics  # noqa: F401  (re-exports)

ROW_KEYS = ("metric", "arm", "tier", "stratum", "numerator", "denominator", "value",
            "ci_low", "ci_high", "descriptive")
Z95 = 1.96


def wilson(k: int, n: int, z: float = Z95) -> tuple[float, float] | None:
    """Wilson score interval for k events in n trials; None when n == 0."""
    if n <= 0:
        return None
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return max(0.0, centre - half), min(1.0, centre + half)


def format_proportion(num: int, den: int) -> str:
    """``k/N``; zero events render the rule-of-three bound, never ``= 0``."""
    if num == 0 and den > 0:
        return f"0/{den}, upper bound ≈ 3/{den}"
    return f"{num}/{den}"


def percentile_ci(stats: Sequence[float], alpha: float = 0.05) -> tuple[float, float]:
    """Percentile interval of resampled statistics (same index rule as ``paired_bootstrap``)."""
    ordered = sorted(stats)
    n = len(ordered)
    lo = ordered[int(math.floor(alpha / 2 * n))]
    hi = ordered[min(n - 1, int(math.ceil((1 - alpha / 2) * n)) - 1)]
    return lo, hi


def cluster_bootstrap(values: Sequence[float], clusters: Sequence[Any], n_resamples: int = 10000,
                      seed: int = 0, alpha: float = 0.05,
                      weights: Sequence[float] | None = None) -> dict[str, float]:
    """Mean of ``values`` with a percentile CI from resampling whole clusters.

    With ``weights`` the estimator is the ratio ``sum(values) / sum(weights)`` (for example
    covered facts over facts, one cluster per item); without, every item weighs 1.

    With every cluster a singleton this equals ``paired_bootstrap([0]*n, values)``'s
    ``diff``/``ci_low``/``ci_high``: the same draws and the same summation order.
    """
    assert len(values) == len(clusters) and values, "need non-empty values with one cluster each"
    weights = [1] * len(values) if weights is None else list(weights)
    assert len(weights) == len(values)
    order: dict[Any, int] = {}
    sums: list[float] = []
    sizes: list[float] = []
    for value, weight, cluster in zip(values, weights, clusters):
        idx = order.setdefault(cluster, len(order))
        if idx == len(sums):
            sums.append(0.0)
            sizes.append(0)
        sums[idx] += value
        sizes[idx] += weight
    total = sum(weights)
    count = len(sums)
    rng = random.Random(seed)
    draws = []
    for _ in range(n_resamples):
        picked = rng.choices(range(count), k=count)
        draws.append(sum(map(sums.__getitem__, picked)) / sum(map(sizes.__getitem__, picked)))
    lo, hi = percentile_ci(draws, alpha)
    return {"mean": sum(values) / total, "ci_low": lo, "ci_high": hi}


def make_row(metric: str, arm: str, tier: str, stratum: str, numerator: float | int | None,
             denominator: int | None, value: float | None, ci: tuple[float, float] | None = None,
             descriptive: bool = False) -> dict[str, Any]:
    """One ``metrics.json`` row with exactly the 10 pinned keys."""
    return {"metric": metric, "arm": arm, "tier": tier, "stratum": stratum,
            "numerator": numerator, "denominator": denominator, "value": value,
            "ci_low": ci[0] if ci else None, "ci_high": ci[1] if ci else None,
            "descriptive": descriptive}


def proportion_row(metric: str, arm: str, tier: str, stratum: str, k: int, n: int,
                   descriptive: bool = False) -> dict[str, Any]:
    """A binary proportion row with a Wilson 95% CI (all-None value when n == 0)."""
    value = k / n if n else None
    return make_row(metric, arm, tier, stratum, k, n, value, wilson(k, n), descriptive)


def paired_ratio_bootstrap(first: Sequence[tuple[float, float]], second: Sequence[tuple[float, float]],
                           n_resamples: int = 10000, seed: int = 0, alpha: float = 0.05) -> dict[str, float]:
    """Ratio-of-sums difference ``second - first`` with a percentile CI, resampling questions.

    ``first[i]`` and ``second[i]`` are the (events, trials) of the same question in each arm; a
    question is drawn once and contributes to both arms, so the pairing is kept.
    """
    assert len(first) == len(second) and first, "need one (events, trials) per arm for every question"
    count = len(first)
    rng = random.Random(seed)

    def ratio(pairs: Sequence[tuple[float, float]], picked: Sequence[int]) -> float:
        return sum(pairs[i][0] for i in picked) / sum(pairs[i][1] for i in picked)

    draws = []
    for _ in range(n_resamples):
        picked = rng.choices(range(count), k=count)
        draws.append(ratio(second, picked) - ratio(first, picked))
    lo, hi = percentile_ci(draws, alpha)
    everyone = range(count)
    return {"diff": ratio(second, everyone) - ratio(first, everyone), "ci_low": lo, "ci_high": hi}


def holm(p_values: Sequence[float], alpha: float = 0.05) -> list[dict[str, Any]]:
    """Holm step-down over one family: ``[{"p", "adjusted", "reject"}]`` in input order.

    Adjusted p = running maximum of ``(m - rank) * p`` over the ascending order, capped at 1, so it is
    monotone in the raw p and ``reject`` is ``adjusted <= alpha``.
    """
    m = len(p_values)
    order = sorted(range(m), key=lambda i: (p_values[i], i))
    out: list[dict[str, Any]] = [{} for _ in range(m)]
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * p_values[i]))
        out[i] = {"p": p_values[i], "adjusted": running, "reject": running <= alpha}
    return out


def bootstrap_p(values: Sequence[float], weights: Sequence[float] | None = None,
                n_resamples: int = 10000, seed: int = 0) -> float:
    """Two-sided bootstrap p of a paired ratio difference: ``2 * min(P(d <= 0), P(d >= 0))``.

    Same draws as ``cluster_bootstrap`` with one cluster per item (seed 0, 10,000 resamples,
    statistic ``sum(values) / sum(weights)`` of the resampled items); floored at ``1 / (B + 1)``, capped at 1.
    """
    assert values, "need non-empty values"
    weights = [1] * len(values) if weights is None else list(weights)
    assert len(weights) == len(values)
    count = len(values)
    rng = random.Random(seed)
    le = ge = 0
    for _ in range(n_resamples):
        picked = rng.choices(range(count), k=count)
        d = sum(map(values.__getitem__, picked)) / sum(map(weights.__getitem__, picked))
        le += d <= 0
        ge += d >= 0
    p = 2 * min(le, ge) / n_resamples
    return min(1.0, max(p, 1 / (n_resamples + 1)))
