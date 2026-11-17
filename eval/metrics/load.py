"""Load a completed run plus the frozen gold files; classify per-item exclusions."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from eval_retrieval import load_qrels

REPO = Path(__file__).resolve().parents[2]
RUNS_DIR = REPO / "eval" / "runs"
QUESTIONS_DIR = REPO / "work" / "questions" / "eval_v2"


class MetricsError(Exception):
    """A hard stop; ``code`` is the CLI error code (exit 1)."""

    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code = code
        self.detail = detail


@dataclass(frozen=True)
class Item:
    question_id: str
    record: dict[str, Any]
    answer_status: str | None
    parse_failures: dict[str, int]
    error_code: str | None
    stop_after: str | None

    @property
    def errored(self) -> bool:
        return self.error_code is not None or self.record.get("terminal") == "error"

    @property
    def has_parse_failure(self) -> bool:
        return any(self.parse_failures.values())

    @property
    def retrieval_only(self) -> bool:
        """No answer status and no error: a ``stop_after`` item."""
        return self.answer_status is None and not self.errored

    @property
    def answer_valid(self) -> bool:
        """Counts in the 3x3 matrix, SM-2, SM-C1, SM-8, SM-11 and SM-12."""
        return self.answer_status is not None and not self.errored and not self.has_parse_failure


@dataclass(frozen=True)
class RunData:
    run: dict[str, Any]
    items: list[Item]

    @property
    def arm(self) -> str:
        return str(self.run["rung"])

    @property
    def tier(self) -> str:
        return str(self.run["tier"])


@dataclass(frozen=True)
class Gold:
    items: dict[str, dict[str, Any]]
    units: dict[str, list[dict[str, str]]]  # answerable evidence as (law_id, article_id); unanswerable absent

    def item(self, question_id: str) -> dict[str, Any]:
        if question_id not in self.items:
            raise MetricsError("gold_missing", question_id)
        return self.items[question_id]


def build_run_data(run: dict[str, Any], results: list[dict[str, Any]]) -> RunData:
    if run.get("status") != "completed":
        raise MetricsError("run_not_completed", f"{run.get('run_id')} is {run.get('status')}")
    items = [
        Item(
            question_id=row["question_id"],
            record=row["record"],
            answer_status=row["answer_status"],
            parse_failures=dict(row["parse_failures"] or {}),
            error_code=row["error_code"],
            stop_after=row["stop_after"],
        )
        for row in sorted(results, key=lambda r: r["question_id"])
    ]
    return RunData(run, items)


def load_run_data(run_id: str, *, store: Any = None, runs_dir: Path = RUNS_DIR) -> RunData:
    """Read a run through the 4.1 ``Store`` or from ``<runs_dir>/<run_id>.json``."""
    if store is not None:
        run = store.get_run(run_id)
        if run is None:
            raise MetricsError("run_not_found", run_id)
        return build_run_data(run, store.results(run_id))
    path = Path(runs_dir) / f"{run_id}.json"
    if not path.exists():
        raise MetricsError("run_not_found", run_id)
    artifact = json.loads(path.read_text(encoding="utf-8"))
    return build_run_data(artifact["run"], artifact["results"])


def load_gold(questions_dir: Path = QUESTIONS_DIR) -> Gold:
    """Frozen ``dev.json`` + ``test.json`` (read-only), indexed by id."""
    items: dict[str, dict[str, Any]] = {}
    units: dict[str, list[dict[str, str]]] = {}
    for name in ("dev.json", "test.json"):
        path = Path(questions_dir) / name
        if not path.exists():
            continue
        for item in json.loads(path.read_text(encoding="utf-8")):
            items[str(item["id"])] = item
        found, _ = load_qrels(path, mode="article")
        units.update(found)
    return Gold(items, units)


def exclusion_lists(items: list[Item]) -> dict[str, Any]:
    """Per-item exclusions: ``retrieval_only``, ``parse_failures`` by stage, ``errors`` by code."""
    parse: dict[str, list[str]] = {}
    errors: dict[str, list[str]] = {}
    retrieval_only: list[str] = []
    for item in items:
        if item.retrieval_only:
            retrieval_only.append(item.question_id)
        for stage, count in item.parse_failures.items():
            if count:
                parse.setdefault(stage, []).append(item.question_id)
        if item.errored:
            code = item.error_code or (item.record.get("error") or {}).get("code") or "unknown"
            errors.setdefault(code, []).append(item.question_id)
    return {
        "retrieval_only": sorted(retrieval_only),
        "parse_failures": {k: sorted(v) for k, v in sorted(parse.items())},
        "errors": {k: sorted(v) for k, v in sorted(errors.items())},
    }
