"""Citation metrics: precision, recall, SM-6 (effective status from dates) and SM-7 (exception omission)."""

from __future__ import annotations

import re
from datetime import date
from typing import Any

from rag.effective import EffectiveStatus, effective_status_at
from rag.text import norm_article_id, norm_law_id

from .answer import fact_covered, gold_answerability, norm, signature, displayed_text
from .load import Gold, Item, MetricsError, RunData
from .stats import proportion_row


def _key(law_id: str, article_id: str) -> tuple[str, str]:
    return norm_law_id(law_id), norm_article_id(article_id)


def displayed_citations(item: Item) -> list[dict[str, Any]]:
    """Every Citation instance of every displayed Claim (duplicates across Claims count)."""
    return [c for claim in item.record.get("claims") or [] for c in claim.get("citations") or []]


def _cited(item: Item) -> set[tuple[str, str]]:
    return {_key(c["law_id"], c["article_id"]) for c in displayed_citations(item)}


def _gold_set(gold: Gold, question_id: str) -> set[tuple[str, str]]:
    return {_key(u["law_id"], u["article_id"]) for u in gold.units.get(question_id, [])}


def out_of_force(item: Item) -> int:
    """Citations out of force at the item's ``question_date`` and carrying no ``version_note``.

    The manifest ``role`` is never read. A bad date is a hard error naming the question id.
    """
    count = 0
    try:
        asked = date.fromisoformat(item.record["meta"]["question_date"])
        for citation in displayed_citations(item):
            expiry = citation.get("expiry_date")
            status = effective_status_at(
                date.fromisoformat(citation["effective_date"]),
                date.fromisoformat(expiry) if expiry else None,
                asked,
            )
            if status != EffectiveStatus.in_force and citation.get("version_note") is None:
                count += 1
    except (ValueError, KeyError, TypeError) as exc:
        raise MetricsError("bad_date", f"{item.question_id}: {exc}") from exc
    return count


def citation_rows(data: RunData, gold: Gold) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    arm, tier = data.arm, data.tier
    answered = [i for i in data.items if i.answer_status is not None]
    rows: list[dict[str, Any]] = []

    # Precision and recall: answerable and partial gold items only.
    scoped = [i for i in answered if gold_answerability(gold.item(i.question_id)) != "unanswerable"]
    hit = total = gold_hit = gold_total = 0
    for item in scoped:
        wanted = _gold_set(gold, item.question_id)
        cites = displayed_citations(item)
        total += len(cites)
        hit += sum(_key(c["law_id"], c["article_id"]) in wanted for c in cites)
        gold_total += len(wanted)
        gold_hit += len(wanted & _cited(item))
    rows.append(proportion_row("citation_precision", arm, tier, "all", hit, total))
    rows.append(proportion_row("citation_recall", arm, tier, "all", gold_hit, gold_total))

    # SM-6 over every Citation instance; the version stratum is descriptive.
    all_cites = sum(len(displayed_citations(i)) for i in answered)
    rows.append(proportion_row("SM-6", arm, tier, "all", sum(out_of_force(i) for i in answered), all_cites))
    version_hits = version_total = 0
    for item in answered:
        distractors = {_key(d["law_id"], d["article_id"])
                       for d in gold.item(item.question_id).get("distractor_evidence") or []}
        if not distractors:
            continue
        cites = displayed_citations(item)
        version_total += len(cites)
        version_hits += sum(_key(c["law_id"], c["article_id"]) in distractors for c in cites)
    rows.append(proportion_row("citations_hitting_distractor", arm, tier, "version", version_hits,
                               version_total, True))

    sm7, unmapped = _sm7(data, gold)
    rows.append(proportion_row("SM-7", arm, tier, "all|baseline", *sm7))
    return rows, {"exception_fact_unmapped": unmapped}


def exception_fact(facts: list[str], article_id: str) -> str | None:
    """First ``ngoại lệ`` fact, else the first fact naming the exception Article; None if unmapped."""
    folded = [norm(f) for f in facts]
    for fact, text in zip(facts, folded):
        if text.startswith("ngoại lệ"):
            return fact
    pattern = re.compile(rf"điều\s+{re.escape(article_id)}(?!\d)")
    for fact, text in zip(facts, folded):
        if pattern.search(text):
            return fact
    return None


def _sm7(data: RunData, gold: Gold) -> tuple[tuple[int, int], list[str]]:
    omitted = checked = 0
    unmapped: list[str] = []
    for item in data.items:
        gold_item = gold.item(item.question_id)
        exc = gold_item.get("exception_article")
        if not exc or item.answer_status not in ("fully", "partial"):
            continue
        article = _key(exc["law_id"], exc["article_id"])
        cites_it = article in _cited(item)
        fact = exception_fact(gold_item.get("key_facts") or [], article[1])
        if fact is None:
            unmapped.append(item.question_id)
            covers_it = False
        else:
            covers_it = fact_covered(fact, signature(displayed_text(item)))
        checked += 1
        omitted += not (cites_it or covers_it)
    return (omitted, checked), sorted(unmapped)
