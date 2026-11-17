"""SM-10 (Part split, Claim attribution) and part-level SM-11 on gold items that have ``parts``.

Gold parts are aligned one-to-one with the system Parts by greedy token overlap; the alignment
table is a descriptive list for the human check (the 0.3 threshold is lower than the key-fact 0.6
because Part texts are paraphrased questions).
"""

from __future__ import annotations

from typing import Any

from .answer import fact_covered, signature
from .load import Gold, Item, RunData
from .stats import proportion_row

OVERLAP_MIN = 0.3


def overlap(gold_part: dict[str, Any], system_text: str) -> float:
    """Overlap coefficient of the (numbers + tokens) of gold ``text`` + ``key_facts`` and the system Part text."""
    g_numbers, g_tokens = signature(" ".join([gold_part["text"], *(gold_part.get("key_facts") or [])]))
    s_numbers, s_tokens = signature(system_text)
    gold_set, system_set = g_numbers | g_tokens, s_numbers | s_tokens
    if not gold_set or not system_set:
        return 0.0
    return len(gold_set & system_set) / min(len(gold_set), len(system_set))


def align(gold_parts: list[dict[str, Any]], system_parts: list[dict[str, Any]]):
    """(mapping gold part_id -> system part_id, candidates per gold part_id, overlap per pair).

    Greedy and one-to-one: best overlap first, ties by position; only pairs at >= 0.3 count.
    """
    scores = {(g["part_id"], s["part_id"]): overlap(g, s["text"]) for g in gold_parts for s in system_parts}
    order = {g["part_id"]: n for n, g in enumerate(gold_parts)}
    order_s = {s["part_id"]: n for n, s in enumerate(system_parts)}
    pairs = sorted((pair for pair, score in scores.items() if score >= OVERLAP_MIN),
                   key=lambda p: (-scores[p], order[p[0]], order_s[p[1]]))
    mapping: dict[str, str] = {}
    used: set[str] = set()
    for g_id, s_id in pairs:
        if g_id not in mapping and s_id not in used:
            mapping[g_id] = s_id
            used.add(s_id)
    candidates = {g["part_id"]: sum(scores[(g["part_id"], s["part_id"])] >= OVERLAP_MIN for s in system_parts)
                  for g in gold_parts}
    return mapping, candidates, scores


def _attributed(item: Item, gold_parts: list[dict[str, Any]], mapping: dict[str, str]) -> tuple[int, int]:
    """(Claims on the system Part mapped to the gold part whose facts they cover, Claims covering any gold fact)."""
    right = covering = 0
    for claim in item.record.get("claims") or []:
        sig = signature(claim["text"])
        best, best_n = None, 0
        for part in gold_parts:
            n = sum(fact_covered(fact, sig) for fact in part.get("key_facts") or [])
            if n > best_n:
                best, best_n = part["part_id"], n
        if best is None:
            continue
        covering += 1
        right += mapping.get(best) is not None and mapping[best] == claim.get("part_id")
    return right, covering


def part_rows(data: RunData, gold: Gold) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    scoped = [(i, gold.item(i.question_id)) for i in data.items
              if i.answer_valid and gold.item(i.question_id).get("parts")]
    if not scoped:
        return [], {}
    arm, tier = data.arm, data.tier
    split_ok = gold_total = right = covering = 0
    answerable = missing = dropped = 0
    table: list[dict[str, Any]] = []
    unmapped: list[str] = []
    for item, g in scoped:
        gold_parts, system_parts = g["parts"], item.record.get("parts") or []
        mapping, candidates, scores = align(gold_parts, system_parts)
        gold_total += len(gold_parts)
        split_ok += sum(candidates[p["part_id"]] == 1 and p["part_id"] in mapping for p in gold_parts)
        r, c = _attributed(item, gold_parts, mapping)
        right, covering = right + r, covering + c
        gaps = item.record.get("gaps") or []
        for part in gold_parts:
            pid, mapped = part["part_id"], mapping.get(part["part_id"])
            best = max((scores[(pid, s["part_id"])] for s in system_parts), default=0.0)
            table.append({"question_id": item.question_id, "gold_part_id": pid, "system_part_id": mapped,
                          "overlap": round(best, 4), "candidates": candidates[pid], "descriptive": True})
            if not part.get("answerable"):
                continue
            if mapped is None:
                unmapped.append(f"{item.question_id}:{pid}")
                continue
            answerable += 1
            missing += any(x["kind"] == "part_not_found" and x.get("part_id") == mapped for x in gaps)
            dropped += any(x["kind"] == "claim_dropped" and x.get("part_id") == mapped for x in gaps)
    rows = [
        proportion_row("SM-10_split", arm, tier, "all|parts", split_ok, gold_total, True),
        proportion_row("SM-10_attribution", arm, tier, "all|parts", right, covering, True),
        proportion_row("SM-11_part", arm, tier, "all|parts", missing, answerable),
        proportion_row("SM-11_part_claim_dropped", arm, tier, "all|parts", dropped, answerable),
    ]
    return rows, {"sm10_alignment": sorted(table, key=lambda t: (t["question_id"], t["gold_part_id"])),
                  "sm11_part_unmapped": sorted(unmapped)}
