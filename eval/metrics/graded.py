"""Graded metrics (Story 4.2b): SM-1, paired SM-1 and the key-fact judge.

AI labels are the only labels SM-1 counts; human labels only set ``human_calibrated``.
"""

from __future__ import annotations

from typing import Any

from grading.grades import UNSUPPORTED, GradeSet

from .answer import coverage, fact_scope
from .load import Gold, MetricsError, RunData, exclusion_lists
from .stats import cluster_bootstrap, make_row, paired_ratio_bootstrap, proportion_row

CLAIMED_UPPER_BOUND = 0.05


def _parse_failure_ids(data: RunData) -> list[str]:
    return sorted({q for ids in exclusion_lists(data.items)["parse_failures"].values() for q in ids})


def _run_claims(data: RunData) -> set[str]:
    """Composite ``<question_id>:<claim_id>`` of every displayed Claim in the run's records."""
    return {f"{i.question_id}:{c.get('claim_id')}" for i in data.items for c in i.record.get("claims") or []}


def _own_claims(grades: GradeSet, kind: str, data: RunData) -> list:
    """Graded Claims of this run: its rung, in its records, outside its parse-failure items.

    A key row with a ``run_id`` only counts for that run.
    """
    skip, mine, run_id = set(_parse_failure_ids(data)), _run_claims(data), data.run.get("run_id")
    return [c for c in grades.claims(kind, data.arm)
            if c.question_id not in skip and c.claim_id in mine and (not c.run_id or c.run_id == run_id)]


def sm1_rows(data: RunData, grades: GradeSet | None,
             agreement: dict[str, Any] | None) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """SM-1 of this run's arm; no rows when the arm has no AI-graded Claims (``sm1: not_graded``)."""
    if grades is None:
        return [], {}
    skip = set(_parse_failure_ids(data))
    ai = _own_claims(grades, "ai", data)
    if not ai:
        return [], {}
    human = _own_claims(grades, "human", data)
    bad = sum(c.claim_label in UNSUPPORTED for c in ai)
    stratum = f"all|ai_graded_claims={len(ai)}|human_calibrated={len(human)}"
    row = proportion_row("SM-1", data.arm, data.tier, stratum, bad, len(ai))
    claimable = (agreement or {}).get("sm1_claimable") is True
    claimed = claimable and row["ci_high"] <= CLAIMED_UPPER_BOUND
    return [row], {"sm1": {"claimed": claimed, "sm1_claimable": claimable,
                           "ai_graded_claims": len(ai), "human_graded_claims": len(human),
                           "parse_failure_items": sorted(skip)}}


def _question_counts(grades: GradeSet, data: RunData) -> dict[str, tuple[int, int]]:
    """{question_id: (unsupported-or-contradicted AI Claims, AI-graded Claims)} of one arm."""
    out: dict[str, list[int]] = {}
    for claim in _own_claims(grades, "ai", data):
        pair = out.setdefault(claim.question_id, [0, 0])
        pair[0] += claim.claim_label in UNSUPPORTED
        pair[1] += 1
    return {q: (k, n) for q, (k, n) in out.items()}


def paired_sm1(grades: GradeSet | None, first: RunData, second: RunData) -> dict[str, Any] | None:
    """Paired SM-1 difference (second - first) on questions graded in both runs; None if either arm is ungraded."""
    if grades is None:
        return None
    a, b = _question_counts(grades, first), _question_counts(grades, second)
    common = sorted(set(a) & set(b))
    if not common:
        return None
    boot = paired_ratio_bootstrap([a[q] for q in common], [b[q] for q in common])
    return {**boot, "n": len(common), "n_dropped": len(set(a) | set(b)) - len(common)}


def keyfact_rows(data: RunData, gold: Gold, grades: GradeSet | None) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Judge-resolved SM-8/SM-12 (stratum ``all|judge``) and the script/judge disagreement counts.

    The AI judge decides where it disagrees with the script; a ``human:*`` value is shown alongside
    and never replaces it. Without a judge file there are no rows (``keyfact_judge: not_available``).
    """
    if grades is None:
        return [], {}
    samples = [x for x in grades.keyfact_samples_of(data.arm)
               if any(k[0] == x for k in grades.keyfacts["ai"])]
    if not samples:
        return [], {}
    scope = {x: grades.questions(x) for x in samples}
    human_q = {x: grades.human_questions(x) for x in samples}

    def lookup(kind: str, qid: str, index: int) -> tuple[bool | None, str | None]:
        for x in samples:
            if qid in scope[x] and (x, qid, index) in grades.keyfacts[kind]:
                return grades.keyfacts[kind][(x, qid, index)], x
        return None, None

    arm, tier = data.arm, data.tier
    valid = [(i, gold.item(i.question_id)) for i in data.items if i.answer_valid]
    per_item: list[tuple[str, int, int, bool]] = []  # (question, covered, facts, all covered)
    judged = disagreements = resolved = 0
    detail: list[dict[str, Any]] = []
    for item, facts in fact_scope(valid):
        qid, flags = item.question_id, coverage(item, facts)
        for x in samples:
            for (sample, question, index) in grades.keyfacts["ai"]:
                if sample == x and question == qid and qid in scope[x] and not 0 <= index < len(flags):
                    raise MetricsError("bad_keyfact_label", f"{qid}#{index}: fact_index out of range")
        final = list(flags)
        if any(qid in scope[x] for x in samples):
            for index, script in enumerate(flags):
                verdict, sample = lookup("ai", qid, index)
                if verdict is None:
                    continue
                final[index] = verdict
                judged += 1
                if verdict != script:
                    disagreements += 1
                    human = grades.keyfacts["human"].get((sample, qid, index)) if qid in human_q[sample] else None
                    resolved += human is not None
                    detail.append({"question_id": qid, "fact_index": index, "script": script,
                                   "judge": verdict, "human": human})
        per_item.append((qid, sum(final), len(final), all(final)))
    covered, total = sum(c for _, c, _, _ in per_item), sum(t for _, _, t, _ in per_item)
    rows = [proportion_row("SM-8", arm, tier, "all|judge", sum(a for *_, a in per_item), len(per_item), True)]
    if total:
        boot = cluster_bootstrap([c for _, c, _, _ in per_item], [q for q, *_ in per_item],
                                 weights=[t for _, _, t, _ in per_item])
        rows.append(make_row("SM-12", arm, tier, "all|judge", covered, total, covered / total,
                             (boot["ci_low"], boot["ci_high"])))
    else:
        rows.append(make_row("SM-12", arm, tier, "all|judge", 0, 0, None))
    rows.append(proportion_row("keyfact_disagreements", arm, tier, "all|judge", disagreements, judged, True))
    rows.append(proportion_row("keyfact_human_resolved", arm, tier, "all|judge", resolved, disagreements, True))
    return rows, {"keyfact_disagreements": sorted(detail, key=lambda d: (d["question_id"], d["fact_index"]))}
