"""Answer metrics: 3x3 refusal matrix, TF/MC, key-fact matcher, SM-8, SM-11, SM-12, SM-C2, SM-C3."""

from __future__ import annotations

import re
import statistics
import unicodedata
from typing import Any, Iterable

from runner.plan import CIVIL_FAMILY_DOMAINS

from .load import Gold, Item, RunData
from .stats import cluster_bootstrap, make_row, proportion_row

NUMBER_RE = re.compile(r"\d+(?:[.,]\d+)*")
TOKEN_RE = re.compile(r"\w+")
TOKEN_COVERAGE = 0.6
STATUSES = ("fully", "partial", "refused")
CHOICE_TYPES = ("true_false", "multiple_choice")
ANSWERABILITY = ("answerable", "unanswerable", "partial")


def norm(text: str) -> str:
    return unicodedata.normalize("NFC", text).casefold()


def _number(raw: str) -> str:
    head = re.match(r"\d+", raw).group(0)  # integer part only; the fraction keeps its zeros
    return (head.lstrip("0") or "0") + raw[len(head):]


def signature(text: str) -> tuple[set[str], set[str]]:
    """(numbers, non-number tokens) of NFC-casefolded text; no stopwords, no number words."""
    text = norm(text)
    numbers = {_number(m) for m in NUMBER_RE.findall(text)}
    tokens = set(TOKEN_RE.findall(NUMBER_RE.sub(" ", text)))
    return numbers, tokens


def fact_covered(fact: str, text_signature: tuple[set[str], set[str]]) -> bool:
    """All numbers of the fact and at least 60% of its tokens appear in the text."""
    numbers, tokens = signature(fact)
    text_numbers, text_tokens = text_signature
    if not numbers <= text_numbers:
        return False
    return not tokens or len(tokens & text_tokens) / len(tokens) >= TOKEN_COVERAGE


def displayed_text(item: Item) -> str:
    """Concatenated text of every ``claim`` event, whatever its verdict or kind."""
    return "\n".join(claim["text"] for claim in item.record.get("claims") or [])


def coverage(item: Item, facts: Iterable[str]) -> list[bool]:
    sig = signature(displayed_text(item))
    return [fact_covered(fact, sig) for fact in facts]


def fact_counts(item: Item, facts: list[str]) -> tuple[int, int]:
    """(covered facts, facts) of one item."""
    flags = coverage(item, facts)
    return sum(flags), len(flags)


def gold_answerability(gold_item: dict[str, Any]) -> str:
    qtype = gold_item["question_type"]
    return qtype if qtype in ("unanswerable", "partial") else "answerable"


def _chosen(item: Item) -> str | None:
    final = item.record.get("final") or {}
    choice = (final.get("eval") or {}).get("choice")
    return None if choice in (None, "") else str(choice)


def choice_outcome(item: Item, gold_item: dict[str, Any]) -> bool | None:
    """TF/MC exactness; None when the item is not TF/MC, has no status or has no ``eval.choice``."""
    if gold_item["answer_type"] not in CHOICE_TYPES or item.answer_status is None:
        return None
    choice = _chosen(item)
    return None if choice is None else norm(choice) == norm(gold_item["answer"])


def _matrix_rows(data: RunData, valid: list[tuple[Item, dict[str, Any]]]) -> list[dict[str, Any]]:
    arm, tier = data.arm, data.tier
    counts = {(g, s): 0 for g in ANSWERABILITY for s in STATUSES}
    for item, gold_item in valid:
        counts[(gold_answerability(gold_item), item.answer_status)] += 1
    totals = {g: sum(counts[(g, s)] for s in STATUSES) for g in ANSWERABILITY}
    rows = [
        make_row("matrix", arm, tier, f"gold={g}|status={s}", k, totals[g],
                 k / totals[g] if totals[g] else None, None, True)
        for (g, s), k in counts.items()
    ]
    un, an = totals["unanswerable"], totals["answerable"]
    rows.append(proportion_row("SM-2", arm, tier, "all", counts[("unanswerable", "refused")], un))
    civil = [i for i, g in valid if gold_answerability(g) == "unanswerable" and g.get("domain") in CIVIL_FAMILY_DOMAINS]
    rows.append(proportion_row("SM-2", arm, tier, "domain=civil_family", sum(i.answer_status == "refused" for i in civil),
                               len(civil), True))
    rows.append(proportion_row("leakage", arm, tier, "all",
                               counts[("unanswerable", "fully")] + counts[("unanswerable", "partial")], un))
    rows.append(proportion_row("SM-C1", arm, tier, "all", counts[("answerable", "refused")], an))
    rows.append(proportion_row("partial_refused", arm, tier, "all", counts[("partial", "refused")],
                               totals["partial"], True))
    return rows


def fact_scope(valid: list[tuple[Item, dict[str, Any]]]) -> list[tuple[Item, list[str]]]:
    return [(item, g["key_facts"]) for item, g in valid
            if gold_answerability(g) != "unanswerable" and g.get("key_facts")]


def sm12_rows(data: RunData, gold: Gold, stratum: str = "all",
              restrict: set[str] | None = None) -> list[dict[str, Any]]:
    """SM-12 = covered facts / facts over answerable and partial items (``restrict`` limits ids)."""
    valid = [(i, gold.item(i.question_id)) for i in data.items
             if i.answer_valid and (restrict is None or i.question_id in restrict)]
    per_item = [(item.question_id, *fact_counts(item, facts)) for item, facts in fact_scope(valid)]
    covered = sum(c for _, c, _ in per_item)
    total = sum(t for _, _, t in per_item)
    if not total:
        return [make_row("SM-12", data.arm, data.tier, stratum, 0, 0, None)]
    # Facts of one item are not independent: bootstrap whole items (ratio estimator).
    boot = cluster_bootstrap([c for _, c, _ in per_item], [q for q, _, _ in per_item],
                             weights=[t for _, _, t in per_item])
    return [make_row("SM-12", data.arm, data.tier, stratum, covered, total, covered / total,
                     (boot["ci_low"], boot["ci_high"]))]


def sm12_side_by_side(first: RunData, second: RunData, gold: Gold) -> list[dict[str, Any]]:
    """SM-12 of two runs (e.g. V5a and V5b) on the same valid items; pairing checks are the caller's."""
    common = ({i.question_id for i in first.items if i.answer_valid}
              & {i.question_id for i in second.items if i.answer_valid})
    return (sm12_rows(first, gold, "all|intersection", common)
            + sm12_rows(second, gold, "all|intersection", common))


def answer_rows(data: RunData, gold: Gold) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    arm, tier = data.arm, data.tier
    valid = [(i, gold.item(i.question_id)) for i in data.items if i.answer_valid]
    rows = _matrix_rows(data, valid)

    # TF/MC exact match over items with a final; parse failures are not excluded here.
    choice_missing: list[str] = []
    right: dict[str, list[bool]] = {t: [] for t in CHOICE_TYPES}
    for item in data.items:
        gold_item = gold.item(item.question_id)
        outcome = choice_outcome(item, gold_item)
        if outcome is not None:
            right[gold_item["answer_type"]].append(outcome)
        elif gold_item["answer_type"] in CHOICE_TYPES and item.answer_status is not None:
            choice_missing.append(item.question_id)
    both = [flag for flags in right.values() for flag in flags]
    rows.append(proportion_row("tf_mc_exact", arm, tier, "all", sum(both), len(both)))
    for kind, flags in right.items():
        rows.append(proportion_row("tf_mc_exact", arm, tier, f"type={kind}", sum(flags), len(flags), True))

    # SM-8 (descriptive): every item-level key fact covered; refused items fall in their bucket.
    scoped = [(item.answer_status, all(coverage(item, facts))) for item, facts in fact_scope(valid)]
    rows.append(proportion_row("SM-8", arm, tier, "all", sum(c for _, c in scoped), len(scoped), True))
    for status in STATUSES:
        bucket = [c for s, c in scoped if s == status]
        rows.append(proportion_row("SM-8", arm, tier, f"status={status}", sum(bucket), len(bucket), True))
    rows += sm12_rows(data, gold)

    # SM-11 at item level: answerable non-partial gold items.
    pool = [item for item, g in valid if gold_answerability(g) == "answerable"]
    for metric, kind in (("SM-11", "part_not_found"), ("SM-11_claim_dropped", "claim_dropped")):
        k = sum(any(gap["kind"] == kind for gap in item.record.get("gaps") or []) for item in pool)
        rows.append(proportion_row(metric, arm, tier, "all", k, len(pool)))

    # SM-C2 / SM-C3 over every item that has an answer status (parse-failure items included).
    answered = [i for i in data.items if i.answer_status is not None]
    rows.append(proportion_row("SM-C2", arm, tier, "all",
                               sum(i.answer_status == "partial" for i in answered), len(answered), True))
    series = {
        "chars": [sum(len(unicodedata.normalize("NFC", c["text"])) for c in i.record.get("claims") or [])
                  for i in answered],
        "claims": [len(i.record.get("claims") or []) for i in answered],
    }
    for name, values in series.items():
        n = len(values)
        rows.append(make_row(f"SM-C3_{name}_mean", arm, tier, "all", sum(values), n,
                             sum(values) / n if n else None, None, True))
        rows.append(make_row(f"SM-C3_{name}_median", arm, tier, "all", None, n,
                             statistics.median(values) if n else None, None, True))
    return rows, {"choice_missing": sorted(choice_missing)}
