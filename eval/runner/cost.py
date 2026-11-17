"""Run-level cost, cache-hit aggregation and the peak-hour warning (Stories 4.1, 4.3)."""

from __future__ import annotations

import sys
from collections import Counter
from datetime import datetime
from decimal import Decimal
from typing import Any, Iterable, TextIO

from prices import cost_usd, load_prices, peak_tier, total_cost

PEAK_MESSAGE = (
    "runner: peak hours (DeepSeek peak pricing applies at {now} UTC); "
    "the peak windows are 01:00-04:00 and 06:00-10:00 UTC, Monday-Friday, "
    "so starting outside them is off-peak and cheaper"
)


def run_tier(now: datetime, *, prices: dict | None = None) -> str:
    """``peak`` or ``off_peak`` for a run that starts at ``now``."""
    return peak_tier(now, prices if prices is not None else load_prices())


def peak_warning(now: datetime, *, prices: dict | None = None, stream: TextIO | None = None) -> bool:
    """Write the peak-hour warning to stderr when ``now`` is in a peak window; return whether it did."""
    if run_tier(now, prices=prices) != "peak":
        return False
    print(PEAK_MESSAGE.format(now=now.strftime("%a %H:%M")), file=stream or sys.stderr)
    return True


def aggregate(
    records: Iterable[dict[str, Any]], *, tier: str, prices: dict | None = None, models: dict | None = None
) -> tuple[Decimal, dict[str, int]]:
    """Run cost at the start-time ``tier`` (per-stage tokens x model price) and per-stage cache hits.

    A cache hit adds no tokens, so cached stages contribute 0.
    """
    prices = prices if prices is not None else load_prices()
    tokens: Counter[str] = Counter()
    hits: Counter[str] = Counter()
    for record in records:
        final = record.get("final")
        if not final:
            continue
        tokens.update(final["usage"]["tokens"])
        hits.update(final["usage"]["cache_hits"])
    cost = total_cost(cost_usd(dict(tokens), prices, tier, models))
    return Decimal(repr(cost)).quantize(Decimal("0.000001")), dict(sorted(hits.items()))
