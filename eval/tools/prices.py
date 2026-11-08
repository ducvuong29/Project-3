"""Validated model prices and cache-miss upper-bound generator cost.

Embedding and rerank tokens are absent from usage.tokens; Story 4.3 will account
for them. This function prices only the measured split/generate/ground token counters.
"""
from datetime import date
from math import isfinite
from pathlib import Path

import yaml

DEFAULT_PRICES = Path(__file__).resolve().parents[1] / "prices.yaml"
_REQUIRED = {
    "deepseek-flash": ("input_per_1m", "cached_input_per_1m", "output_per_1m"),
    "text-embedding-3-large": ("input_per_1m",),
    "Qwen/Qwen3-Embedding-8B": ("input_per_1m",),
    "Qwen/Qwen3-235B-A22B-Instruct-2507": ("input_per_1m", "output_per_1m"),
    "Qwen/Qwen3-Reranker-4B": ("input_per_1m",),
}


def load_prices(path=DEFAULT_PRICES):
    prices = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(prices, dict):
        raise ValueError("prices must be a mapping")
    for model, required in _REQUIRED.items():
        entry = prices.get(model)
        if not isinstance(entry, dict) or not entry.get("source") or not entry.get("as_of"):
            raise ValueError(f"{model}: missing model, source or as_of")
        date.fromisoformat(str(entry["as_of"]))
        if model == "deepseek-flash":
            if not entry.get("peak_window") or not isinstance(entry.get("tiers"), dict):
                raise ValueError(f"{model}: missing peak window or tiers")
            rows = [entry["tiers"].get(tier) for tier in ("peak", "off_peak")]
        else:
            rows = [entry]
        for row in rows:
            if not isinstance(row, dict):
                raise ValueError(f"{model}: missing price tier")
            for key in set(required) | {key for key in row if key.endswith("_per_1m")}:
                value = row.get(key)
                if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value) or value < 0:
                    raise ValueError(f"{model}: missing or invalid {key}")
    return prices


def cost_usd(tokens, prices, *, tier):
    rates = prices["deepseek-flash"]["tiers"][tier]
    inputs = sum(tokens.get(f"{stage}_prompt", 0) for stage in ("split", "generate"))
    outputs = sum(tokens.get(f"{stage}_completion", 0) for stage in ("split", "generate"))
    checker = prices["Qwen/Qwen3-235B-A22B-Instruct-2507"]
    return (inputs * rates["input_per_1m"] + outputs * rates["output_per_1m"]
            + tokens.get("ground_prompt", 0) * checker["input_per_1m"]
            + tokens.get("ground_completion", 0) * checker["output_per_1m"]) / 1_000_000
