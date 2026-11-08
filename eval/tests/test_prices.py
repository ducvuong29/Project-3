"""The price file is the only source of numeric model rates."""
import copy
import re
from pathlib import Path
import pytest
import yaml
from prices import DEFAULT_PRICES, _REQUIRED, cost_usd, load_prices

@pytest.mark.parametrize("tier", ["peak", "off_peak"])
def test_cost_uses_cache_miss_generator_rates_and_tracks_price_changes(tier):
    prices = load_prices()
    tokens = {"split_prompt": 100, "split_completion": 20, "generate_prompt": 300,
              "generate_completion": 40, "rerank": 99999}
    saved = dict(tokens)
    rates = prices["deepseek-flash"]["tiers"][tier]
    assert cost_usd(tokens, prices, tier=tier) == (400 * rates["input_per_1m"] + 60 * rates["output_per_1m"]) / 1_000_000
    changed = copy.deepcopy(prices)
    changed["deepseek-flash"]["tiers"][tier]["input_per_1m"] *= 2
    assert cost_usd(tokens, changed, tier=tier) > cost_usd(tokens, prices, tier=tier)
    assert tokens == saved
    assert cost_usd({}, prices, tier=tier) == 0


@pytest.mark.parametrize("tier", ["peak", "off_peak"])
def test_ground_tokens_use_checker_rates(tier):
    prices = load_prices()
    tokens = {"ground_prompt": 100, "ground_completion": 20}
    rates = prices["Qwen/Qwen3-235B-A22B-Instruct-2507"]
    expected = (100 * rates["input_per_1m"] + 20 * rates["output_per_1m"]) / 1_000_000
    assert cost_usd(tokens, prices, tier=tier) == expected
    changed = copy.deepcopy(prices)
    changed["Qwen/Qwen3-235B-A22B-Instruct-2507"]["input_per_1m"] *= 2
    assert cost_usd(tokens, changed, tier=tier) > expected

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
