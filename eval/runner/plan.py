"""Resolve a tier into an immutable run plan from the frozen question files."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

TIERS = ("smoke", "dev", "retrieval_gate", "test")
CIVIL_FAMILY_DOMAINS = frozenset({"dan_su", "hon_nhan_gia_dinh"})
MAX_HISTORY_TURNS = 3  # rag.contracts.MAX_HISTORY_TURNS; counts Turns, not pairs


@dataclass(frozen=True)
class PlanItem:
    question_id: str
    body: dict[str, Any]
    stop_after: str | None
    history_sent: tuple[dict[str, str], ...]
    history_missing: bool


@dataclass(frozen=True)
class Plan:
    tier: str
    rung: str
    corpus_version: str
    retrieval_only: bool
    sm2_override: bool
    items: tuple[PlanItem, ...]

    @property
    def llm_ids(self) -> tuple[str, ...]:
        return tuple(i.question_id for i in self.items if i.stop_after is None)

    @property
    def retrieval_ids(self) -> tuple[str, ...]:
        return tuple(i.question_id for i in self.items if i.stop_after is not None)


def load_json(path: Path) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))


def map_history(pairs: list[dict] | None) -> list[dict[str, str]]:
    """Gold ``{question, answer}`` pairs to Turns: last 3 Turns, starting with a user Turn."""
    turns: list[dict[str, str]] = []
    for pair in pairs or []:
        question = (pair.get("question") or "").strip()
        answer = (pair.get("answer") or "").strip()
        if question:
            turns.append({"role": "user", "content": pair["question"]})
        if answer:
            turns.append({"role": "assistant", "content": pair["answer"]})
    turns = turns[-MAX_HISTORY_TURNS:]
    while turns and turns[0]["role"] != "user":
        turns.pop(0)
    return turns


TRUE_FALSE_KEYS = ("Đúng", "Sai")


def eval_mode_for(item: dict) -> dict[str, Any] | None:
    """The ``eval_mode`` request field of a true/false or multiple-choice item, else ``None``."""
    kind = item.get("answer_type")
    if kind == "true_false":
        return {"options": [{"key": key, "text": key} for key in TRUE_FALSE_KEYS]}
    if kind == "multiple_choice":
        return {"options": [{"key": key, "text": text} for key, text in sorted(item["choices"].items())]}
    return None


def _select(items: list[dict], *, tier: str, retrieval_only: bool, sm2_override: bool) -> set[str]:
    """Ids that run the full pipeline (empty for a retrieval-only plan)."""
    if retrieval_only or tier == "retrieval_gate":
        return set()
    llm = {i["id"] for i in items if i.get("domain") in CIVIL_FAMILY_DOMAINS}
    if sm2_override:
        llm |= {i["id"] for i in items if i.get("question_type") == "unanswerable"}
    return llm


def build_plan(
    tier: str,
    *,
    questions_dir: Path,
    rung: str,
    corpus_version: str,
    retrieval_only: bool = False,
    sm2_override: bool = False,
    stage_cache: bool = False,
    stop_after: str | None = None,
) -> Plan:
    """``stop_after="rerank"`` cuts every item after rerank (the B_thr threshold sweep)."""
    if stop_after not in (None, "rerank"):
        raise ValueError(f"unsupported stop_after {stop_after!r}")
    if stop_after:
        retrieval_only = True
    if tier not in TIERS:
        raise ValueError(f"unknown tier {tier!r}")
    if tier == "smoke":
        dev = {i["id"]: i for i in load_json(questions_dir / "dev.json")}
        smoke_ids = [i["id"] for i in load_json(questions_dir / "smoke.json")]
        missing = set(smoke_ids) - set(dev)
        if missing:
            raise ValueError(f"smoke ids not in dev.json: {sorted(missing)}")
        items = [dev[qid] for qid in smoke_ids]
    elif tier == "test":
        items = load_json(questions_dir / "test.json")
    else:
        items = load_json(questions_dir / "dev.json")

    retrieval_only = retrieval_only or tier == "retrieval_gate"
    llm_ids = _select(items, tier=tier, retrieval_only=retrieval_only, sm2_override=sm2_override)
    planned: list[PlanItem] = []
    for item in items:
        item_stop = stop_after or (None if item["id"] in llm_ids else "retrieve")
        history = map_history(item.get("history"))
        body: dict[str, Any] = {
            "question": item["question"],
            "rung": rung,
            "corpus_version": corpus_version,
            "question_date": item.get("question_date"),
            "debug": True,
            "stage_cache": stage_cache,
            "question_id": item["id"],
        }
        if history:
            body["history"] = history
        if item_stop:
            body["stop_after"] = item_stop
        elif (eval_mode := eval_mode_for(item)) is not None:
            body["eval_mode"] = eval_mode
        planned.append(
            PlanItem(
                question_id=item["id"],
                body=body,
                stop_after=item_stop,
                history_sent=tuple(history),
                history_missing=item.get("question_type") == "follow_up" and not history,
            )
        )
    return Plan(
        tier=tier,
        rung=rung,
        corpus_version=corpus_version,
        retrieval_only=retrieval_only,
        sm2_override=sm2_override and not retrieval_only,
        items=tuple(planned),
    )


def canonical_json(body: dict[str, Any]) -> bytes:
    """Sorted keys, ``ensure_ascii=False``, compact separators, UTF-8."""
    return json.dumps(body, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
