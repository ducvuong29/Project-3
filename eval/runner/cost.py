"""Run-level cost and cache-hit aggregation from stored records."""

from __future__ import annotations

from collections import Counter
from decimal import Decimal
from typing import Any, Iterable

from prices import cost_usd, load_prices


def aggregate(records: Iterable[dict[str, Any]], *, prices: dict | None = None) -> tuple[Decimal, dict[str, int]]:
    """Peak-tier cost (off-peak pricing is Story 4.3) and per-stage cache hits."""
    prices = prices if prices is not None else load_prices()
    tokens: Counter[str] = Counter()
    hits: Counter[str] = Counter()
    for record in records:
        final = record.get("final")
        if not final:
            continue
        tokens.update(final["usage"]["tokens"])
        hits.update(final["usage"]["cache_hits"])
    cost = Decimal(repr(cost_usd(dict(tokens), prices, tier="peak"))).quantize(Decimal("0.000001"))
    return cost, dict(sorted(hits.items()))
