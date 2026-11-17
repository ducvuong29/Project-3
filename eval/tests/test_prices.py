"""The price file is the only source of numeric model rates; cost is per stage (Story 4.3)."""
import copy
import re
from datetime import datetime, timezone
from pathlib import Path

import pytest
import yaml
from prices import (
    DEFAULT_PRICES,
    STAGES,
    _REQUIRED,
    cost_usd,
    load_model_ids,
    load_prices,
    peak_tier,
    total_cost,
)

# A usage fixture: every stage has tokens, so every price matters.
USAGE = {
    "split_prompt": 100, "split_completion": 20,
    "embed_prompt": 50, "rerank_prompt": 300,
    "generate_prompt": 300, "generate_completion": 40,
    "ground_prompt": 200, "ground_completion": 30,
}


def _expected(prices, models, tier):
    gen = prices[models["generator"]]["tiers"][tier]
    chk, emb, rer = (prices[models[r]] for r in ("checker", "embedding", "reranker"))
    return {
        "split": (100 * gen["input_per_1m"] + 20 * gen["output_per_1m"]) / 1e6,
        "embed": 50 * emb["input_per_1m"] / 1e6,
        "rerank": 300 * rer["input_per_1m"] / 1e6,
        "generate": (300 * gen["input_per_1m"] + 40 * gen["output_per_1m"]) / 1e6,
        "ground": (200 * chk["input_per_1m"] + 30 * chk["output_per_1m"]) / 1e6,
    }


@pytest.mark.parametrize("tier", ["peak", "off_peak"])
def test_cost_is_a_per_stage_breakdown_that_matches_the_fixture_and_sums_to_the_total(tier):
    prices, models = load_prices(), load_model_ids()

    breakdown = cost_usd(USAGE, prices, tier, models)

    assert breakdown == pytest.approx(_expected(prices, models, tier), rel=1e-12)
    assert set(breakdown) == set(STAGES)
    assert total_cost(breakdown) == pytest.approx(sum(_expected(prices, models, tier).values()), rel=1e-12)


def test_models_come_from_models_yaml_not_from_hardcoded_ids():
    ids = load_model_ids()
    assert set(ids) == {"generator", "embedding", "reranker", "checker"}
    assert ids["generator"] == "deepseek-flash"
    assert ids["checker"] == "google/gemma-4-31B-it-turbo"


@pytest.mark.parametrize("tier", ["peak", "off_peak"])
def test_changing_one_price_changes_cost_while_tokens_stay_equal(tier):
    prices, models = load_prices(), load_model_ids()
    usage = dict(USAGE)
    base = cost_usd(usage, prices, tier, models)

    changed = copy.deepcopy(prices)
    changed[models["reranker"]]["input_per_1m"] *= 2

    after = cost_usd(usage, changed, tier, models)
    assert usage == USAGE
    assert after["rerank"] == pytest.approx(2 * base["rerank"])
    assert {k: v for k, v in after.items() if k != "rerank"} == {k: v for k, v in base.items() if k != "rerank"}


def test_the_generator_tier_changes_only_generator_stages():
    prices, models = load_prices(), load_model_ids()
    peak, off = (cost_usd(USAGE, prices, t, models) for t in ("peak", "off_peak"))
    assert peak["split"] > off["split"] and peak["generate"] > off["generate"]
    for stage in ("embed", "rerank", "ground"):
        assert peak[stage] == off[stage]


def test_cached_stages_have_no_tokens_and_cost_nothing():
    prices, models = load_prices(), load_model_ids()
    partial = {k: v for k, v in USAGE.items() if k.startswith(("split", "embed"))}
    breakdown = cost_usd(partial, prices, "peak", models)
    assert breakdown["rerank"] == breakdown["generate"] == breakdown["ground"] == 0
    assert total_cost(cost_usd({}, prices, "peak", models)) == 0


def test_a_missing_price_is_an_error_not_a_zero():
    prices, models = load_prices(), load_model_ids()
    broken = copy.deepcopy(prices)
    del broken[models["reranker"]]
    with pytest.raises(ValueError, match="no price for model"):
        cost_usd(USAGE, broken, "peak", models)
    no_output = copy.deepcopy(prices)
    del no_output[models["checker"]]["output_per_1m"]
    with pytest.raises(ValueError, match="output_per_1m"):
        cost_usd(USAGE, no_output, "peak", models)
    # A model with no tokens needs no price.
    assert cost_usd({"split_prompt": 1}, {**{k: v for k, v in prices.items() if k == "deepseek-flash"}}, "peak", models)


@pytest.mark.parametrize(
    "stamp,expected",
    [
        ("2026-11-13T02:00:00+00:00", "peak"),       # Friday 02:00
        ("2026-11-13T05:00:00+00:00", "off_peak"),   # Friday 05:00
        ("2026-11-14T02:00:00+00:00", "off_peak"),   # Saturday 02:00
        ("2026-11-13T01:00:00+00:00", "peak"),       # [start
        ("2026-11-13T04:00:00+00:00", "off_peak"),   # end)
        ("2026-11-13T06:00:00+00:00", "peak"),
        ("2026-11-13T10:00:00+00:00", "off_peak"),
        ("2026-11-13T09:59:00+00:00", "peak"),
        ("2026-11-15T07:00:00+00:00", "off_peak"),   # Sunday
        ("2026-11-13T09:00:00+07:00", "peak"),       # 02:00 UTC Friday written in +07:00
    ],
)
def test_peak_tier_uses_utc_half_open_windows_on_weekdays(stamp, expected):
    moment = datetime.fromisoformat(stamp)
    assert peak_tier(moment, load_prices()) == expected


def test_peak_tier_needs_an_aware_datetime():
    with pytest.raises(ValueError, match="timezone-aware"):
        peak_tier(datetime(2026, 11, 13, 2, 0), load_prices())


def test_the_structured_peak_window_matches_the_human_readable_one():
    entry = load_prices()["deepseek-flash"]
    assert entry["peak_windows_utc"] == [{"start": "01:00", "end": "04:00"}, {"start": "06:00", "end": "10:00"}]
    assert entry["peak_days"] == ["mon", "tue", "wed", "thu", "fri"]
    assert "01:00" in entry["peak_window"] and "10:00" in entry["peak_window"]


@pytest.mark.parametrize(
    "mutate",
    [
        lambda e: e.pop("peak_windows_utc"),
        lambda e: e.__setitem__("peak_windows_utc", [{"start": "04:00", "end": "01:00"}]),
        lambda e: e.__setitem__("peak_windows_utc", [{"start": "x", "end": "04:00"}]),
        lambda e: e.pop("peak_days"),
        lambda e: e.__setitem__("peak_days", ["funday"]),
    ],
)
def test_a_bad_structured_peak_window_is_rejected(tmp_path, mutate):
    prices = load_prices()
    mutate(prices["deepseek-flash"])
    path = tmp_path / "prices.yaml"
    path.write_text(yaml.safe_dump(prices), encoding="utf-8")
    with pytest.raises(ValueError):
        load_prices(path)


@pytest.mark.parametrize("value", [None, -1, True, "bad", float("nan"), float("inf")])
def test_missing_or_invalid_price_rejected(tmp_path, value):
    prices = load_prices()
    prices["deepseek-flash"]["tiers"]["peak"]["input_per_1m"] = value
    path = tmp_path / "prices.yaml"
    path.write_text(yaml.safe_dump(prices), encoding="utf-8")
    with pytest.raises(ValueError):
        load_prices(path)


@pytest.mark.parametrize("model", list(_REQUIRED))
def test_missing_models_and_prices_are_rejected(tmp_path, model):
    prices = load_prices()
    del prices[model]
    path = tmp_path / "prices.yaml"
    path.write_text(yaml.safe_dump(prices), encoding="utf-8")
    with pytest.raises(ValueError):
        load_prices(path)


def test_no_price_literals_outside_price_file():
    root = Path(__file__).resolve().parents[2]
    # Currency literals and numeric per-million rate definitions, not relevance scores.
    pattern = re.compile(r"\$\d+(?:\.\d+)?|(?:input|output|cached_input)_per_1m[\"']?\s*[:=]\s*\d")
    violations = []
    for directory in (root / "api", root / "eval"):
        for path in directory.rglob("*"):
            if path == DEFAULT_PRICES or any(part in {".venv", "__pycache__"} for part in path.parts):
                continue
            if path.suffix in {".py", ".yaml", ".json", ".md"} and pattern.search(path.read_text(encoding="utf-8")):
                violations.append(str(path.relative_to(root)))
    assert violations == []
