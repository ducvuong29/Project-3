"""Validated model prices and per-stage run cost (Story 4.1, 4.3).

``eval/prices.yaml`` is the only source of numeric rates. A stage's model id comes from
``api/config/models.yaml``; DeepSeek is priced by the tier (peak or off-peak) of the run's
start time. Token counts never depend on prices, and a cache hit adds no tokens, so a cached
stage costs 0. A model with no price is an error, never a silent zero.
"""
from datetime import date, datetime, time, timezone
from math import fsum, isfinite
from pathlib import Path

import yaml

DEFAULT_PRICES = Path(__file__).resolve().parents[1] / "prices.yaml"
DEFAULT_MODELS = Path(__file__).resolve().parents[2] / "api" / "config" / "models.yaml"
_REQUIRED = {
    "deepseek-flash": ("input_per_1m", "cached_input_per_1m", "output_per_1m"),
    "text-embedding-3-large": ("input_per_1m",),
    "Qwen/Qwen3-Embedding-8B": ("input_per_1m",),
    "google/gemma-4-31B-it-turbo": ("input_per_1m", "output_per_1m"),
    "Qwen/Qwen3-Reranker-4B": ("input_per_1m",),
}
_DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
# stage -> (models.yaml role, prompt token key, completion token key or None)
STAGES = {
    "split": ("generator", "split_prompt", "split_completion"),
    "embed": ("embedding", "embed_prompt", None),
    "rerank": ("reranker", "rerank_prompt", None),
    "generate": ("generator", "generate_prompt", "generate_completion"),
    "ground": ("checker", "ground_prompt", "ground_completion"),
}


def _clock(value, where):
    try:
        return time.fromisoformat(str(value))
    except ValueError as exc:
        raise ValueError(f"{where}: {value!r} is not HH:MM") from exc


def _check_peak(entry):
    windows = entry.get("peak_windows_utc")
    if not isinstance(windows, list) or not windows:
        raise ValueError("deepseek-flash: missing peak_windows_utc")
    for window in windows:
        if not isinstance(window, dict) or set(window) != {"start", "end"}:
            raise ValueError("deepseek-flash: each peak window needs start and end")
        if not _clock(window["start"], "peak window") < _clock(window["end"], "peak window"):
            raise ValueError("deepseek-flash: a peak window must start before it ends")
    days = entry.get("peak_days")
    if not isinstance(days, list) or not days or any(day not in _DAYS for day in days):
        raise ValueError(f"deepseek-flash: peak_days must be a non-empty list of {', '.join(_DAYS)}")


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
            _check_peak(entry)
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


def load_model_ids(path=DEFAULT_MODELS):
    """``{role: model id}`` from ``api/config/models.yaml`` (read as a file, never imported)."""
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    ids = {}
    for role in {role for role, _, _ in STAGES.values()}:
        entry = data.get(role) if isinstance(data, dict) else None
        if not isinstance(entry, dict) or not entry.get("model"):
            raise ValueError(f"models.yaml: missing model for role {role!r}")
        ids[role] = entry["model"]
    return ids


def peak_tier(now, prices):
    """``"peak"`` when ``now`` falls in a ``[start, end)`` UTC window on a peak day, else ``"off_peak"``."""
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("now must be timezone-aware")
    entry = prices["deepseek-flash"]
    moment = now.astimezone(timezone.utc)
    if _DAYS[moment.weekday()] not in entry["peak_days"]:
        return "off_peak"
    clock = moment.time()
    for window in entry["peak_windows_utc"]:
        if _clock(window["start"], "peak window") <= clock < _clock(window["end"], "peak window"):
            return "peak"
    return "off_peak"


def _rates(model, prices, tier):
    entry = prices.get(model)
    if not isinstance(entry, dict):
        raise ValueError(f"no price for model {model!r} in prices.yaml")
    if "tiers" in entry:
        entry = entry["tiers"].get(tier)
        if not isinstance(entry, dict):
            raise ValueError(f"no {tier!r} price for model {model!r}")
    return entry


def cost_usd(usage, prices, tier, models=None):
    """Per-stage cost in USD: ``{stage: usd}`` over split, embed, rerank, generate and ground.

    ``usage`` is ``final.usage.tokens`` (summed over requests is fine). The run's total is
    ``total_cost`` of this dict. A stage with no tokens costs 0 whatever its price.
    """
    models = models if models is not None else load_model_ids()
    breakdown = {}
    for stage, (role, prompt_key, completion_key) in STAGES.items():
        prompt = usage.get(prompt_key, 0)
        completion = usage.get(completion_key, 0) if completion_key else 0
        if not prompt and not completion:
            breakdown[stage] = 0.0
            continue
        rates = _rates(models[role], prices, tier)
        try:
            usd = prompt * rates["input_per_1m"]
            if completion:
                usd += completion * rates["output_per_1m"]
        except KeyError as exc:
            raise ValueError(f"no {exc.args[0]} price for model {models[role]!r}") from exc
        breakdown[stage] = usd / 1_000_000
    return breakdown


def total_cost(breakdown):
    return fsum(breakdown.values())
