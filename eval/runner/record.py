"""Normalize one validated event stream into the stored ``record`` (NFR-5)."""

from __future__ import annotations

from typing import Any

_ENVELOPE = ("schema_version", "request_id", "seq", "type")
_META_KEYS = (
    "rung", "config_hash", "git_commit", "corpus_version", "corpus_as_of",
    "question_date", "question_date_source", "observe_only",
)


def _body(event: Any) -> dict[str, Any]:
    data = event.model_dump(mode="json")
    return {k: v for k, v in data.items() if k not in _ENVELOPE}


def build_record(events: list[Any], *, history_sent: tuple[dict, ...] | list[dict], history_missing: bool) -> dict[str, Any]:
    meta = events[0]
    record: dict[str, Any] = {
        "request_id": str(meta.request_id),
        "schema_version": meta.schema_version,
        "meta": {k: _body(meta)[k] for k in _META_KEYS},
        "status_steps": [],
        "parts": [],
        "split_fallback": False,
        "retrieved": [],
        "claims": [],
        "gaps": [],
        "clarify": None,
        "debug_chunks": [],
        "rerank_top_score": None,
        "final": None,
        "error": None,
        "terminal": None,
        "history_sent": [dict(t) for t in history_sent],
        "history_missing": history_missing,
    }
    for event in events[1:]:
        kind = event.type
        data = _body(event)
        if kind == "status":
            record["status_steps"].append(data["step"])
        elif kind == "parts":
            record["parts"] = data["parts"]
            record["split_fallback"] = data["split_fallback"]
        elif kind == "retrieved":
            record["retrieved"] = data["articles"]
        elif kind == "claim":
            record["claims"].append(data)
        elif kind == "gap":
            record["gaps"].append(data)
        elif kind == "debug":
            record["debug_chunks"].extend(data["chunks"])
            record["rerank_top_score"] = data.get("rerank_top_score")
        elif kind == "clarify":
            record["clarify"] = data["question_vi"]
            record["terminal"] = "clarify"
        elif kind == "final":
            record["final"] = data
            record["terminal"] = "final"
        elif kind == "error":
            record["error"] = data
            record["terminal"] = "error"
    return record


def result_columns(record: dict[str, Any], stop_after: str | None) -> dict[str, Any]:
    """The indexed ``eval_results`` columns derived from a record."""
    final = record["final"]
    return {
        "request_id": record["request_id"],
        "answer_status": final["answer_status"] if final else None,
        "degraded": bool(final["degraded"]) if final else False,
        "parse_failures": dict(final["usage"]["parse_failures"]) if final else {},
        "error_code": record["error"]["code"] if record["error"] else None,
        "stop_after": stop_after,
    }
